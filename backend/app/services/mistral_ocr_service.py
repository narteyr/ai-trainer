"""Mistral OCR service: extract structured markdown + embedded images from documents."""

from __future__ import annotations

import base64
import re
from dataclasses import dataclass, field
from pathlib import Path

from ..utils import ids
from ..utils.logging import get_logger
from . import storage_service

logger = get_logger(__name__)

_MIME_BY_EXT = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}

# Mistral OCR embeds image references in markdown as ![id](id). We resolve them
# after extraction so callers don't need to know about the internal format.
_IMG_REF_RE = re.compile(r"!\[([^\]]*)\]\(([^)]+)\)")


@dataclass
class OcrPage:
    page_number: int          # 1-based
    markdown: str             # structured markdown (headings, bullets, tables)
    image_ids: list[str] = field(default_factory=list)  # IDs of saved images


@dataclass
class OcrResult:
    pages: list[OcrPage] = field(default_factory=list)
    model_used: str = ""
    pages_processed: int = 0
    doc_size_bytes: int = 0


def process_document(
    document_id: str,
    file_path: Path,
    api_key: str,
    model: str = "mistral-ocr-latest",
) -> OcrResult:
    """Send a PDF (or image) to Mistral OCR and return per-page structured content.

    Images embedded in the document are saved to storage; their IDs are returned
    alongside the markdown text for each page.
    """
    try:
        from mistralai.client import Mistral                      # noqa: PLC0415
        from mistralai.client.models import DocumentURLChunk      # noqa: PLC0415
    except ImportError as exc:
        raise RuntimeError(
            "mistralai package not installed. Add 'mistralai>=1.0' to requirements.txt."
        ) from exc

    client = Mistral(api_key=api_key)

    suffix = file_path.suffix.lower()
    mime = _MIME_BY_EXT.get(suffix, "application/octet-stream")

    logger.info("Sending %s (%s) to Mistral OCR (model=%s)", file_path.name, mime, model)

    file_bytes = file_path.read_bytes()
    b64 = base64.b64encode(file_bytes).decode()
    data_url = f"data:{mime};base64,{b64}"

    try:
        response = client.ocr.process(
            model=model,
            document=DocumentURLChunk(document_url=data_url),
            include_image_base64=True,
        )
    except Exception as exc:
        logger.error("Mistral OCR API error: %s", exc)
        raise

    # Extract usage metadata before iterating pages
    usage_info = getattr(response, "usage_info", None)
    pages_processed = getattr(usage_info, "pages_processed", len(response.pages)) if usage_info else len(response.pages)
    doc_size_bytes = getattr(usage_info, "doc_size_bytes", 0) if usage_info else 0

    result = OcrResult(
        model_used=model,
        pages_processed=pages_processed,
        doc_size_bytes=doc_size_bytes,
    )

    for raw_page in response.pages:
        page_number = raw_page.index + 1
        image_ids: list[str] = []

        # Map OCR image IDs → our saved image IDs so we can rewrite markdown refs
        ocr_id_to_saved: dict[str, str] = {}

        for img in (raw_page.images or []):
            raw_b64 = getattr(img, "image_base64", None)
            if not raw_b64:
                continue
            try:
                # Strip data-URL prefix if present
                if "," in raw_b64:
                    raw_b64 = raw_b64.split(",", 1)[1]
                img_bytes = base64.b64decode(raw_b64)
                img_id = ids.image_id()
                out_path = storage_service.image_path(document_id, img_id, "png")
                out_path.write_bytes(img_bytes)
                image_ids.append(img_id)
                ocr_id = str(img.id) if getattr(img, "id", None) is not None else img_id
                ocr_id_to_saved[ocr_id] = img_id
                logger.debug("Saved OCR image %s → %s (page %d)", ocr_id, img_id, page_number)
            except Exception as exc:
                logger.warning("Could not save OCR image on page %d: %s", page_number, exc)

        markdown = raw_page.markdown or ""

        # Rewrite ![alt](ocr-id) references to our saved IDs
        if ocr_id_to_saved:
            def _replace(m: re.Match, _map: dict = ocr_id_to_saved) -> str:
                alt, ref = m.group(1), m.group(2)
                return f"![{alt}]({_map.get(ref, ref)})"
            markdown = _IMG_REF_RE.sub(_replace, markdown)

        result.pages.append(OcrPage(
            page_number=page_number,
            markdown=markdown,
            image_ids=image_ids,
        ))

    total_images = sum(len(p.image_ids) for p in result.pages)
    ocr_cost = pages_processed * 0.001
    logger.info(
        "Mistral OCR complete: %d pages, %d images | cost $%.4f ($0.001 × %d pages) | doc %d KB",
        len(result.pages), total_images, ocr_cost, pages_processed,
        doc_size_bytes // 1024 if doc_size_bytes else 0,
    )

    # Report to job cost tracker (no-op when running outside a job context)
    try:
        from . import token_usage  # noqa: PLC0415
        token_usage.record_ocr_usage(pages=pages_processed, doc_size_bytes=doc_size_bytes)
    except Exception:  # noqa: BLE001
        pass

    return result


def markdown_to_lines(markdown: str) -> list[str]:
    """Convert OCR markdown to a flat list of meaningful text lines.

    Keeps the `text` field on ParsedPage populated so the rest of the pipeline
    (built around plain text lines) continues to work unchanged.
    """
    lines: list[str] = []
    for raw in markdown.splitlines():
        line = raw.strip()
        if not line:
            continue
        # Strip embedded image tags — tracked separately via image_ids
        line = _IMG_REF_RE.sub("", line).strip()
        if not line:
            continue
        # Strip ATX heading markers but keep the heading text
        line = re.sub(r"^#{1,6}\s+", "", line)
        # Drop table separator rows (e.g. |---|---|)
        if re.match(r"^[|\s\-:]+$", line):
            continue
        lines.append(line)
    return lines


def extract_title_from_markdown(markdown: str) -> str:
    """Pull the first heading from OCR markdown as the page title."""
    for line in markdown.splitlines():
        m = re.match(r"^#{1,3}\s+(.+)", line.strip())
        if m:
            return m.group(1).strip()[:120]
    return ""

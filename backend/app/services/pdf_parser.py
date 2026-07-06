"""PDF parsing via PyMuPDF: extract per-page text and render page images."""

from __future__ import annotations

from pathlib import Path

import fitz  # PyMuPDF

from ..schemas.document import DocumentImage, ParsedDocument, ParsedPage
from ..utils import ids
from ..utils.logging import get_logger
from . import storage_service

logger = get_logger(__name__)

RENDER_ZOOM = 2.0  # ~144 DPI


def _guess_title(text: str) -> str:
    for line in text.splitlines():
        line = line.strip()
        if line:
            return line[:120]
    return ""


def parse_pdf(
    document_id: str,
    pdf_path: Path,
    page_range: tuple[int, int] | None = None,
) -> ParsedDocument:
    doc = fitz.open(pdf_path)
    total = doc.page_count

    start = 1
    end = total
    if page_range:
        start = max(1, page_range[0])
        end = min(total, page_range[1])

    pages: list[ParsedPage] = []
    images: list[DocumentImage] = []

    for idx in range(start - 1, end):
        page = doc.load_page(idx)
        page_number = idx + 1
        text = page.get_text("text") or ""
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        title = _guess_title(text)

        img_id = ids.image_id()
        pix = page.get_pixmap(matrix=fitz.Matrix(RENDER_ZOOM, RENDER_ZOOM))
        out_path = storage_service.image_path(document_id, img_id, "png")
        pix.save(out_path)

        images.append(
            DocumentImage(
                image_id=img_id,
                page_number=page_number,
                path=str(out_path),
                width=pix.width,
                height=pix.height,
                kind="page_render",
            )
        )
        pages.append(
            ParsedPage(
                page_number=page_number,
                title=title,
                text=lines,
                speaker_notes=[],
                image_ids=[img_id],
            )
        )

    doc.close()
    logger.info("Parsed PDF %s: %d pages (range %d-%d)", document_id, len(pages), start, end)
    return ParsedDocument(
        document_id=document_id,
        doc_type="pdf",
        page_count=total,
        pages=pages,
        images=images,
    )

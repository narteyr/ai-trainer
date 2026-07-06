"""PDF parsing: Mistral OCR (structured markdown + embedded images) with PyMuPDF fallback."""

from __future__ import annotations

from pathlib import Path

import fitz  # PyMuPDF — used for page rendering and as a fallback parser

from ..config import get_settings
from ..schemas.document import DocumentImage, ParsedDocument, ParsedPage
from ..utils import ids
from ..utils.logging import get_logger
from ..utils.text import clean_lines, is_boilerplate
from . import storage_service, token_usage as _token_usage
from .mistral_ocr_service import (
    extract_title_from_markdown,
    markdown_to_lines,
    process_document,
)

logger = get_logger(__name__)

RENDER_ZOOM = 3.5  # ~252 DPI — crisp on screen and at video export resolution


# ---------------------------------------------------------------------------
# PyMuPDF helpers (fallback path and page-render for Mistral OCR path)
# ---------------------------------------------------------------------------

def _extract_title_and_lines(page) -> tuple[str, list[str]]:
    """Pick the title as the largest-font, non-boilerplate text on the page."""
    title = ""
    try:
        data = page.get_text("dict")
        spans: list[tuple[float, str]] = []
        for block in data.get("blocks", []):
            if block.get("type") != 0:
                continue
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    t = (span.get("text") or "").strip()
                    if t:
                        spans.append((float(span.get("size", 0)), t))
        for _size, text in sorted(spans, key=lambda s: -s[0]):
            if not is_boilerplate(text):
                title = text[:120]
                break
    except Exception:  # noqa: BLE001
        title = ""

    raw_lines = (page.get_text("text") or "").splitlines()
    lines = clean_lines(raw_lines)
    if title and lines and lines[0].lower() == title.lower():
        lines = lines[1:]
    return title, lines


def _render_page_image(document_id: str, page) -> DocumentImage:
    """Render a PDF page to a PNG and save it; return DocumentImage metadata."""
    img_id = ids.image_id()
    pix = page.get_pixmap(matrix=fitz.Matrix(RENDER_ZOOM, RENDER_ZOOM))
    out_path = storage_service.image_path(document_id, img_id, "png")
    pix.save(out_path)
    return DocumentImage(
        image_id=img_id,
        page_number=page.number + 1,
        path=str(out_path),
        width=pix.width,
        height=pix.height,
        kind="page_render",
    )


# ---------------------------------------------------------------------------
# Mistral OCR path
# ---------------------------------------------------------------------------

def _parse_pdf_mistral_ocr(
    document_id: str,
    pdf_path: Path,
    page_range: tuple[int, int] | None,
    settings,
) -> ParsedDocument:
    """Parse PDF with Mistral OCR: get structured markdown + embedded images per page.

    Also renders each page to PNG (via PyMuPDF) so screenshot slides still work —
    those renders are stored alongside any embedded images extracted by OCR.
    """
    ocr_result = process_document(
        document_id=document_id,
        file_path=pdf_path,
        api_key=settings.mistral_api_key,
        model=settings.mistral_ocr_model,
    )

    # Build a lookup from 1-based page number to OcrPage
    ocr_by_page = {p.page_number: p for p in ocr_result.pages}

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
        page_number = idx + 1
        fitz_page = doc.load_page(idx)

        # Always render a full-page PNG so screenshot slides have a visual reference
        page_render = _render_page_image(document_id, fitz_page)
        page_render.page_number = page_number
        images.append(page_render)

        ocr_page = ocr_by_page.get(page_number)
        if ocr_page:
            # Use rich OCR output
            title = extract_title_from_markdown(ocr_page.markdown)
            text_lines = markdown_to_lines(ocr_page.markdown)
            markdown = ocr_page.markdown

            # Embedded images extracted by OCR (charts, diagrams, photos)
            embedded_image_ids = ocr_page.image_ids[:]
            # Register them in the images list so _attach_images can find them
            for img_id in embedded_image_ids:
                img_path = storage_service.image_path(document_id, img_id, "png")
                images.append(
                    DocumentImage(
                        image_id=img_id,
                        page_number=page_number,
                        path=str(img_path),
                        kind="embedded",
                    )
                )

            # Page render goes first so screenshot slides default to the full-page view;
            # embedded images follow so _attach_images can pick the richest one.
            all_image_ids = [page_render.image_id] + embedded_image_ids
        else:
            # OCR didn't return this page (shouldn't happen) — fall back to PyMuPDF text
            title, text_lines = _extract_title_and_lines(fitz_page)
            markdown = ""
            all_image_ids = [page_render.image_id]

        if not title:
            title, _ = _extract_title_and_lines(fitz_page)

        parsed_page = ParsedPage(
            page_number=page_number,
            title=title,
            text=text_lines,
            markdown=markdown,
            speaker_notes=[],
            image_ids=all_image_ids,
        )
        pages.append(parsed_page)

        # Pick the best representative image: embedded first (richer), then page render
        primary_image_id = (embedded_image_ids[0] if embedded_image_ids else None) or page_render.image_id
        primary_image_kind = "embedded" if (embedded_image_ids and primary_image_id == embedded_image_ids[0]) else "page_render"

        _token_usage.push_event({
            "stage": "ingest",
            "page": page_number,
            "total": end,
            "title": title or f"Page {page_number}",
            "words": len(text_lines),
            "images": len(all_image_ids),
            "image_id": primary_image_id,
            "image_kind": primary_image_kind,
        })

    doc.close()
    logger.info(
        "Parsed PDF %s via Mistral OCR: %d pages, %d images",
        document_id, len(pages), len(images),
    )
    return ParsedDocument(
        document_id=document_id,
        doc_type="pdf",
        page_count=total,
        pages=pages,
        images=images,
    )


# ---------------------------------------------------------------------------
# PyMuPDF fallback path (no Mistral API key, or OCR call failed)
# ---------------------------------------------------------------------------

def _parse_pdf_pymupdf(
    document_id: str,
    pdf_path: Path,
    page_range: tuple[int, int] | None,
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
        title, lines = _extract_title_and_lines(page)

        page_render = _render_page_image(document_id, page)
        page_render.page_number = page_number
        images.append(page_render)

        pages.append(
            ParsedPage(
                page_number=page_number,
                title=title,
                text=lines,
                markdown="",
                speaker_notes=[],
                image_ids=[page_render.image_id],
            )
        )

        _token_usage.push_event({
            "stage": "ingest",
            "page": page_number,
            "total": end,
            "title": title or f"Page {page_number}",
            "words": len(lines),
            "images": 1,
            "image_id": page_render.image_id,
            "image_kind": "page_render",
        })

    doc.close()
    logger.info("Parsed PDF %s via PyMuPDF: %d pages", document_id, len(pages))
    return ParsedDocument(
        document_id=document_id,
        doc_type="pdf",
        page_count=total,
        pages=pages,
        images=images,
    )


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def parse_pdf(
    document_id: str,
    pdf_path: Path,
    page_range: tuple[int, int] | None = None,
) -> ParsedDocument:
    settings = get_settings()
    if settings.ocr_enabled:
        try:
            return _parse_pdf_mistral_ocr(document_id, pdf_path, page_range, settings)
        except Exception as exc:
            logger.warning(
                "Mistral OCR failed for %s (%s); falling back to PyMuPDF.", pdf_path.name, exc
            )
    return _parse_pdf_pymupdf(document_id, pdf_path, page_range)

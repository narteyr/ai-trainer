"""Document orchestration: store uploads and parse PDF/PPTX into a normalized form."""

from __future__ import annotations

from ..schemas.document import DocumentMeta, ParsedDocument
from ..utils import ids
from ..utils.file_utils import detect_doc_type, safe_filename, sha256_bytes
from ..utils.logging import get_logger
from . import office_converter, pdf_parser, pptx_parser, storage_service

logger = get_logger(__name__)


def store_uploaded_document(filename: str, content_type: str, data: bytes) -> DocumentMeta:
    document_id = ids.document_id()
    safe_name = safe_filename(filename)
    doc_type = detect_doc_type(filename, content_type)
    stored = storage_service.save_upload(document_id, safe_name, data)

    # Normalize PPTX → PDF at upload so the reliable PyMuPDF page-render path handles
    # everything downstream. Falls back to the native PPTX path when LibreOffice is absent.
    # Speaker notes are extracted from the PPTX first so author context survives the
    # conversion (the PDF parser can't read PPTX notes).
    speaker_notes_by_page: dict[int, list[str]] = {}
    if doc_type == "pptx":
        pdf_path = office_converter.convert_pptx_to_pdf(stored, stored.parent)
        if pdf_path is not None:
            try:
                speaker_notes_by_page = pptx_parser.extract_speaker_notes(stored)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Failed to extract PPTX speaker notes for %s: %s", document_id, exc)
            logger.info(
                "Converted PPTX upload %s to PDF (%s), preserved notes on %d slides",
                document_id, pdf_path.name, len(speaker_notes_by_page),
            )
            stored = pdf_path
            doc_type = "pdf"
            content_type = "application/pdf"
        else:
            logger.info("PPTX upload %s kept as-is (LibreOffice unavailable)", document_id)

    meta = DocumentMeta(
        document_id=document_id,
        filename=filename,
        content_type=content_type,
        doc_type=doc_type,
        content_hash=sha256_bytes(data),
        status="uploaded",
        stored_path=str(stored),
        speaker_notes_by_page=speaker_notes_by_page,
    )
    storage_service.save_document_meta(meta)
    logger.info("Stored document %s (%s, %s)", document_id, filename, doc_type)
    return meta


def parse_document(
    document_id: str,
    page_range: tuple[int, int] | None = None,
) -> ParsedDocument:
    meta = storage_service.load_document_meta(document_id)
    if meta is None:
        raise ValueError(f"Unknown document_id: {document_id}")

    stored_path = meta.stored_path
    if meta.doc_type == "pdf":
        parsed = pdf_parser.parse_pdf(document_id, _as_path(stored_path), page_range)
        # Restore speaker notes captured from the original PPTX (the PDF parser can't
        # read them). Page numbers align 1:1 with the source slides.
        if meta.speaker_notes_by_page:
            _merge_speaker_notes(parsed, meta.speaker_notes_by_page)
    elif meta.doc_type == "pptx":
        parsed = pptx_parser.parse_pptx(document_id, _as_path(stored_path), page_range)
    else:
        raise ValueError(f"Unsupported document type: {meta.doc_type}")

    storage_service.save_parsed_document(parsed)
    meta.page_count = parsed.page_count
    meta.status = "parsed"
    storage_service.save_document_meta(meta)
    return parsed


def _merge_speaker_notes(parsed, notes_by_page: dict[int, list[str]]) -> None:
    """Attach preserved PPTX speaker notes to parsed pages by page number (in place)."""
    for page in parsed.pages:
        notes = notes_by_page.get(page.page_number)
        if notes:
            page.speaker_notes = notes


def _as_path(path_str: str):
    from pathlib import Path

    return Path(path_str)

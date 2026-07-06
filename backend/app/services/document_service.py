"""Document orchestration: store uploads and parse PDF/PPTX into a normalized form."""

from __future__ import annotations

from ..schemas.document import DocumentMeta, ParsedDocument
from ..utils import ids
from ..utils.file_utils import detect_doc_type, safe_filename, sha256_bytes
from ..utils.logging import get_logger
from . import pdf_parser, pptx_parser, storage_service

logger = get_logger(__name__)


def store_uploaded_document(filename: str, content_type: str, data: bytes) -> DocumentMeta:
    document_id = ids.document_id()
    safe_name = safe_filename(filename)
    doc_type = detect_doc_type(filename, content_type)
    stored = storage_service.save_upload(document_id, safe_name, data)

    meta = DocumentMeta(
        document_id=document_id,
        filename=filename,
        content_type=content_type,
        doc_type=doc_type,
        content_hash=sha256_bytes(data),
        status="uploaded",
        stored_path=str(stored),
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
    elif meta.doc_type == "pptx":
        parsed = pptx_parser.parse_pptx(document_id, _as_path(stored_path), page_range)
    else:
        raise ValueError(f"Unsupported document type: {meta.doc_type}")

    storage_service.save_parsed_document(parsed)
    meta.page_count = parsed.page_count
    meta.status = "parsed"
    storage_service.save_document_meta(meta)
    return parsed


def _as_path(path_str: str):
    from pathlib import Path

    return Path(path_str)

"""Test document ingestion (upload + parse)."""

from __future__ import annotations

from app.services import document_service, storage_service


def test_upload_and_parse_pdf(sample_pdf_bytes):
    meta = document_service.store_uploaded_document(
        "sample.pdf", "application/pdf", sample_pdf_bytes
    )
    assert meta.doc_type == "pdf"
    assert meta.content_hash

    parsed = document_service.parse_document(meta.document_id)
    assert parsed.page_count == 3
    assert len(parsed.pages) == 3
    assert parsed.images  # page renders produced
    # text was extracted
    assert any("GTP" in " ".join(p.text) or "GTP" in p.title for p in parsed.pages)

    reloaded = storage_service.load_parsed_document(meta.document_id)
    assert reloaded is not None
    assert reloaded.page_count == 3

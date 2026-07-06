"""Document upload endpoints."""

from __future__ import annotations

from fastapi import APIRouter, File, HTTPException, UploadFile

from ...config import get_settings
from ...services import document_service, storage_service
from ...utils.file_utils import detect_doc_type

router = APIRouter(prefix="/api/documents", tags=["documents"])
settings = get_settings()


@router.post("/upload")
async def upload_document(file: UploadFile = File(...)) -> dict:
    if detect_doc_type(file.filename or "", file.content_type or "") == "unknown":
        raise HTTPException(
            status_code=400,
            detail="Unsupported file type. Please upload a PDF or PPTX.",
        )

    data = await file.read()
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Max {settings.max_upload_mb} MB.",
        )

    meta = document_service.store_uploaded_document(
        filename=file.filename or "upload",
        content_type=file.content_type or "",
        data=data,
    )
    return {
        "document_id": meta.document_id,
        "filename": meta.filename,
        "doc_type": meta.doc_type,
        "status": meta.status,
    }


@router.get("/{document_id}")
async def get_document(document_id: str) -> dict:
    meta = storage_service.load_document_meta(document_id)
    if not meta:
        raise HTTPException(status_code=404, detail="Document not found")
    return meta.model_dump()

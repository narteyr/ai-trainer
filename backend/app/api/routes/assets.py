"""Serve generated/processed image assets (source renders, annotated screenshots)."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from ...services import storage_service

router = APIRouter(prefix="/api/assets", tags=["assets"])


@router.get("/{document_id}/images/{image_id}")
async def get_image(document_id: str, image_id: str):
    img_dir = storage_service.image_dir(document_id)
    for ext in ("png", "jpg", "jpeg", "gif", "bmp"):
        candidate = img_dir / f"{image_id}.{ext}"
        if candidate.exists():
            return FileResponse(path=candidate, media_type=f"image/{ext.replace('jpg', 'jpeg')}")
    raise HTTPException(status_code=404, detail="Image not found")

"""Generation configuration / capability endpoints."""

from __future__ import annotations

from fastapi import APIRouter

from ...config import get_settings

router = APIRouter(prefix="/api/generation", tags=["generation"])
settings = get_settings()


@router.get("/config")
async def generation_config() -> dict:
    """Report current model mode so the UI can show whether it is using a real model."""
    return {
        "mock_mode": settings.use_mock_model,
        "provider": "mock" if settings.use_mock_model else settings.model_provider,
        "model_name": None if settings.use_mock_model else settings.model_name,
        "supported_outputs": ["pptx", "speaker_notes", "quiz"],
    }

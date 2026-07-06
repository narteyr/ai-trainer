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
        "api_style": "mock" if settings.use_mock_model else "litellm",
        "router": "mock" if settings.use_mock_model else "litellm+instructor",
        "model_name": None if settings.use_mock_model else settings.model_name,
        "vision_enabled": settings.vision_enabled,
        "supported_outputs": ["pptx", "speaker_notes", "quiz"],
    }

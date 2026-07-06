"""FastAPI application entrypoint."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api.routes import assets, documents, generation, jobs
from .config import get_settings
from .utils.logging import get_logger

logger = get_logger(__name__)
settings = get_settings()

app = FastAPI(
    title="AI Training Platform API",
    version="0.1.0",
    description="Generate editable training materials from enterprise documents.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(documents.router)
app.include_router(jobs.router)
app.include_router(generation.router)
app.include_router(assets.router)


@app.get("/")
async def root() -> dict:
    return {"name": "AI Training Platform API", "status": "ok", "docs": "/docs"}


@app.get("/api/health")
async def health() -> dict:
    return {"status": "ok", "mock_model": settings.use_mock_model}


@app.on_event("startup")
async def on_startup() -> None:
    settings.ensure_dirs()
    mode = "MOCK" if settings.use_mock_model else f"{settings.model_provider}:{settings.model_name}"
    logger.info("AI Training Platform API started (model mode: %s)", mode)

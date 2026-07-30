"""FastAPI application entrypoint."""

from __future__ import annotations

from pathlib import Path

from dotenv import load_dotenv

# Load .env into os.environ BEFORE any other imports so LiteLLM and other
# libraries that read os.environ directly pick up the keys.
load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False)

from contextlib import AsyncExitStack, asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api.routes import assets, courses, documents, generation, jobs, reviews
from .config import get_settings
from .utils.logging import configure_logging_from_settings, get_logger

configure_logging_from_settings()
logger = get_logger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.ensure_dirs()
    mode = "MOCK" if settings.use_mock_model else f"litellm:{settings.model_name}"
    logger.info("AI Training Platform API started (model mode: %s)", mode)

    async with AsyncExitStack() as stack:
        if settings.mcp_enabled:
            # The streamable-HTTP session manager must run for the mounted /mcp app to work.
            from .mcp.server import mcp_server

            await stack.enter_async_context(mcp_server.session_manager.run())
            if not settings.mcp_api_key_list:
                logger.warning(
                    "MCP endpoint /mcp is UNAUTHENTICATED — set MCP_API_KEYS before "
                    "exposing it beyond a trusted local network."
                )
            logger.info("MCP server mounted at /mcp")
        yield


app = FastAPI(
    title="AI Training Platform API",
    version="0.1.0",
    description="Generate editable training materials from enterprise documents.",
    lifespan=lifespan,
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
app.include_router(courses.router)
app.include_router(reviews.router)

if settings.mcp_enabled:
    from .mcp.server import mcp_app

    app.mount("/mcp", mcp_app)


@app.get("/")
async def root() -> dict:
    return {"name": "AI Training Platform API", "status": "ok", "docs": "/docs"}


@app.get("/api/health")
async def health() -> dict:
    return {"status": "ok", "mock_model": settings.use_mock_model}

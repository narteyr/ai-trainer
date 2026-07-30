"""Application configuration loaded from environment / .env."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = BACKEND_ROOT / "data"
TEMPLATES_DIR = BACKEND_ROOT / "templates"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        # our fields use the model_* prefix on purpose; opt out of pydantic's
        # protected "model_" namespace so it doesn't warn.
        protected_namespaces=(),
    )

    # ---- Mistral OCR ----
    mistral_api_key: str = ""
    mistral_ocr_enabled: bool = True   # auto-disabled when mistral_api_key is empty
    mistral_ocr_model: str = "mistral-ocr-latest"
    # Pricing per page — update when switching OCR model versions:
    #   mistral-ocr (original) = $0.001   mistral-ocr-3 = $0.002   mistral-ocr-latest (OCR 4) = $0.004
    mistral_ocr_price_per_page: float = 0.004

    # ---- Model / LLM (LiteLLM + Instructor) ----
    # api_style:
    #   "mock"    -> deterministic local generation, no network (default without key)
    #   "litellm" -> route via LiteLLM to any supported provider (OpenAI, Anthropic,
    #                Azure, OpenRouter, Bedrock, Ollama, internal gateways, ...)
    # Legacy values "openai" and "azure" are treated as litellm.
    model_api_style: str = "mock"
    model_api_key: str = ""
    # LiteLLM model string, e.g. gpt-4o-mini, claude-3-5-sonnet-20241022,
    # anthropic/claude-3.5-sonnet, azure/<deployment>, openrouter/...
    model_name: str = ""
    model_base_url: str = ""                     # optional api_base override
    model_vision_name: str = ""                  # defaults to model_name
    model_supports_vision: bool = True
    model_api_version: str = "2024-08-01-preview"  # Azure deployments
    # Legacy auth knobs (OpenAI-compatible gateways only; prefer LiteLLM env routing)
    model_auth_header: str = "Authorization"
    model_auth_prefix: str = "Bearer"
    model_extra_headers: str = ""
    model_temperature: float = 0.2
    model_max_tokens: int = 0                    # 0 = let the server decide
    # Optional cost estimate on job status (USD per 1M tokens). Set to match your provider/model.
    model_input_price_per_1m: float = 0.0        # 0 = don't estimate cost
    model_output_price_per_1m: float = 0.0

    # Server
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    max_upload_mb: int = 50

    # ---- MCP server (external AI tools: Claude, Codex, ...) ----
    mcp_enabled: bool = True
    # Comma-separated bearer keys accepted at the /mcp endpoint. When empty the
    # endpoint runs UNAUTHENTICATED (a startup warning is logged) — set this before
    # exposing the server beyond a trusted local network.
    mcp_api_keys: str = ""

    # Storage paths
    uploads_dir: Path = DATA_DIR / "uploads"
    processed_dir: Path = DATA_DIR / "processed"
    generated_dir: Path = DATA_DIR / "generated"
    jobs_dir: Path = DATA_DIR / "jobs"
    templates_dir: Path = TEMPLATES_DIR
    logs_dir: Path = BACKEND_ROOT / "logs"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def mcp_api_key_list(self) -> list[str]:
        return [k.strip() for k in self.mcp_api_keys.split(",") if k.strip()]

    @property
    def ocr_enabled(self) -> bool:
        return bool(self.mistral_api_key) and self.mistral_ocr_enabled

    @property
    def use_mock_model(self) -> bool:
        return self.model_api_style == "mock" or not self.model_api_key

    @property
    def uses_litellm(self) -> bool:
        return not self.use_mock_model

    @property
    def vision_model(self) -> str:
        return self.model_vision_name or self.model_name

    @property
    def vision_enabled(self) -> bool:
        return self.model_supports_vision and not self.use_mock_model

    @property
    def extra_headers(self) -> dict[str, str]:
        if not self.model_extra_headers.strip():
            return {}
        try:
            data = json.loads(self.model_extra_headers)
            return {str(k): str(v) for k, v in data.items()}
        except (json.JSONDecodeError, AttributeError):
            return {}

    def ensure_dirs(self) -> None:
        for d in (
            self.uploads_dir,
            self.processed_dir,
            self.generated_dir,
            self.jobs_dir,
            self.logs_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_dirs()
    return settings

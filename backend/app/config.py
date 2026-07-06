"""Application configuration loaded from environment / .env."""

from __future__ import annotations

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
    )

    # Model / LLM
    model_provider: str = "mock"
    model_api_key: str = ""
    model_base_url: str = "https://api.openai.com/v1"
    model_name: str = "gpt-4o-mini"
    model_api_version: str = "2024-08-01-preview"
    model_vision_name: str = ""

    # Server
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    max_upload_mb: int = 50

    # Storage paths
    uploads_dir: Path = DATA_DIR / "uploads"
    processed_dir: Path = DATA_DIR / "processed"
    generated_dir: Path = DATA_DIR / "generated"
    jobs_dir: Path = DATA_DIR / "jobs"
    templates_dir: Path = TEMPLATES_DIR

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def use_mock_model(self) -> bool:
        return self.model_provider == "mock" or not self.model_api_key

    @property
    def vision_model(self) -> str:
        return self.model_vision_name or self.model_name

    def ensure_dirs(self) -> None:
        for d in (
            self.uploads_dir,
            self.processed_dir,
            self.generated_dir,
            self.jobs_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_dirs()
    return settings

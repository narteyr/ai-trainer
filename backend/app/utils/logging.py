"""Logging configuration: console + optional rotating file output."""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

_CONFIGURED = False

LOG_FORMAT = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"
LOG_MAX_BYTES = 10 * 1024 * 1024   # 10 MB per file
LOG_BACKUP_COUNT = 5                # keep up to 5 rotated files


def configure_logging(
    level: int = logging.INFO,
    log_file: Path | str | None = None,
) -> None:
    global _CONFIGURED
    if _CONFIGURED:
        return

    formatter = logging.Formatter(LOG_FORMAT)

    # Console handler (stdout)
    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(formatter)

    root = logging.getLogger()
    root.setLevel(level)
    root.addHandler(console)

    # File handler (rotating)
    if log_file:
        log_file = Path(log_file)
        log_file.parent.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            log_file,
            maxBytes=LOG_MAX_BYTES,
            backupCount=LOG_BACKUP_COUNT,
            encoding="utf-8",
        )
        file_handler.setFormatter(formatter)
        root.addHandler(file_handler)
        root.info("File logging enabled -> %s", log_file)

    _CONFIGURED = True


def configure_logging_from_settings() -> None:
    """Configure logging using paths from app settings. Call once at startup."""
    from ..config import get_settings  # noqa: PLC0415
    settings = get_settings()
    log_file = settings.logs_dir / "pipeline.log"
    configure_logging(log_file=log_file)


def get_logger(name: str) -> logging.Logger:
    if not _CONFIGURED:
        configure_logging()
    return logging.getLogger(name)

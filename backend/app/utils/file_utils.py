"""File helpers: hashing, safe names, JSON IO."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

_SAFE_RE = re.compile(r"[^A-Za-z0-9._-]+")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def safe_filename(name: str) -> str:
    name = name.strip().replace(" ", "_")
    name = _SAFE_RE.sub("", name)
    return name or "file"


def detect_doc_type(filename: str, content_type: str = "") -> str:
    lower = filename.lower()
    if lower.endswith(".pdf") or "pdf" in content_type:
        return "pdf"
    if lower.endswith((".pptx", ".ppt")) or "presentation" in content_type:
        return "pptx"
    return "unknown"


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))

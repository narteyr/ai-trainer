"""ID generation helpers."""

from __future__ import annotations

import uuid


def _short(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


def document_id() -> str:
    return _short("doc")


def job_id() -> str:
    return _short("job")


def image_id() -> str:
    return _short("img")


def slide_id() -> str:
    return _short("slide")


def module_id() -> str:
    return _short("mod")


def fact_id() -> str:
    return _short("fact")

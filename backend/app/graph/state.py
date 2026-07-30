"""Shared LangGraph state.

The state carries identifiers plus the lightweight, text-based working artifacts
(analysis, plan, deck, validation). Large binaries (source files, images, the rendered
PPTX) live on disk / storage and are referenced by id or path, never embedded here.
"""

from __future__ import annotations

from typing import Any, Optional, TypedDict


class TrainingState(TypedDict, total=False):
    # identifiers / request
    job_id: str
    document_id: str
    audience: str
    training_goal: str
    instructions: str
    outputs: list[str]
    page_range: Optional[dict[str, int]]

    # topic-only source (no uploaded document)
    topic: str
    notes: str
    source_mode: str   # "document" | "topic"

    # working artifacts (serializable dicts)
    parsed: dict[str, Any]
    analysis: dict[str, Any]
    course_plan: dict[str, Any]
    module_contexts: list[dict]   # per-module filtered facts + image catalog
    deck: dict[str, Any]
    validation: dict[str, Any]
    image_lookup: dict[str, str]

    # control
    repair_attempts: int
    max_repair_attempts: int
    output_path: str
    error: str

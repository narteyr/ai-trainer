"""Job request / status schemas."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field, model_validator


class JobStatus(str, Enum):
    queued = "queued"
    ingesting = "ingesting"
    analyzing_sources = "analyzing_sources"
    planning_training = "planning_training"
    retrieving_context = "retrieving_context"
    generating_content = "generating_content"
    generating_annotations = "generating_annotations"
    validating = "validating"
    repairing = "repairing"
    rendering = "rendering"
    completed = "completed"
    failed = "failed"


class PageRange(BaseModel):
    start: int = Field(ge=1)
    end: int = Field(ge=1)


class JobRequest(BaseModel):
    # A job is sourced from EITHER an uploaded document (document_id) OR a topic
    # prompt (topic + optional notes). At least one must be provided.
    document_id: str | None = None
    topic: str = ""
    notes: str = ""
    audience: str = "General audience"
    training_goal: str = "Teach the key concepts from the source material"
    outputs: list[str] = Field(default_factory=lambda: ["pptx"])
    page_range: PageRange | None = None
    # Free-form authoring instructions ("skills") that steer how the course is
    # planned and written — e.g. "make it role-based", "one module per system".
    # Assembled by the UI from attached files and/or pasted text.
    instructions: str = ""

    @model_validator(mode="after")
    def _require_source(self) -> "JobRequest":
        if not (self.document_id and self.document_id.strip()) and not self.topic.strip():
            raise ValueError("Provide either a document_id or a topic")
        return self

    @property
    def is_topic_only(self) -> bool:
        return not (self.document_id and self.document_id.strip()) and bool(self.topic.strip())


class JobCreatedResponse(BaseModel):
    job_id: str
    status: JobStatus


class JobStatusResponse(BaseModel):
    job_id: str
    document_id: str
    status: JobStatus
    progress: int = 0
    current_step: str = ""
    error: str | None = None
    has_output: bool = False
    output_filename: str | None = None
    course_id: str | None = None
    token_usage: dict | None = None
    # Convenience flat fields derived from token_usage for quick dashboard reads
    total_cost_usd: float | None = None
    ocr_pages: int | None = None
    # Live page-extraction feed (last N events from the ring buffer)
    page_events: list[dict] = []

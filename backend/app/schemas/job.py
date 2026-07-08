"""Job request / status schemas."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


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
    document_id: str
    audience: str = "General audience"
    training_goal: str = "Teach the key concepts from the source material"
    outputs: list[str] = Field(default_factory=lambda: ["pptx"])
    page_range: PageRange | None = None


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

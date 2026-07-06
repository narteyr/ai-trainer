"""Node: parse the stored document into a normalized structure."""

from __future__ import annotations

from ..graph.state import TrainingState
from ..schemas.job import JobStatus
from ..services import document_service, job_service, storage_service, token_usage
from ..utils.logging import get_logger

logger = get_logger(__name__)


def ingest_document(state: TrainingState) -> TrainingState:
    job_id = state["job_id"]
    document_id = state["document_id"]
    token_usage.set_stage_context("ingest")
    job_service.update_status(job_id, JobStatus.ingesting)

    page_range = None
    pr = state.get("page_range")
    if pr:
        page_range = (pr["start"], pr["end"])

    parsed = document_service.parse_document(document_id, page_range)

    image_lookup = {img.image_id: img.path for img in parsed.images}

    return {
        "parsed": parsed.model_dump(),
        "image_lookup": image_lookup,
    }

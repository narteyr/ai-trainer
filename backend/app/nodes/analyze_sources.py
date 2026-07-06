"""Node: analyze parsed sources and extract structured facts."""

from __future__ import annotations

from ..graph.state import TrainingState
from ..schemas.document import ParsedDocument
from ..schemas.job import JobStatus
from ..services import job_service, model_service


def analyze_sources(state: TrainingState) -> TrainingState:
    job_service.update_status(state["job_id"], JobStatus.analyzing_sources)
    parsed = ParsedDocument(**state["parsed"])
    analysis = model_service.analyze_sources(parsed)
    return {"analysis": analysis.model_dump()}

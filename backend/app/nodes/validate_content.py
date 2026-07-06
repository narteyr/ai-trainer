"""Node: validate the generated deck against structural rules and source facts."""

from __future__ import annotations

from ..graph.state import TrainingState
from ..schemas.fact import SourceAnalysis
from ..schemas.job import JobStatus
from ..schemas.slide import TrainingDeck
from ..services import job_service, model_service, token_usage


def validate_content(state: TrainingState) -> TrainingState:
    token_usage.set_stage_context("validate")
    job_service.update_status(state["job_id"], JobStatus.validating)
    deck = TrainingDeck(**state["deck"])
    analysis = SourceAnalysis(**state["analysis"])
    result = model_service.validate_deck(deck, analysis)
    return {"validation": result.model_dump()}

"""Node: repair deck issues flagged by validation, then loop back to validate."""

from __future__ import annotations

from ..graph.state import TrainingState
from ..schemas.job import JobStatus
from ..schemas.slide import TrainingDeck
from ..schemas.validation import ValidationIssue, ValidationResult
from ..services import job_service, model_service, token_usage


def repair_content(state: TrainingState) -> TrainingState:
    attempts = state.get("repair_attempts", 0) + 1
    token_usage.set_stage_context("repair")
    job_service.update_status(
        state["job_id"],
        JobStatus.repairing,
        step=f"Repairing content issues (attempt {attempts})",
    )
    deck = TrainingDeck(**state["deck"])
    validation = ValidationResult(**state["validation"])
    issues: list[ValidationIssue] = validation.issues
    repaired = model_service.repair_deck(deck, issues)
    return {"deck": repaired.model_dump(), "repair_attempts": attempts}

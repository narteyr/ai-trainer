"""Node: generate the training deck (slides) from the plan and analysis."""

from __future__ import annotations

from ..graph.state import TrainingState
from ..schemas.course import CoursePlan
from ..schemas.document import ParsedDocument
from ..schemas.fact import SourceAnalysis
from ..schemas.job import JobStatus
from ..services import job_service, model_service, token_usage


def generate_content(state: TrainingState) -> TrainingState:
    token_usage.set_stage_context("generate_content")
    job_service.update_status(state["job_id"], JobStatus.generating_content)
    plan = CoursePlan(**state["course_plan"])
    analysis = SourceAnalysis(**state["analysis"])
    parsed = ParsedDocument(**state["parsed"])
    deck = model_service.generate_slides(
        plan, analysis, parsed,
        outputs=state.get("outputs", ["pptx"]),
        module_contexts=state.get("module_contexts"),
        instructions=state.get("instructions", ""),
    )
    return {"deck": deck.model_dump()}

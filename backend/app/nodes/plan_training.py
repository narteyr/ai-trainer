"""Node: build a course plan from the source analysis."""

from __future__ import annotations

from ..graph.state import TrainingState
from ..schemas.fact import SourceAnalysis
from ..schemas.job import JobStatus
from ..services import job_service, model_service, token_usage


def plan_training(state: TrainingState) -> TrainingState:
    token_usage.set_stage_context("plan_training")
    job_service.update_status(state["job_id"], JobStatus.planning_training)
    analysis = SourceAnalysis(**state["analysis"])
    plan = model_service.plan_training(
        analysis,
        audience=state.get("audience", ""),
        goal=state.get("training_goal", ""),
        instructions=state.get("instructions", ""),
    )
    return {"course_plan": plan.model_dump()}

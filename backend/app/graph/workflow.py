"""Assemble and run the LangGraph training-generation workflow.

START → ingest_document → analyze_sources → plan_training → retrieve_context
      → generate_content → plan_annotations → validate_content
            ├── valid   → render_course → END
            └── invalid → repair_content → validate_content → ...

render_course produces the course-player JSON (the primary deliverable).
PPTX is rendered on demand via the courses export endpoint.
"""

from __future__ import annotations

from functools import lru_cache

from langgraph.graph import END, START, StateGraph

from ..nodes.analyze_sources import analyze_sources
from ..nodes.generate_content import generate_content
from ..nodes.ingest_document import ingest_document
from ..nodes.plan_annotations import plan_annotations
from ..nodes.plan_training import plan_training
from ..nodes.render_course import render_course
from ..nodes.repair_content import repair_content
from ..nodes.retrieve_context import retrieve_context
from ..nodes.synthesize_analysis import synthesize_analysis
from ..nodes.validate_content import validate_content
from ..schemas.job import JobRequest, JobStatus
from ..services import job_service
from ..utils.logging import get_logger
from .routing import route_after_validation, route_by_source
from .state import TrainingState

logger = get_logger(__name__)


@lru_cache
def build_workflow():
    graph = StateGraph(TrainingState)

    graph.add_node("ingest_document", ingest_document)
    graph.add_node("analyze_sources", analyze_sources)
    graph.add_node("synthesize_analysis", synthesize_analysis)
    graph.add_node("plan_training", plan_training)
    graph.add_node("retrieve_context", retrieve_context)
    graph.add_node("generate_content", generate_content)
    graph.add_node("plan_annotations", plan_annotations)
    graph.add_node("validate_content", validate_content)
    graph.add_node("repair_content", repair_content)
    graph.add_node("render_course", render_course)

    graph.add_conditional_edges(
        START,
        route_by_source,
        {"document": "ingest_document", "topic": "synthesize_analysis"},
    )
    graph.add_edge("ingest_document", "analyze_sources")
    graph.add_edge("analyze_sources", "plan_training")
    graph.add_edge("synthesize_analysis", "plan_training")
    graph.add_edge("plan_training", "retrieve_context")
    graph.add_edge("retrieve_context", "generate_content")
    graph.add_edge("generate_content", "plan_annotations")
    graph.add_edge("plan_annotations", "validate_content")
    graph.add_conditional_edges(
        "validate_content",
        route_after_validation,
        {"repair": "repair_content", "render": "render_course"},
    )
    graph.add_edge("repair_content", "validate_content")
    graph.add_edge("render_course", END)

    return graph.compile()


def run_job(job_id: str, request: JobRequest) -> None:
    """Execute the workflow for a job. Intended to run in a background task."""
    from ..services import token_usage

    workflow = build_workflow()
    token_usage.set_job_context(job_id)
    initial: TrainingState = {
        "job_id": job_id,
        "document_id": request.document_id or job_id,
        "topic": request.topic,
        "notes": request.notes,
        "source_mode": "topic" if request.is_topic_only else "document",
        "audience": request.audience,
        "training_goal": request.training_goal,
        "instructions": request.instructions,
        "outputs": request.outputs,
        "page_range": request.page_range.model_dump() if request.page_range else None,
        "repair_attempts": 0,
        "max_repair_attempts": 2,
    }
    try:
        # recursion_limit gives room for the validate/repair loop
        workflow.invoke(initial, config={"recursion_limit": 50})
    except Exception as exc:  # noqa: BLE001
        logger.exception("Workflow failed for job %s", job_id)
        job_service.set_error(job_id, str(exc))
    finally:
        token_usage.set_job_context(None)

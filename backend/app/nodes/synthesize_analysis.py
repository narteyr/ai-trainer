"""Node: synthesize an analysis for topic-only jobs (no source document).

Replaces ingest_document + analyze_sources when a job is sourced from a topic prompt
rather than an uploaded file. It writes a valid but empty ParsedDocument plus a
SourceAnalysis synthesized from the topic/notes, so every downstream node behaves
exactly as it would for a document-backed job (just with no images).
"""

from __future__ import annotations

from ..graph.state import TrainingState
from ..schemas.document import ParsedDocument
from ..schemas.job import JobStatus
from ..services import job_service, model_service, token_usage


def synthesize_analysis(state: TrainingState) -> TrainingState:
    token_usage.set_stage_context("synthesize_analysis")
    job_service.update_status(state["job_id"], JobStatus.analyzing_sources)

    analysis = model_service.synthesize_analysis(
        topic=state.get("topic", ""),
        notes=state.get("notes", ""),
        audience=state.get("audience", ""),
        goal=state.get("training_goal", ""),
    )

    empty_parsed = ParsedDocument(
        document_id=state["document_id"],
        doc_type="topic",
        page_count=0,
        pages=[],
        images=[],
    )

    return {
        "analysis": analysis.model_dump(),
        "parsed": empty_parsed.model_dump(),
        "image_lookup": {},
    }

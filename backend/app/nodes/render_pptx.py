"""Node: render the validated deck to an editable PPTX and finalize the job."""

from __future__ import annotations

from pathlib import Path

from ..graph.state import TrainingState
from ..schemas.job import JobStatus
from ..schemas.slide import TrainingDeck
from ..services import job_service, pptx_renderer, storage_service, token_usage


def render_pptx(state: TrainingState) -> TrainingState:
    job_id = state["job_id"]
    token_usage.set_stage_context("render")
    job_service.update_status(job_id, JobStatus.rendering)

    deck = TrainingDeck(**state["deck"])
    image_lookup = dict(state.get("image_lookup", {}))

    out_path = storage_service.output_pptx_path(job_id)
    pptx_renderer.render_deck(deck, out_path, image_lookup)

    job_service.set_output(job_id, str(out_path), Path(out_path).name)

    # store preview spec for the frontend
    job_service.set_preview(
        job_id,
        {
            "course_plan": state.get("course_plan"),
            "analysis_summary": (state.get("analysis") or {}).get("summary", ""),
            "deck": state.get("deck"),
            "validation": state.get("validation"),
        },
    )

    job_service.update_status(job_id, JobStatus.completed)

    # Log complete cost summary for analysis
    record = job_service.get_job(job_id)
    if record:
        u = record.get("token_usage", {})
        import logging  # noqa: PLC0415
        logging.getLogger(__name__).info(
            "Job %s COST SUMMARY | OCR: %d pages=$%.4f | LLM: %d tokens=$%.4f | TOTAL=$%.4f | by_stage=%s",
            job_id,
            u.get("ocr_pages", 0), u.get("ocr_cost_usd", 0.0),
            u.get("total_tokens", 0), u.get("llm_cost_usd") or 0.0,
            u.get("total_cost_usd") or 0.0,
            {s: f"${v['cost_usd']:.4f}" for s, v in u.get("by_stage", {}).items()},
        )

    return {"output_path": str(out_path)}

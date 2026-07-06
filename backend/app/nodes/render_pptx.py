"""Node: render the validated deck to an editable PPTX and finalize the job."""

from __future__ import annotations

from pathlib import Path

from ..graph.state import TrainingState
from ..schemas.job import JobStatus
from ..schemas.slide import TrainingDeck
from ..services import job_service, pptx_renderer, storage_service


def render_pptx(state: TrainingState) -> TrainingState:
    job_id = state["job_id"]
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
    return {"output_path": str(out_path)}

"""Node: plan and render screenshot callouts for screenshot slides."""

from __future__ import annotations

from pathlib import Path

from ..graph.state import TrainingState
from ..schemas.document import ParsedDocument
from ..schemas.job import JobStatus
from ..schemas.slide import TrainingDeck
from ..services import annotation_service, job_service, model_service, storage_service, token_usage
from ..utils.logging import get_logger

logger = get_logger(__name__)


def plan_annotations(state: TrainingState) -> TrainingState:
    token_usage.set_stage_context("plan_annotations")
    job_service.update_status(state["job_id"], JobStatus.generating_annotations)
    deck = TrainingDeck(**state["deck"])
    parsed = ParsedDocument(**state["parsed"])
    image_lookup = dict(state.get("image_lookup", {}))

    page_by_number = {p.page_number: p for p in parsed.pages}

    for slide in deck.slides:
        if slide.layout != "screenshot" or not slide.image_id:
            continue
        source_path = image_lookup.get(slide.image_id)
        if not source_path or not Path(source_path).exists():
            continue

        page = None
        if slide.source_pages:
            page = page_by_number.get(slide.source_pages[0])

        annotations = model_service.plan_annotations(slide, page, image_path=source_path)
        slide.annotations = annotations

        annotated_id = f"{slide.image_id}_annotated"
        out_path = storage_service.image_path(parsed.document_id, annotated_id, "png")
        try:
            annotation_service.annotate_image(Path(source_path), annotations, out_path)
            # point the slide at the annotated image for rendering
            image_lookup[slide.image_id] = str(out_path)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Annotation render failed for slide %s: %s", slide.slide_id, exc)

    return {"deck": deck.model_dump(), "image_lookup": image_lookup}

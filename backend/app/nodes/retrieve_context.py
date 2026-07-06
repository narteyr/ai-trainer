"""Node: build per-module retrieval contexts (facts + image catalog) from the course plan.

Sits between plan_training and generate_content. Uses module.source_pages to filter
facts and images from the already-parsed document — no extra LLM calls, no embeddings.
Each module gets a compact, focused context the slide-generation LLM can use directly.
"""

from __future__ import annotations

from ..graph.state import TrainingState
from ..schemas.course import CoursePlan
from ..schemas.document import DocumentImage, ParsedDocument, ParsedPage
from ..schemas.fact import Fact, SourceAnalysis
from ..schemas.job import JobStatus
from ..services import job_service
from ..utils.logging import get_logger

logger = get_logger(__name__)

_MAX_IMAGES_PER_MODULE = 5
_DESCRIPTION_CHARS = 200


def _image_description(img: DocumentImage, page: ParsedPage | None) -> str:
    if page is None:
        return f"Page {img.page_number}"
    prefix = page.title or f"Page {img.page_number}"
    if page.markdown:
        body = page.markdown.strip()[:_DESCRIPTION_CHARS]
    elif page.text:
        body = " ".join(page.text[:3])[:_DESCRIPTION_CHARS]
    else:
        return prefix
    return f"{prefix}: {body}" if body else prefix


def _build_module_context(
    module,
    facts: list[Fact],
    images: list[DocumentImage],
    pages_by_num: dict[int, ParsedPage],
) -> dict:
    module_pages = set(module.source_pages)

    # Filter facts whose source_pages overlap with this module's pages
    if module_pages:
        relevant_facts = [
            f for f in facts if module_pages.intersection(f.source_pages)
        ]
    else:
        relevant_facts = []

    # Filter images to this module's pages; embedded images listed first
    module_images = [img for img in images if img.page_number in module_pages]
    module_images.sort(key=lambda img: (0 if img.kind == "embedded" else 1, img.page_number))
    module_images = module_images[:_MAX_IMAGES_PER_MODULE]

    image_catalog = [
        {
            "image_id": img.image_id,
            "page": img.page_number,
            "kind": img.kind,
            "description": _image_description(img, pages_by_num.get(img.page_number)),
        }
        for img in module_images
    ]

    return {
        "module_id": module.module_id,
        "title": module.title,
        "learning_objectives": module.learning_objectives,
        "source_pages": module.source_pages,
        "relevant_facts": [f.model_dump() for f in relevant_facts],
        "image_catalog": image_catalog,
    }


def retrieve_context(state: TrainingState) -> TrainingState:
    job_id = state["job_id"]
    job_service.update_status(job_id, JobStatus.retrieving_context)

    plan = CoursePlan(**state["course_plan"])
    analysis = SourceAnalysis(**state["analysis"])
    parsed = ParsedDocument(**state["parsed"])

    pages_by_num: dict[int, ParsedPage] = {p.page_number: p for p in parsed.pages}

    module_contexts = [
        _build_module_context(module, analysis.facts, parsed.images, pages_by_num)
        for module in plan.modules
    ]

    total_images = sum(len(ctx["image_catalog"]) for ctx in module_contexts)
    logger.info(
        "retrieve_context: %d modules, %d total catalog images",
        len(module_contexts),
        total_images,
    )

    return {"module_contexts": module_contexts}

"""Node: assemble the validated deck into the course-player JSON and finalize the job.

The course preserves original source slides as untouched visual evidence
(full-page renders produced at parse time). All generated training content —
summaries, points, callouts, checkpoints, quizzes — lives beside the slide in
the lesson side panel, never drawn onto the image. PPTX becomes an on-demand
export from the stored course (see the courses router).
"""

from __future__ import annotations

from datetime import date

from ..graph.state import TrainingState
from ..schemas.course import Course, CourseLesson, CoursePlan, CourseResource, CourseSection
from ..schemas.job import JobStatus
from ..schemas.slide import SlideSpec, TrainingDeck
from ..services import course_service, job_service, storage_service, token_usage
from ..utils.logging import get_logger

logger = get_logger(__name__)

_PAGE_RENDER_KINDS = ("slide_render", "page_render")


def render_course(state: TrainingState) -> TrainingState:
    job_id = state["job_id"]
    document_id = state["document_id"]
    token_usage.set_stage_context("render")
    job_service.update_status(job_id, JobStatus.rendering, "Assembling course")

    deck = TrainingDeck(**state["deck"])
    plan = CoursePlan(**(state.get("course_plan") or {}))
    parsed = storage_service.load_parsed_document(document_id)
    meta = storage_service.load_document_meta(document_id)
    source_filename = meta.filename if meta else ""

    # page number -> untouched full-page render of the original slide
    page_renders: dict[int, str] = {}
    if parsed:
        for img in parsed.images:
            if img.kind in _PAGE_RENDER_KINDS and img.page_number not in page_renders:
                page_renders[img.page_number] = img.image_id

    course = Course(
        course_id=job_id,
        job_id=job_id,
        document_id=document_id,
        title=deck.title or plan.title,
        subtitle=state.get("training_goal", ""),
        version=f"{date.today().isoformat()} | v1",
        audience=state.get("audience", ""),
        training_goal=state.get("training_goal", ""),
        resources=_build_resources(source_filename),
        sections=_build_sections(deck, plan, document_id, page_renders, source_filename),
    )

    course_service.save_course(course, note="generated")
    job_service.set_course(job_id, course.course_id)

    # keep the existing preview endpoint working for the current frontend
    job_service.set_preview(
        job_id,
        {
            "course_plan": state.get("course_plan"),
            "analysis_summary": (state.get("analysis") or {}).get("summary", ""),
            "deck": state.get("deck"),
            "validation": state.get("validation"),
            "course_id": course.course_id,
        },
    )
    job_service.update_status(job_id, JobStatus.completed)

    record = job_service.get_job(job_id)
    if record:
        u = record.get("token_usage", {})
        logger.info(
            "Job %s COST SUMMARY | OCR: %d pages=$%.4f | LLM: %d tokens=$%.4f | TOTAL=$%.4f",
            job_id,
            u.get("ocr_pages", 0), u.get("ocr_cost_usd", 0.0),
            u.get("total_tokens", 0), u.get("llm_cost_usd") or 0.0,
            u.get("total_cost_usd") or 0.0,
        )

    return {"output_path": ""}


def build_course_from_job(job_id: str) -> Course | None:
    """Backfill a course for a legacy completed job (pre-course-player era).

    Older jobs rendered straight to PPTX but stored the generated deck and
    plan in their preview — enough to assemble the same course artifact the
    pipeline produces today.
    """
    record = job_service.get_job(job_id)
    preview = (record or {}).get("preview") or {}
    if not record or not preview.get("deck"):
        return None

    document_id = record["document_id"]
    deck = TrainingDeck(**preview["deck"])
    plan = CoursePlan(**(preview.get("course_plan") or {}))
    parsed = storage_service.load_parsed_document(document_id)
    meta = storage_service.load_document_meta(document_id)
    source_filename = meta.filename if meta else ""

    page_renders: dict[int, str] = {}
    if parsed:
        for img in parsed.images:
            if img.kind in _PAGE_RENDER_KINDS and img.page_number not in page_renders:
                page_renders[img.page_number] = img.image_id

    course = Course(
        course_id=job_id,
        job_id=job_id,
        document_id=document_id,
        title=deck.title or plan.title,
        subtitle=plan.training_goal,
        version=f"{date.today().isoformat()} | migrated",
        audience=plan.audience or deck.audience,
        training_goal=plan.training_goal,
        resources=_build_resources(source_filename),
        sections=_build_sections(deck, plan, document_id, page_renders, source_filename),
    )
    course = course_service.save_course(course, note="migrated from job preview")
    job_service.set_course(job_id, course.course_id)
    logger.info("Migrated legacy job %s into a course", job_id)
    return course


def _build_resources(source_filename: str) -> list[CourseResource]:
    resources = []
    if source_filename:
        resources.append(CourseResource(
            label=source_filename,
            detail="Original source document this course was generated from.",
        ))
    return resources


def _build_sections(
    deck: TrainingDeck,
    plan: CoursePlan,
    document_id: str,
    page_renders: dict[int, str],
    source_filename: str,
) -> list[CourseSection]:
    """Walk deck slides in order; 'section' layouts open a new section."""
    sections: list[CourseSection] = []
    current = CourseSection(id="overview", title="Overview")
    # Sections are created from 'section' slides, which the generator emits one
    # per plan module in order — so the Nth section maps to the Nth module.
    module_pages: list[list[int]] = [sorted(m.source_pages) for m in plan.modules]
    current_module = -1
    used_pages: set[int] = set()

    for idx, slide in enumerate(deck.slides):
        if slide.layout == "title":
            continue
        if slide.layout == "section":
            if current.lessons:
                sections.append(current)
            current = CourseSection(
                id=_slug(slide.title) or f"section-{len(sections) + 1}",
                title=slide.title or f"Section {len(sections) + 1}",
                summary=" ".join(slide.bullets[:1]),
            )
            current_module += 1
            continue
        lesson = _slide_to_lesson(slide, idx, document_id, page_renders, source_filename, current.title)
        if lesson.slide_image_id:
            used_pages.add(lesson.source_page or -1)
        else:
            # Deterministic fallback: no render for the cited page (or no citation
            # at all), so borrow the first unused page render from this lesson's
            # module. The page still belongs to the module the lesson teaches,
            # so the evidence stays honest.
            candidates = (
                module_pages[current_module]
                if 0 <= current_module < len(module_pages)
                else []
            )
            for page in ([lesson.source_page] if lesson.source_page else []) + candidates:
                if page and page not in used_pages and page in page_renders:
                    image_id = page_renders[page]
                    lesson.slide_image_id = image_id
                    lesson.slide_image_url = f"/api/assets/{document_id}/images/{image_id}"
                    lesson.source_page = page
                    used_pages.add(page)
                    break
        current.lessons.append(lesson)

    if current.lessons:
        sections.append(current)
    return sections


def _slide_to_lesson(
    slide: SlideSpec,
    idx: int,
    document_id: str,
    page_renders: dict[int, str],
    source_filename: str,
    section_title: str,
) -> CourseLesson:
    source_page = slide.source_pages[0] if slide.source_pages else None
    # evidence priority: full-page render of the source slide, else the
    # embedded image the model picked during generation
    image_id = page_renders.get(source_page) if source_page else None
    image_id = image_id or slide.image_id

    summary = slide.speaker_notes.strip()
    points = list(slide.bullets)

    return CourseLesson(
        id=slide.slide_id or f"lesson-{idx + 1}",
        eyebrow=section_title,
        title=slide.title or f"Lesson {idx + 1}",
        summary=summary,
        points=points,
        quiz=slide.quiz,
        speaker_notes=slide.speaker_notes,
        layout="quiz" if slide.layout == "quiz" else "content",
        slide_image_id=image_id,
        slide_image_url=f"/api/assets/{document_id}/images/{image_id}" if image_id else "",
        source_page=source_page,
        source_file=source_filename,
    )


def _slug(text: str) -> str:
    out = "".join(c.lower() if c.isalnum() else "-" for c in (text or "").strip())
    while "--" in out:
        out = out.replace("--", "-")
    return out.strip("-")[:60]

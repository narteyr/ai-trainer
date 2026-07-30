"""Course persistence with append-only revisions.

The course (see schemas.course.Course) is the primary deliverable. Every
change — initial generation, a chat-assistant edit, a revert — is appended as
a new revision so the UI can show history and offer one-click undo. The
course_id equals the job_id that generated it (POC simplification).
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from ..schemas.course import Course, CourseLesson
from ..schemas.slide import SlideSpec, TrainingDeck
from ..utils.file_utils import read_json, write_json
from . import storage_service


def _course_dir(course_id: str) -> Path:
    return storage_service.generated_dir(course_id) / "course"


def _revisions_dir(course_id: str) -> Path:
    d = _course_dir(course_id) / "revisions"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _current_path(course_id: str) -> Path:
    return _course_dir(course_id) / "current.json"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ---- save / load ----

def save_course(course: Course, note: str = "") -> Course:
    """Persist as the current course and append a revision snapshot."""
    revisions = list_revisions(course.course_id)
    course.revision = (revisions[-1]["revision"] + 1) if revisions else 0
    course.updated_at = _now()
    if not course.created_at:
        course.created_at = course.updated_at

    payload = course.model_dump()
    rev_path = _revisions_dir(course.course_id) / f"rev_{course.revision:04d}.json"
    write_json(rev_path, {"note": note, "saved_at": course.updated_at, "course": payload})
    write_json(_current_path(course.course_id), payload)
    return course


def load_course(course_id: str) -> Course | None:
    path = _current_path(course_id)
    if not path.exists():
        return None
    return Course(**read_json(path))


def resolve_course(course_id: str) -> Course | None:
    """Load saved course JSON, or build from a legacy job record if needed."""
    course = load_course(course_id)
    if course is not None:
        return course
    from ..nodes.render_course import build_course_from_job  # noqa: PLC0415
    return build_course_from_job(course_id)


def list_courses() -> list[dict]:
    """Library view: every generated course, newest first."""
    from ..config import get_settings  # noqa: PLC0415
    out = []
    generated = get_settings().generated_dir
    if not generated.exists():
        return out
    for current in generated.glob("*/course/current.json"):
        try:
            data = read_json(current)
        except Exception:  # noqa: BLE001
            continue
        out.append({
            "course_id": data.get("course_id", current.parent.parent.name),
            "title": data.get("title", "Untitled course"),
            "subtitle": data.get("subtitle", ""),
            "version": data.get("version", ""),
            "updated_at": data.get("updated_at", ""),
            "revision": data.get("revision", 0),
            "sections": len(data.get("sections", [])),
            "lessons": sum(len(s.get("lessons", [])) for s in data.get("sections", [])),
        })
    out.sort(key=lambda c: c["updated_at"], reverse=True)
    return out


def list_revisions(course_id: str) -> list[dict]:
    out = []
    rev_dir = _course_dir(course_id) / "revisions"
    if not rev_dir.exists():
        return out
    for path in sorted(rev_dir.glob("rev_*.json")):
        data = read_json(path)
        out.append({
            "revision": int(path.stem.split("_")[1]),
            "saved_at": data.get("saved_at", ""),
            "note": data.get("note", ""),
        })
    return out


def load_revision(course_id: str, revision: int) -> Course | None:
    path = _course_dir(course_id) / "revisions" / f"rev_{revision:04d}.json"
    if not path.exists():
        return None
    return Course(**read_json(path)["course"])


def revert_to_revision(course_id: str, revision: int) -> Course | None:
    """Restore an old revision by appending it as a new one (history is never lost)."""
    old = load_revision(course_id, revision)
    if old is None:
        return None
    return save_course(old, note=f"revert to revision {revision}")


# ---- PPTX export mapping ----

def course_to_deck(course: Course) -> TrainingDeck:
    """Map the course back onto the deck schema so pptx_renderer can export it."""
    slides: list[SlideSpec] = []
    slides.append(SlideSpec(slide_id="title", layout="title", title=course.title,
                            bullets=[course.subtitle] if course.subtitle else []))
    for section in course.sections:
        slides.append(SlideSpec(slide_id=f"section-{section.id}", layout="section",
                                title=section.title, bullets=[section.summary] if section.summary else []))
        for lesson in section.lessons:
            slides.append(_lesson_to_slide(lesson))
    return TrainingDeck(title=course.title, audience=course.audience, slides=slides)


def _lesson_to_slide(lesson: CourseLesson) -> SlideSpec:
    bullets = list(lesson.points)
    if lesson.callout:
        bullets.append(lesson.callout)
    if lesson.checkpoint:
        bullets.append(f"Checkpoint: {lesson.checkpoint.prompt}")
    layout = "quiz" if lesson.quiz else ("screenshot" if lesson.slide_image_id else "content")
    return SlideSpec(
        slide_id=lesson.id,
        layout=layout,
        title=lesson.title,
        bullets=bullets,
        speaker_notes=lesson.speaker_notes or lesson.summary,
        image_id=lesson.slide_image_id,
        quiz=lesson.quiz,
        source_pages=[lesson.source_page] if lesson.source_page else [],
    )


def export_image_lookup(course: Course) -> dict[str, str]:
    """image_id → file path for every slide image referenced by the course."""
    lookup: dict[str, str] = {}
    img_dir = storage_service.image_dir(course.document_id)
    for section in course.sections:
        for lesson in section.lessons:
            if not lesson.slide_image_id or lesson.slide_image_id in lookup:
                continue
            for ext in ("png", "jpg", "jpeg"):
                candidate = img_dir / f"{lesson.slide_image_id}.{ext}"
                if candidate.exists():
                    lookup[lesson.slide_image_id] = str(candidate)
                    break
    return lookup

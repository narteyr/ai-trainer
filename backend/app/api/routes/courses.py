"""Course endpoints: fetch the player JSON, revision history, revert, PPTX export."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from ...schemas.course import Course
from ...services import course_edit_service, course_service, job_service, pptx_renderer, storage_service

router = APIRouter(prefix="/api/courses", tags=["courses"])


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    message: str
    history: list[ChatMessage] = Field(default_factory=list)


def _get_course_or_404(course_id: str) -> Course:
    course = course_service.load_course(course_id)
    if course is None:
        # legacy job from before the course-player pivot? build it now
        from ...nodes.render_course import build_course_from_job
        course = build_course_from_job(course_id)
    if course is None:
        raise HTTPException(status_code=404, detail="Course not found")
    return course


@router.get("")
async def list_courses() -> list[dict]:
    """Course library: every generated course, newest first."""
    return course_service.list_courses()


@router.get("/{course_id}")
async def get_course(course_id: str) -> dict:
    return _get_course_or_404(course_id).model_dump()


@router.get("/{course_id}/revisions")
async def get_revisions(course_id: str) -> list[dict]:
    _get_course_or_404(course_id)
    return course_service.list_revisions(course_id)


@router.get("/{course_id}/revisions/{revision}")
async def get_revision(course_id: str, revision: int) -> dict:
    course = course_service.load_revision(course_id, revision)
    if course is None:
        raise HTTPException(status_code=404, detail="Revision not found")
    return course.model_dump()


@router.post("/{course_id}/revisions/{revision}/revert")
async def revert_revision(course_id: str, revision: int) -> dict:
    course = course_service.revert_to_revision(course_id, revision)
    if course is None:
        raise HTTPException(status_code=404, detail="Revision not found")
    return course.model_dump()


@router.post("/{course_id}/chat")
async def chat_edit(course_id: str, request: ChatRequest) -> dict:
    """One chat turn: the assistant edits the course via validated tools only."""
    _get_course_or_404(course_id)
    try:
        return await run_in_threadpool(
            course_edit_service.run_chat_turn,
            course_id,
            request.message,
            [m.model_dump() for m in request.history],
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{course_id}/export")
async def export_pptx(course_id: str):
    """Render the current course to an editable PPTX snapshot on demand."""
    course = _get_course_or_404(course_id)
    deck = course_service.course_to_deck(course)
    image_lookup = course_service.export_image_lookup(course)

    filename = "training_deck.pptx"
    out_path = storage_service.output_pptx_path(course.job_id or course_id, filename)
    pptx_renderer.render_deck(deck, out_path, image_lookup)

    # keep the legacy job download endpoint working after an export
    if course.job_id:
        job_service.set_output(course.job_id, str(out_path), filename)

    return FileResponse(
        path=out_path,
        filename=filename,
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
    )

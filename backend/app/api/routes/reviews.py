"""Course review workflow: invites, reviewer access, approval."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from ...schemas.review import ReviewRole
from ...services import course_service, review_service

router = APIRouter(tags=["reviews"])


class StartReviewRequest(BaseModel):
    owner_email: str = ""
    due_at: str | None = None


class InviteRequest(BaseModel):
    emails: list[str] = Field(default_factory=list)
    role: ReviewRole = ReviewRole.reviewer
    names: dict[str, str] = Field(default_factory=dict)
    section_ids: list[str] = Field(default_factory=list)


class CommentRequest(BaseModel):
    body: str
    lesson_id: str | None = None


class DecisionRequest(BaseModel):
    decision: str  # approve | request_changes
    note: str = ""


def _course_or_404(course_id: str):
    course = course_service.resolve_course(course_id)
    if course is None:
        raise HTTPException(status_code=404, detail="Course not found")
    return course


def _summary_dict(course_id: str):
    review = review_service.get_or_create_review(course_id)
    course = course_service.resolve_course(course_id)
    return review_service.build_summary(review, course).model_dump()


@router.get("/api/courses/{course_id}/reviews")
async def get_review_status(course_id: str) -> dict:
    _course_or_404(course_id)
    return _summary_dict(course_id)


@router.post("/api/courses/{course_id}/reviews")
async def start_review(course_id: str, request: StartReviewRequest) -> dict:
    _course_or_404(course_id)
    await run_in_threadpool(
        review_service.start_review,
        course_id,
        request.owner_email,
        request.due_at,
    )
    return _summary_dict(course_id)


@router.post("/api/courses/{course_id}/reviews/invites")
async def invite_reviewers(course_id: str, request: InviteRequest) -> dict:
    _course_or_404(course_id)
    if not request.emails:
        raise HTTPException(status_code=400, detail="At least one email is required")
    review = await run_in_threadpool(
        review_service.add_invites,
        course_id,
        request.emails,
        request.role,
        request.names,
        request.section_ids,
    )
    course = course_service.resolve_course(course_id)
    summary = review_service.build_summary(review, course)
    payload = summary.model_dump()
    invited = {_e.strip().lower() for _e in request.emails}
    payload["invite_links"] = {
        inv.email: review_service.review_link_path(inv.token)
        for inv in review.invites
        if inv.email in invited
    }
    return payload


@router.post("/api/courses/{course_id}/reviews/resolve")
async def resolve_changes(course_id: str) -> dict:
    _course_or_404(course_id)
    review = await run_in_threadpool(review_service.resolve_changes, course_id)
    if review is None:
        raise HTTPException(status_code=404, detail="Review not found")
    course = course_service.resolve_course(course_id)
    return review_service.build_summary(review, course).model_dump()


@router.post("/api/courses/{course_id}/reviews/comments/{comment_id}/resolve")
async def resolve_comment(course_id: str, comment_id: str) -> dict:
    _course_or_404(course_id)
    comment = await run_in_threadpool(review_service.resolve_comment, course_id, comment_id)
    if comment is None:
        raise HTTPException(status_code=404, detail="Comment not found")
    return _summary_dict(course_id)


@router.post("/api/courses/{course_id}/reviews/publish")
async def publish_course(course_id: str) -> dict:
    _course_or_404(course_id)
    try:
        await run_in_threadpool(review_service.publish_course, course_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _summary_dict(course_id)


@router.get("/api/review-access/{token}")
async def get_review_access(token: str) -> dict:
    found = await run_in_threadpool(review_service.find_invite_by_token, token)
    if not found:
        raise HTTPException(status_code=404, detail="Invalid or expired review link")
    review, invite = found
    course = review_service.course_for_invite(review.course_id, invite)
    if course is None:
        raise HTTPException(status_code=404, detail="Course not found")

    full_course = course_service.resolve_course(review.course_id)
    section_titles = {}
    if full_course:
        section_titles = {s.id: s.title for s in full_course.sections}

    assigned_sections = [
        {"id": sid, "title": section_titles.get(sid, sid)}
        for sid in (invite.section_ids or [s.id for s in full_course.sections] if full_course else [])
    ]

    return {
        "invite": invite.model_dump(),
        "review": {
            "review_id": review.review_id,
            "course_id": review.course_id,
            "status": review.status,
            "revision": review.revision,
        },
        "course": course.model_dump(),
        "assigned_sections": assigned_sections,
        "scope_label": review_service.format_invite_scope(invite, full_course),
        "comments": [c.model_dump() for c in review.comments],
        "can_approve": invite.role == ReviewRole.approver,
    }


@router.post("/api/review-access/{token}/open")
async def mark_review_opened(token: str) -> dict:
    found = await run_in_threadpool(review_service.mark_opened, token)
    if not found:
        raise HTTPException(status_code=404, detail="Invalid or expired review link")
    review, invite = found
    return {"invite": invite.model_dump(), "status": review.status}


@router.post("/api/review-access/{token}/comments")
async def add_review_comment(token: str, request: CommentRequest) -> dict:
    if not request.body.strip():
        raise HTTPException(status_code=400, detail="Comment body is required")
    try:
        comment = await run_in_threadpool(
            review_service.add_comment,
            token,
            request.body,
            request.lesson_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if comment is None:
        raise HTTPException(status_code=404, detail="Invalid or expired review link")
    return comment.model_dump()


@router.post("/api/review-access/{token}/decision")
async def submit_review_decision(token: str, request: DecisionRequest) -> dict:
    try:
        found = await run_in_threadpool(
            review_service.record_decision,
            token,
            request.decision,
            request.note,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not found:
        raise HTTPException(status_code=404, detail="Invalid or expired review link")
    review, invite = found
    course = course_service.resolve_course(review.course_id)
    summary = review_service.build_summary(review, course)
    return {
        "invite": invite.model_dump(),
        "status": review.status,
        "can_publish": summary.can_publish,
    }

"""File-backed course review workflow."""

from __future__ import annotations

import re
import secrets
from datetime import datetime, timezone

from ..schemas.course import Course
from ..schemas.review import (
    CourseReview,
    InviteStatus,
    ReviewComment,
    ReviewInvite,
    ReviewRole,
    ReviewSectionStatus,
    ReviewStatus,
    ReviewSummary,
)
from ..utils.file_utils import read_json, write_json
from . import course_service, storage_service

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _review_path(course_id: str):
    d = storage_service.generated_dir(course_id) / "review"
    d.mkdir(parents=True, exist_ok=True)
    return d / "review.json"


def _new_id(prefix: str) -> str:
    return f"{prefix}_{secrets.token_hex(5)}"


def _new_token() -> str:
    return secrets.token_urlsafe(24)


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def _invite_covers_section(inv: ReviewInvite, section_id: str) -> bool:
    if not inv.section_ids:
        return True
    return section_id in inv.section_ids


def _section_title(course: Course | None, section_id: str) -> str:
    if not course:
        return section_id
    for section in course.sections:
        if section.id == section_id:
            return section.title
    return section_id


def _lesson_section_id(course: Course, lesson_id: str) -> str | None:
    for section in course.sections:
        if any(lesson.id == lesson_id for lesson in section.lessons):
            return section.id
    return None


def _filter_course_for_invite(course: Course, invite: ReviewInvite) -> Course:
    if not invite.section_ids:
        return course
    allowed = set(invite.section_ids)
    sections = [s for s in course.sections if s.id in allowed]
    return course.model_copy(update={"sections": sections})


def _section_statuses(review: CourseReview, course: Course | None) -> list[ReviewSectionStatus]:
    if not course:
        return []
    out: list[ReviewSectionStatus] = []
    for section in course.sections:
        approvers = [
            inv for inv in review.invites
            if inv.role == ReviewRole.approver and _invite_covers_section(inv, section.id)
        ]
        approved = any(inv.status == InviteStatus.approved for inv in approvers)
        out.append(
            ReviewSectionStatus(
                section_id=section.id,
                title=section.title,
                has_approver=bool(approvers),
                approved=approved,
            )
        )
    return out


def load_review(course_id: str) -> CourseReview | None:
    path = _review_path(course_id)
    if not path.exists():
        return None
    return CourseReview(**read_json(path))


def save_review(review: CourseReview) -> CourseReview:
    review.updated_at = _now()
    write_json(_review_path(review.course_id), review.model_dump())
    return review


def _sync_status(review: CourseReview, course: Course | None = None) -> None:
    if review.status == ReviewStatus.published:
        return
    if not review.invites:
        review.status = ReviewStatus.draft
        return

    statuses = [inv.status for inv in review.invites]
    if any(s == InviteStatus.changes_requested for s in statuses):
        review.status = ReviewStatus.changes_requested
        return

    if course and course.sections:
        sections = _section_statuses(review, course)
        if sections and all(s.approved for s in sections):
            review.status = ReviewStatus.approved
            return
        review.status = ReviewStatus.in_review
        return

    approvers = [inv for inv in review.invites if inv.role == ReviewRole.approver]
    if approvers and all(inv.status == InviteStatus.approved for inv in approvers):
        review.status = ReviewStatus.approved
        return

    review.status = ReviewStatus.in_review


def _publish_blockers(review: CourseReview, course: Course | None = None) -> list[str]:
    blockers: list[str] = []

    if course and course.sections:
        for section_status in _section_statuses(review, course):
            if not section_status.has_approver:
                blockers.append(f"No approver assigned to module: {section_status.title}")
            elif not section_status.approved:
                blockers.append(f"Module not approved: {section_status.title}")
    else:
        approvers = [inv for inv in review.invites if inv.role == ReviewRole.approver]
        if not approvers:
            blockers.append("Add at least one approver")
        for inv in approvers:
            if inv.status == InviteStatus.pending:
                blockers.append(f"{inv.email} has not opened the review yet")
            elif inv.status == InviteStatus.viewed:
                blockers.append(f"{inv.email} has not approved yet")
            elif inv.status == InviteStatus.changes_requested:
                blockers.append(f"{inv.email} requested changes")

    for inv in review.invites:
        if inv.status == InviteStatus.changes_requested:
            scope = _format_scope(inv, course)
            blockers.append(f"{inv.email} requested changes ({scope})")

    open_comments = [c for c in review.comments if not c.resolved]
    if open_comments:
        blockers.append(f"{len(open_comments)} open comment(s)")

    if review.status != ReviewStatus.approved and not blockers:
        blockers.append("Review is not fully approved yet")

    return blockers


def _format_scope(inv: ReviewInvite, course: Course | None) -> str:
    if not inv.section_ids:
        return "entire course"
    if not course:
        return ", ".join(inv.section_ids)
    titles = [_section_title(course, sid) for sid in inv.section_ids]
    return ", ".join(titles)


def build_summary(review: CourseReview, course: Course | None = None) -> ReviewSummary:
    if course is None:
        course = course_service.resolve_course(review.course_id)

    responded = sum(
        1 for inv in review.invites
        if inv.status not in (InviteStatus.pending,)
    )
    pending = sum(1 for inv in review.invites if inv.status == InviteStatus.pending)
    approvers = [inv for inv in review.invites if inv.role == ReviewRole.approver]
    approvers_approved = sum(1 for inv in approvers if inv.status == InviteStatus.approved)
    open_comments = sum(1 for c in review.comments if not c.resolved)
    blockers = _publish_blockers(review, course)
    can_publish = review.status == ReviewStatus.approved and not blockers

    return ReviewSummary(
        review_id=review.review_id,
        course_id=review.course_id,
        revision=review.revision,
        status=review.status,
        owner_email=review.owner_email,
        due_at=review.due_at,
        created_at=review.created_at,
        updated_at=review.updated_at,
        total_invites=len(review.invites),
        responded=responded,
        pending=pending,
        approvers_total=len(approvers),
        approvers_approved=approvers_approved,
        open_comments=open_comments,
        can_publish=can_publish,
        publish_blockers=blockers,
        sections=_section_statuses(review, course),
        invites=review.invites,
        comments=review.comments,
    )


def get_or_create_review(course_id: str, owner_email: str = "") -> CourseReview:
    existing = load_review(course_id)
    if existing:
        return existing

    course = course_service.resolve_course(course_id)
    revision = course.revision if course else 0
    now = _now()
    review = CourseReview(
        review_id=_new_id("revw"),
        course_id=course_id,
        revision=revision,
        status=ReviewStatus.draft,
        owner_email=owner_email.strip(),
        created_at=now,
        updated_at=now,
    )
    return save_review(review)


def start_review(course_id: str, owner_email: str = "", due_at: str | None = None) -> CourseReview:
    review = get_or_create_review(course_id, owner_email=owner_email)
    if owner_email.strip():
        review.owner_email = owner_email.strip()
    if due_at:
        review.due_at = due_at
    course = course_service.resolve_course(course_id)
    if course:
        review.revision = course.revision
    if review.invites:
        _sync_status(review, course)
    return save_review(review)


def _normalize_section_ids(course: Course | None, section_ids: list[str]) -> list[str]:
    if not section_ids or not course:
        return []
    valid = {s.id for s in course.sections}
    return [sid for sid in section_ids if sid in valid]


def add_invites(
    course_id: str,
    emails: list[str],
    role: ReviewRole = ReviewRole.reviewer,
    names: dict[str, str] | None = None,
    section_ids: list[str] | None = None,
) -> CourseReview:
    review = get_or_create_review(course_id)
    course = course_service.resolve_course(course_id)
    names = names or {}
    scoped_sections = _normalize_section_ids(course, section_ids or [])
    now = _now()
    by_email = {_normalize_email(inv.email): inv for inv in review.invites}

    for raw in emails:
        email = _normalize_email(raw)
        if not email or not _EMAIL_RE.match(email):
            continue

        if email in by_email:
            inv = by_email[email]
            for sid in scoped_sections:
                if sid not in inv.section_ids:
                    inv.section_ids.append(sid)
            continue

        review.invites.append(
            ReviewInvite(
                invite_id=_new_id("inv"),
                email=email,
                name=names.get(raw, names.get(email, "")),
                role=role,
                token=_new_token(),
                section_ids=list(scoped_sections),
                invited_at=now,
            )
        )
        by_email[email] = review.invites[-1]

    if review.invites:
        _sync_status(review, course)
    return save_review(review)


def find_invite_by_token(token: str) -> tuple[CourseReview, ReviewInvite] | None:
    from ..config import get_settings  # noqa: PLC0415

    generated = get_settings().generated_dir
    if not generated.exists():
        return None
    for path in generated.glob("*/review/review.json"):
        try:
            review = CourseReview(**read_json(path))
        except Exception:  # noqa: BLE001
            continue
        for invite in review.invites:
            if invite.token == token:
                return review, invite
    return None


def mark_opened(token: str) -> tuple[CourseReview, ReviewInvite] | None:
    found = find_invite_by_token(token)
    if not found:
        return None
    review, invite = found
    if invite.status == InviteStatus.pending:
        invite.status = InviteStatus.viewed
        invite.opened_at = _now()
        course = course_service.resolve_course(review.course_id)
        _sync_status(review, course)
        save_review(review)
    return review, invite


def add_comment(
    token: str,
    body: str,
    lesson_id: str | None = None,
) -> ReviewComment | None:
    found = find_invite_by_token(token)
    if not found:
        return None
    review, invite = found
    course = course_service.resolve_course(review.course_id)

    if lesson_id and course and invite.section_ids:
        section_id = _lesson_section_id(course, lesson_id)
        if section_id and section_id not in invite.section_ids:
            raise ValueError("This lesson is outside your assigned modules")

    if invite.status == InviteStatus.pending:
        mark_opened(token)
        found = find_invite_by_token(token)
        if not found:
            return None
        review, invite = found

    comment = ReviewComment(
        comment_id=_new_id("cmt"),
        lesson_id=lesson_id,
        author_email=invite.email,
        author_name=invite.name,
        body=body.strip(),
        created_at=_now(),
    )
    review.comments.append(comment)
    _sync_status(review, course)
    save_review(review)
    return comment


def record_decision(
    token: str,
    decision: str,
    note: str = "",
) -> tuple[CourseReview, ReviewInvite] | None:
    found = find_invite_by_token(token)
    if not found:
        return None
    review, invite = found
    course = course_service.resolve_course(review.course_id)

    if invite.role == ReviewRole.reviewer and decision.strip().lower() == "approve":
        raise ValueError("Reviewers cannot approve — only comment or request changes")

    if invite.status == InviteStatus.pending:
        mark_opened(token)
        found = find_invite_by_token(token)
        if not found:
            return None
        review, invite = found

    decision = decision.strip().lower()
    if decision not in ("approve", "request_changes"):
        raise ValueError("decision must be approve or request_changes")

    if decision == "approve":
        invite.status = InviteStatus.approved
    else:
        invite.status = InviteStatus.changes_requested

    invite.decided_at = _now()
    invite.decision_note = note.strip()
    _sync_status(review, course)
    save_review(review)
    return review, invite


def resolve_changes(course_id: str) -> CourseReview | None:
    review = load_review(course_id)
    if not review:
        return None
    course = course_service.resolve_course(course_id)
    for invite in review.invites:
        if invite.status == InviteStatus.changes_requested:
            invite.status = InviteStatus.viewed if invite.opened_at else InviteStatus.pending
            invite.decided_at = None
            invite.decision_note = ""
    _sync_status(review, course)
    return save_review(review)


def resolve_comment(course_id: str, comment_id: str) -> ReviewComment | None:
    review = load_review(course_id)
    if not review:
        return None
    for comment in review.comments:
        if comment.comment_id == comment_id:
            comment.resolved = True
            save_review(review)
            return comment
    return None


def publish_course(course_id: str) -> CourseReview:
    review = load_review(course_id)
    if not review:
        raise ValueError("No review found for this course")
    course = course_service.resolve_course(course_id)
    _sync_status(review, course)
    blockers = _publish_blockers(review, course)
    if blockers:
        raise ValueError("; ".join(blockers))
    review.status = ReviewStatus.published
    return save_review(review)


def format_invite_scope(invite: ReviewInvite, course: Course | None) -> str:
    return _format_scope(invite, course)


def review_link_path(token: str) -> str:
    return f"/review-access/{token}"


def course_for_invite(course_id: str, invite: ReviewInvite) -> Course | None:
    course = course_service.resolve_course(course_id)
    if course is None:
        return None
    return _filter_course_for_invite(course, invite)

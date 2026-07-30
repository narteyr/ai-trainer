"""Tests for the course review workflow."""

from __future__ import annotations

import pytest

from app.schemas.review import InviteStatus, ReviewRole, ReviewStatus
from app.services import course_service, review_service
from app.schemas.course import Course, CourseSection, CourseLesson


@pytest.fixture
def sample_course(tmp_path, monkeypatch):
    """Persist a minimal course in an isolated generated dir."""
    from app.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "generated_dir", tmp_path / "generated")
    settings.generated_dir.mkdir(parents=True, exist_ok=True)

    course = Course(
        course_id="job_test123",
        job_id="job_test123",
        title="Test Course",
        sections=[
            CourseSection(
                id="sec1",
                title="Module One",
                lessons=[CourseLesson(id="les1", title="Lesson 1")],
            ),
            CourseSection(
                id="sec2",
                title="Module Two",
                lessons=[CourseLesson(id="les2", title="Lesson 2")],
            ),
        ],
    )
    course_service.save_course(course, note="test")
    return course


def test_review_invite_and_approve(sample_course):
    course_id = sample_course.course_id
    review = review_service.start_review(course_id, owner_email="owner@test.com")
    assert review.status == ReviewStatus.draft

    review = review_service.add_invites(
        course_id, ["approver@test.com"], role=ReviewRole.approver, section_ids=["sec1", "sec2"]
    )
    review = review_service.add_invites(course_id, ["reviewer@test.com"], role=ReviewRole.reviewer)
    assert len(review.invites) == 2

    reviewer = next(i for i in review.invites if i.email == "reviewer@test.com")
    approver = next(i for i in review.invites if i.email == "approver@test.com")

    review_service.mark_opened(reviewer.token)
    review_service.add_comment(reviewer.token, "Looks good", lesson_id="les1")

    with pytest.raises(ValueError, match="cannot approve"):
        review_service.record_decision(reviewer.token, "approve")

    review_service.record_decision(reviewer.token, "request_changes", note="Fix intro")
    updated = review_service.load_review(course_id)
    assert updated is not None
    assert updated.status == ReviewStatus.changes_requested

    review_service.resolve_changes(course_id)
    updated = review_service.load_review(course_id)
    assert updated is not None
    assert updated.status == ReviewStatus.in_review

    review_service.record_decision(approver.token, "approve")
    updated = review_service.load_review(course_id)
    assert updated is not None
    assert updated.status == ReviewStatus.approved

    for c in updated.comments:
        review_service.resolve_comment(course_id, c.comment_id)

    updated = review_service.load_review(course_id)
    summary = review_service.build_summary(updated, sample_course)  # type: ignore[arg-type]
    assert summary.can_publish

    published = review_service.publish_course(course_id)
    assert published.status == ReviewStatus.published


def test_module_scoped_invite_filters_course(sample_course):
    course_id = sample_course.course_id
    review_service.add_invites(
        course_id, ["mod1@test.com"], role=ReviewRole.approver, section_ids=["sec1"]
    )
    review = review_service.load_review(course_id)
    assert review is not None
    invite = review.invites[0]
    assert invite.section_ids == ["sec1"]

    scoped = review_service.course_for_invite(course_id, invite)
    assert scoped is not None
    assert len(scoped.sections) == 1
    assert scoped.sections[0].id == "sec1"


def test_publish_blocked_without_approver(sample_course):
    course_id = sample_course.course_id
    review_service.add_invites(course_id, ["only@test.com"], role=ReviewRole.reviewer)
    review = review_service.load_review(course_id)
    assert review is not None
    inv = review.invites[0]
    review_service.mark_opened(inv.token)
    review_service.record_decision(inv.token, "request_changes")

    with pytest.raises(ValueError):
        review_service.publish_course(course_id)


def test_publish_blocked_when_module_missing_approver(sample_course):
    course_id = sample_course.course_id
    review_service.add_invites(
        course_id, ["mod1@test.com"], role=ReviewRole.approver, section_ids=["sec1"]
    )
    review = review_service.load_review(course_id)
    assert review is not None
    inv = review.invites[0]
    review_service.record_decision(inv.token, "approve")

    summary = review_service.build_summary(review, sample_course)
    assert not summary.can_publish
    assert any("Module Two" in b for b in summary.publish_blockers)

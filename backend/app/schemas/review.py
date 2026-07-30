"""Course review / approval workflow schemas."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class ReviewRole(str, Enum):
    reviewer = "reviewer"
    approver = "approver"


class InviteStatus(str, Enum):
    pending = "pending"
    viewed = "viewed"
    approved = "approved"
    changes_requested = "changes_requested"


class ReviewStatus(str, Enum):
    draft = "draft"
    in_review = "in_review"
    changes_requested = "changes_requested"
    approved = "approved"
    published = "published"


class ReviewInvite(BaseModel):
    invite_id: str
    email: str
    name: str = ""
    role: ReviewRole
    token: str
    # Empty = entire course; otherwise only these module/section ids.
    section_ids: list[str] = Field(default_factory=list)
    status: InviteStatus = InviteStatus.pending
    invited_at: str
    opened_at: str | None = None
    decided_at: str | None = None
    decision_note: str = ""


class ReviewComment(BaseModel):
    comment_id: str
    lesson_id: str | None = None
    author_email: str
    author_name: str = ""
    body: str
    resolved: bool = False
    created_at: str


class CourseReview(BaseModel):
    review_id: str
    course_id: str
    revision: int = 0
    status: ReviewStatus = ReviewStatus.draft
    owner_email: str = ""
    due_at: str | None = None
    invites: list[ReviewInvite] = Field(default_factory=list)
    comments: list[ReviewComment] = Field(default_factory=list)
    created_at: str = ""
    updated_at: str = ""


class ReviewSectionStatus(BaseModel):
    section_id: str
    title: str
    has_approver: bool
    approved: bool


class ReviewSummary(BaseModel):
    """Dashboard view for the course owner."""

    review_id: str
    course_id: str
    revision: int
    status: ReviewStatus
    owner_email: str
    due_at: str | None
    created_at: str
    updated_at: str
    total_invites: int
    responded: int
    pending: int
    approvers_total: int
    approvers_approved: int
    open_comments: int
    can_publish: bool
    publish_blockers: list[str]
    sections: list[ReviewSectionStatus] = Field(default_factory=list)
    invites: list[ReviewInvite]
    comments: list[ReviewComment]

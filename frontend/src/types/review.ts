export type ReviewRole = "reviewer" | "approver";

export type InviteStatus = "pending" | "viewed" | "approved" | "changes_requested";

export type ReviewStatus =
  | "draft"
  | "in_review"
  | "changes_requested"
  | "approved"
  | "published";

export interface ReviewInvite {
  invite_id: string;
  email: string;
  name: string;
  role: ReviewRole;
  token: string;
  section_ids: string[];
  status: InviteStatus;
  invited_at: string;
  opened_at: string | null;
  decided_at: string | null;
  decision_note: string;
}

export interface ReviewComment {
  comment_id: string;
  lesson_id: string | null;
  author_email: string;
  author_name: string;
  body: string;
  resolved: boolean;
  created_at: string;
}

export interface ReviewSectionStatus {
  section_id: string;
  title: string;
  has_approver: boolean;
  approved: boolean;
}

export interface ReviewSummary {
  review_id: string;
  course_id: string;
  revision: number;
  status: ReviewStatus;
  owner_email: string;
  due_at: string | null;
  created_at: string;
  updated_at: string;
  total_invites: number;
  responded: number;
  pending: number;
  approvers_total: number;
  approvers_approved: number;
  open_comments: number;
  can_publish: boolean;
  publish_blockers: string[];
  sections: ReviewSectionStatus[];
  invites: ReviewInvite[];
  comments: ReviewComment[];
}

export interface ReviewAccess {
  invite: ReviewInvite;
  review: {
    review_id: string;
    course_id: string;
    status: ReviewStatus;
    revision: number;
  };
  course: import("./course").Course;
  assigned_sections: { id: string; title: string }[];
  scope_label: string;
  comments: ReviewComment[];
  can_approve: boolean;
}

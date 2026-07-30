import type { ReviewAccess, ReviewRole, ReviewSummary } from "../types/review";

const BASE = import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, "") ?? "";

async function handle<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail ?? detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export function reviewAccessUrl(token: string): string {
  const path = `/review-access/${token}`;
  if (typeof window !== "undefined") {
    return `${window.location.origin}${path}`;
  }
  return path;
}

export async function getReviewStatus(courseId: string): Promise<ReviewSummary> {
  const res = await fetch(`${BASE}/api/courses/${courseId}/reviews`);
  return handle<ReviewSummary>(res);
}

export async function startReview(
  courseId: string,
  ownerEmail = "",
  dueAt?: string,
): Promise<ReviewSummary> {
  const res = await fetch(`${BASE}/api/courses/${courseId}/reviews`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ owner_email: ownerEmail, due_at: dueAt ?? null }),
  });
  return handle<ReviewSummary>(res);
}

export async function inviteReviewers(
  courseId: string,
  emails: string[],
  role: ReviewRole = "reviewer",
  sectionIds: string[] = [],
): Promise<ReviewSummary & { invite_links?: Record<string, string> }> {
  const res = await fetch(`${BASE}/api/courses/${courseId}/reviews/invites`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ emails, role, section_ids: sectionIds }),
  });
  return handle(res);
}

export async function resolveReviewChanges(courseId: string): Promise<ReviewSummary> {
  const res = await fetch(`${BASE}/api/courses/${courseId}/reviews/resolve`, {
    method: "POST",
  });
  return handle<ReviewSummary>(res);
}

export async function resolveReviewComment(
  courseId: string,
  commentId: string,
): Promise<ReviewSummary> {
  const res = await fetch(
    `${BASE}/api/courses/${courseId}/reviews/comments/${commentId}/resolve`,
    { method: "POST" },
  );
  return handle<ReviewSummary>(res);
}

export async function publishCourse(courseId: string): Promise<ReviewSummary> {
  const res = await fetch(`${BASE}/api/courses/${courseId}/reviews/publish`, {
    method: "POST",
  });
  return handle<ReviewSummary>(res);
}

export async function getReviewAccess(token: string): Promise<ReviewAccess> {
  const res = await fetch(`${BASE}/api/review-access/${token}`);
  return handle<ReviewAccess>(res);
}

export async function markReviewOpened(token: string): Promise<void> {
  await fetch(`${BASE}/api/review-access/${token}/open`, { method: "POST" });
}

export async function addReviewComment(
  token: string,
  body: string,
  lessonId?: string | null,
): Promise<void> {
  const res = await fetch(`${BASE}/api/review-access/${token}/comments`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ body, lesson_id: lessonId ?? null }),
  });
  await handle(res);
}

export async function submitReviewDecision(
  token: string,
  decision: "approve" | "request_changes",
  note = "",
): Promise<void> {
  const res = await fetch(`${BASE}/api/review-access/${token}/decision`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ decision, note }),
  });
  await handle(res);
}

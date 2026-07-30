import type { Course, CourseRevision } from "../types/course";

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

export interface CourseSummary {
  course_id: string;
  title: string;
  subtitle: string;
  version: string;
  updated_at: string;
  revision: number;
  sections: number;
  lessons: number;
}

export async function listCourses(): Promise<CourseSummary[]> {
  const res = await fetch(`${BASE}/api/courses`);
  return handle<CourseSummary[]>(res);
}

export async function getCourse(courseId: string): Promise<Course> {
  const res = await fetch(`${BASE}/api/courses/${courseId}`);
  return handle<Course>(res);
}

export async function getRevisions(courseId: string): Promise<CourseRevision[]> {
  const res = await fetch(`${BASE}/api/courses/${courseId}/revisions`);
  return handle<CourseRevision[]>(res);
}

export async function revertRevision(courseId: string, revision: number): Promise<Course> {
  const res = await fetch(`${BASE}/api/courses/${courseId}/revisions/${revision}/revert`, {
    method: "POST",
  });
  return handle<Course>(res);
}

export function assetUrl(path: string): string {
  return path.startsWith("http") ? path : `${BASE}${path}`;
}

export interface ChatChange {
  label: string;
  lesson_id?: string;
  section_id?: string;
}

export interface ChatTurnResponse {
  reply: string;
  changes: ChatChange[];
  revision: number;
  prev_revision: number;
  course: Course;
}

export async function sendChat(
  courseId: string,
  message: string,
  history: { role: string; content: string }[],
): Promise<ChatTurnResponse> {
  const res = await fetch(`${BASE}/api/courses/${courseId}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, history }),
  });
  return handle<ChatTurnResponse>(res);
}

export async function exportCoursePptx(courseId: string): Promise<Blob> {
  const res = await fetch(`${BASE}/api/courses/${courseId}/export`, { method: "POST" });
  if (!res.ok) throw new Error("Export failed");
  return res.blob();
}

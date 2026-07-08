import type { QuizQuestion } from "./training";

export interface CourseResource {
  label: string;
  detail: string;
  href: string;
}

export interface Checkpoint {
  prompt: string;
  kind: "knowledge" | "system" | "role";
}

export interface CourseLesson {
  id: string;
  eyebrow: string;
  title: string;
  summary: string;
  points: string[];
  callout: string;
  checkpoint?: Checkpoint | null;
  quiz?: QuizQuestion | null;
  speaker_notes: string;
  layout: string;
  slide_image_id?: string | null;
  slide_image_url: string;
  source_page?: number | null;
  source_file: string;
}

export interface CourseSection {
  id: string;
  title: string;
  summary: string;
  lessons: CourseLesson[];
}

export interface RoleLessonRef {
  ref: string;
  role_note: string;
}

export interface RoleSection {
  id: string;
  title: string;
  audience_type: "role" | "system" | "source";
  summary: string;
  lessons: RoleLessonRef[];
}

export interface Course {
  course_id: string;
  job_id: string;
  document_id: string;
  title: string;
  subtitle: string;
  version: string;
  audience: string;
  training_goal: string;
  resources: CourseResource[];
  sections: CourseSection[];
  role_sections: RoleSection[];
  revision: number;
  created_at: string;
  updated_at: string;
}

export interface CourseRevision {
  revision: number;
  saved_at: string;
  note: string;
}

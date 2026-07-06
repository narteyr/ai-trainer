export interface UploadResponse {
  document_id: string;
  filename: string;
  doc_type: string;
  status: string;
}

export interface PageRange {
  start: number;
  end: number;
}

export interface JobRequest {
  document_id: string;
  audience: string;
  training_goal: string;
  outputs: string[];
  page_range?: PageRange | null;
}

export interface JobCreatedResponse {
  job_id: string;
  status: string;
}

export type JobStatus =
  | "queued"
  | "ingesting"
  | "analyzing_sources"
  | "planning_training"
  | "generating_content"
  | "generating_annotations"
  | "validating"
  | "repairing"
  | "rendering"
  | "completed"
  | "failed";

export interface JobStatusResponse {
  job_id: string;
  document_id: string;
  status: JobStatus;
  progress: number;
  current_step: string;
  error?: string | null;
  has_output: boolean;
  output_filename?: string | null;
}

export interface QuizQuestion {
  question: string;
  options: string[];
  correct_index: number;
  source_pages: number[];
}

export interface Annotation {
  type: string;
  label: string;
  text: string;
  target_region: number[];
}

export interface SlideSpec {
  slide_id: string;
  layout: string;
  title: string;
  bullets: string[];
  speaker_notes: string;
  image_id?: string | null;
  annotations: Annotation[];
  quiz?: QuizQuestion | null;
  source_pages: number[];
}

export interface Module {
  module_id: string;
  title: string;
  learning_objectives: string[];
  topics: string[];
  estimated_minutes: number;
  source_pages: number[];
}

export interface CoursePlan {
  title: string;
  audience: string;
  training_goal: string;
  modules: Module[];
}

export interface ValidationIssue {
  severity: string;
  slide_id: string;
  message: string;
  suggestion: string;
}

export interface ValidationResult {
  valid: boolean;
  issues: ValidationIssue[];
}

export interface JobPreview {
  course_plan: CoursePlan | null;
  analysis_summary: string;
  deck: { title: string; audience: string; slides: SlideSpec[] } | null;
  validation: ValidationResult | null;
}

export interface GenerationConfig {
  mock_mode: boolean;
  provider: string;
  model_name: string | null;
  supported_outputs: string[];
}

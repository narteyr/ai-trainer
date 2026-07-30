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
  instructions?: string;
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
  | "retrieving_context"
  | "generating_content"
  | "generating_annotations"
  | "validating"
  | "repairing"
  | "rendering"
  | "completed"
  | "failed";

export interface TokenUsage {
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  api_calls: number;
  estimated_cost_usd?: number | null;
  total_cost_usd?: number | null;
  ocr_pages?: number | null;
  by_model?: Record<
    string,
    { prompt_tokens: number; completion_tokens: number; api_calls: number }
  >;
  by_stage?: Record<
    string,
    { prompt_tokens?: number; completion_tokens?: number; api_calls?: number; cost_usd?: number }
  >;
}

export interface JobStatusResponse {
  job_id: string;
  document_id: string;
  status: JobStatus;
  progress: number;
  current_step: string;
  error?: string | null;
  has_output: boolean;
  output_filename?: string | null;
  course_id?: string | null;
  token_usage?: TokenUsage | null;
  total_cost_usd?: number | null;
  ocr_pages?: number | null;
  page_events?: PageEvent[];
}

export interface PageEvent {
  stage: "ingest" | "analyze";
  page: number;
  total: number;
  title: string;
  ts: string;
  // ingest-specific
  words?: number;
  images?: number;
  image_id?: string;
  image_kind?: "embedded" | "page_render";
  // analyze-specific
  facts?: number;
  kinds?: string[];
  total_so_far?: number;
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
  api_style: string;
  model_name: string | null;
  vision_enabled: boolean;
  supported_outputs: string[];
}

import type {
  GenerationConfig,
  JobCreatedResponse,
  JobPreview,
  JobRequest,
  JobStatusResponse,
  UploadResponse,
} from "../types/training";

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

export async function uploadDocument(file: File): Promise<UploadResponse> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${BASE}/api/documents/upload`, {
    method: "POST",
    body: form,
  });
  return handle<UploadResponse>(res);
}

export async function createJob(request: JobRequest): Promise<JobCreatedResponse> {
  const res = await fetch(`${BASE}/api/jobs`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
  });
  return handle<JobCreatedResponse>(res);
}

export async function getJob(jobId: string): Promise<JobStatusResponse> {
  const res = await fetch(`${BASE}/api/jobs/${jobId}`);
  return handle<JobStatusResponse>(res);
}

export async function getPreview(jobId: string): Promise<JobPreview> {
  const res = await fetch(`${BASE}/api/jobs/${jobId}/preview`);
  return handle<JobPreview>(res);
}

export function outputUrl(jobId: string): string {
  return `${BASE}/api/jobs/${jobId}/output`;
}

export function imageUrl(documentId: string, imageId: string): string {
  return `${BASE}/api/assets/${documentId}/images/${imageId}`;
}

export async function getConfig(): Promise<GenerationConfig> {
  const res = await fetch(`${BASE}/api/generation/config`);
  return handle<GenerationConfig>(res);
}

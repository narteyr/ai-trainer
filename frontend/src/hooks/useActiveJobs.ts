import { getJob } from "../api/trainingApi";
import type { JobStatus } from "../types/training";

const STORAGE_KEY = "ai-trainer-active-jobs";

export interface ActiveJob {
  jobId: string;
  title: string;
  status: JobStatus | string;
  progress: number;
  startedAt: string;
  courseId?: string | null;
  error?: string | null;
}

function load(): ActiveJob[] {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "[]") as ActiveJob[];
  } catch {
    return [];
  }
}

function save(jobs: ActiveJob[]): void {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(jobs));
}

export function getActiveJobs(): ActiveJob[] {
  return load();
}

export function trackActiveJob(job: Omit<ActiveJob, "progress" | "startedAt"> & { progress?: number }): void {
  const existing = load().filter((j) => j.jobId !== job.jobId);
  save([
    {
      progress: job.progress ?? 0,
      startedAt: new Date().toISOString(),
      ...job,
    },
    ...existing,
  ].slice(0, 30));
  window.dispatchEvent(new Event("ai-trainer-active-jobs"));
}

export function updateActiveJob(jobId: string, patch: Partial<ActiveJob>): void {
  const next = load().map((j) => (j.jobId === jobId ? { ...j, ...patch } : j));
  save(next);
  window.dispatchEvent(new Event("ai-trainer-active-jobs"));
}

export function removeActiveJob(jobId: string): void {
  save(load().filter((j) => j.jobId !== jobId));
  window.dispatchEvent(new Event("ai-trainer-active-jobs"));
}

const TERMINAL = new Set(["completed", "failed"]);

/** Refresh statuses for non-terminal jobs. Removes completed ones (course will show in library). */
export async function refreshActiveJobs(): Promise<ActiveJob[]> {
  const jobs = load();
  const next: ActiveJob[] = [];

  await Promise.all(
    jobs.map(async (job) => {
      if (TERMINAL.has(String(job.status))) {
        if (job.status === "failed") next.push(job);
        return;
      }
      try {
        const data = await getJob(job.jobId);
        if (data.status === "completed") {
          // Drop from in-progress; course list will pick it up
          return;
        }
        next.push({
          ...job,
          status: data.status,
          progress: data.progress,
          courseId: data.course_id,
          error: data.error,
        });
      } catch {
        next.push(job);
      }
    }),
  );

  save(next);
  window.dispatchEvent(new Event("ai-trainer-active-jobs"));
  return next;
}

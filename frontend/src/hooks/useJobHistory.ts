const STORAGE_KEY = "ai-trainer-history";
const MAX_ENTRIES = 20;

export interface HistoryEntry {
  jobId: string;
  title: string;
  savedAt: string;        // ISO timestamp
  cost: number | null;
  pages: number | null;
  slides: number | null;
}

function load(): HistoryEntry[] {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "[]");
  } catch {
    return [];
  }
}

function save(entries: HistoryEntry[]): void {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(entries));
}

export function getHistory(): HistoryEntry[] {
  return load();
}

export function upsertHistory(entry: HistoryEntry): void {
  const existing = load().filter((e) => e.jobId !== entry.jobId);
  save([entry, ...existing].slice(0, MAX_ENTRIES));
}

export function removeHistory(jobId: string): void {
  save(load().filter((e) => e.jobId !== jobId));
}

export function clearHistory(): void {
  localStorage.removeItem(STORAGE_KEY);
}

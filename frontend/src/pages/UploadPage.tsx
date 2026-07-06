import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { FileUploader } from "../components/FileUploader";
import { GenerationForm, type GenerationFormValue } from "../components/GenerationForm";
import { createJob, getConfig, outputUrl, uploadDocument } from "../api/trainingApi";
import { clearHistory, getHistory, removeHistory } from "../hooks/useJobHistory";
import type { GenerationConfig } from "../types/training";
import type { HistoryEntry } from "../hooks/useJobHistory";

const DEFAULT_FORM: GenerationFormValue = {
  audience: "Contract Center key users",
  trainingGoal: "Teach users how to configure GTP contracts",
  outputs: ["pptx", "speaker_notes", "quiz"],
  usePageRange: false,
  pageRange: { start: 1, end: 10 },
};

function formatDate(iso: string) {
  const d = new Date(iso);
  return d.toLocaleDateString(undefined, { month: "short", day: "numeric" })
    + " " + d.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
}

function RecentJobs() {
  const navigate = useNavigate();
  const [history, setHistory] = useState<HistoryEntry[]>(() => getHistory());

  function remove(jobId: string) {
    removeHistory(jobId);
    setHistory(getHistory());
  }

  function clear() {
    clearHistory();
    setHistory([]);
  }

  if (history.length === 0) return null;

  return (
    <section className="recent-jobs">
      <div className="recent-jobs__header">
        <h3 className="recent-jobs__title">Recent generations</h3>
        <button className="recent-jobs__clear" onClick={clear}>Clear all</button>
      </div>
      <ul className="recent-jobs__list">
        {history.map((entry) => (
          <li key={entry.jobId} className="recent-job">
            <div className="recent-job__info">
              <span className="recent-job__title">{entry.title}</span>
              <span className="recent-job__meta">
                {formatDate(entry.savedAt)}
                {entry.pages != null && ` · ${entry.pages} pages`}
                {entry.slides != null && ` · ${entry.slides} slides`}
                {entry.cost != null && ` · $${entry.cost.toFixed(4)}`}
              </span>
            </div>
            <div className="recent-job__actions">
              <button className="btn" onClick={() => navigate(`/review/${entry.jobId}`)}>
                Open
              </button>
              <a className="btn" href={outputUrl(entry.jobId)} download>
                ↓ PPTX
              </a>
              <button className="recent-job__remove" onClick={() => remove(entry.jobId)} title="Remove">✕</button>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}

export function UploadPage() {
  const navigate = useNavigate();
  const [file, setFile] = useState<File | null>(null);
  const [form, setForm] = useState<GenerationFormValue>(DEFAULT_FORM);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [config, setConfig] = useState<GenerationConfig | null>(null);

  useEffect(() => {
    getConfig().then(setConfig).catch(() => setConfig(null));
  }, []);

  async function handleGenerate() {
    if (!file) {
      setError("Please choose a document first.");
      return;
    }
    if (form.outputs.length === 0) {
      setError("Select at least one output.");
      return;
    }
    setError(null);
    setBusy(true);
    try {
      const uploaded = await uploadDocument(file);
      const job = await createJob({
        document_id: uploaded.document_id,
        audience: form.audience,
        training_goal: form.trainingGoal,
        outputs: form.outputs,
        page_range: form.usePageRange ? form.pageRange : null,
      });
      navigate(`/job/${job.job_id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong.");
      setBusy(false);
    }
  }

  return (
    <div className="page">
      <header className="hero">
        <h1>Turn documents into training materials</h1>
        <p className="muted">
          Upload a KUT deck, solution doc or PDF. The backend parses it, runs a LangGraph
          workflow, and generates an editable PowerPoint training deck.
        </p>
        {config && (
          <span className={`badge ${config.mock_mode ? "badge--warn" : "badge--ok"}`}>
            {config.mock_mode
              ? "Model: MOCK mode (no API key set)"
              : `Model: ${config.api_style} · ${config.model_name}${
                  config.vision_enabled ? " · vision" : ""
                }`}
          </span>
        )}
      </header>

      <div className="grid-2">
        <section className="card">
          <h3>1 · Upload source</h3>
          <FileUploader onFileSelected={setFile} selectedFile={file} disabled={busy} />
        </section>

        <section className="card">
          <h3>2 · Configure</h3>
          <GenerationForm value={form} onChange={setForm} disabled={busy} />
        </section>
      </div>

      {error && <div className="alert alert--error">{error}</div>}

      <div className="actions">
        <button className="btn btn--primary" onClick={handleGenerate} disabled={busy}>
          {busy ? "Starting…" : "Generate training →"}
        </button>
      </div>

      <RecentJobs />
    </div>
  );
}

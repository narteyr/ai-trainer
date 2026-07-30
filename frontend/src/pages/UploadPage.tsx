import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { FileUploader } from "../components/FileUploader";
import { GenerationForm, type GenerationFormValue } from "../components/GenerationForm";
import { createJob, getConfig, uploadDocument } from "../api/trainingApi";
import { listCourses, type CourseSummary } from "../api/courseApi";
import type { GenerationConfig } from "../types/training";
import "../course.css";

const DEFAULT_FORM: GenerationFormValue = {
  audience: "Contract Center key users",
  trainingGoal: "Teach users how to configure GTP contracts",
  outputs: ["pptx", "speaker_notes", "quiz"],
  usePageRange: false,
  pageRange: { start: 1, end: 10 },
  instructions: "",
};

function formatDate(iso: string) {
  if (!iso) return "";
  const d = new Date(iso);
  return d.toLocaleDateString(undefined, { month: "short", day: "numeric" })
    + ", " + d.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
}

export function UploadPage() {
  const navigate = useNavigate();
  const [file, setFile] = useState<File | null>(null);
  const [form, setForm] = useState<GenerationFormValue>(DEFAULT_FORM);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [config, setConfig] = useState<GenerationConfig | null>(null);
  const [courses, setCourses] = useState<CourseSummary[]>([]);
  const [theme, setTheme] = useState<"light" | "dark">(() => {
    const saved = localStorage.getItem("co-theme");
    if (saved === "light" || saved === "dark") return saved;
    return window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  });

  useEffect(() => {
    localStorage.setItem("co-theme", theme);
  }, [theme]);

  useEffect(() => {
    getConfig().then(setConfig).catch(() => setConfig(null));
    listCourses().then(setCourses).catch(() => setCourses([]));
  }, []);

  async function handleGenerate() {
    if (!file) {
      setError("Choose a document first.");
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
        instructions: form.instructions.trim() || undefined,
      });
      navigate(`/job/${job.job_id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong.");
      setBusy(false);
    }
  }

  return (
    <div className="co-shell co-home" data-theme={theme}>
      <div className="co-home__wrap">
        <header className="co-home__topbar">
          <span className="co-home__brand">
            <span className="co-home__brand-dot" aria-hidden />
            AI Trainer
          </span>
          <div className="co-home__topbar-right">
            {config && (
              <span className="co-home__model co-dim">
                {config.mock_mode ? "mock mode" : config.model_name}
              </span>
            )}
            <button
              type="button"
              className="co-float"
              onClick={() => setTheme((t) => (t === "dark" ? "light" : "dark"))}
              aria-label="Toggle theme"
              title={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
            >
              {theme === "dark" ? "☀" : "☾"}
            </button>
          </div>
        </header>

        <section className="co-home__hero">
          <h1>Turn documents into training courses.</h1>
          <p>
            Upload a deck or PDF. The AI builds a navigable course from it — original
            slides preserved as evidence — and you refine it by chatting.
          </p>
        </section>

        <section className="co-home__card">
          <div className="co-home__source">
            <div className="co-home__label">Source</div>
            <FileUploader onFileSelected={setFile} selectedFile={file} disabled={busy} />
          </div>
          <div className="co-home__config">
            <div className="co-home__label">Configure</div>
            <GenerationForm value={form} onChange={setForm} disabled={busy} />
          </div>
        </section>

        {error && <div className="co-home__error">{error}</div>}

        <div className="co-home__cta">
          <button className="co-btn co-btn--lg" onClick={handleGenerate} disabled={busy}>
            {busy ? "Starting…" : "Generate course →"}
          </button>
        </div>

        {courses.length > 0 && (
          <section className="co-home__library">
            <div className="co-home__label">
              Library <span className="co-dim">· {courses.length}</span>
            </div>
            <div className="co-home__courses">
              {courses.map((c) => (
                <button
                  key={c.course_id}
                  type="button"
                  className="co-home__course"
                  onClick={() => navigate(`/course/${c.course_id}`)}
                >
                  <span className="co-home__course-main">
                    <span className="co-home__course-title">{c.title}</span>
                    <span className="co-home__course-meta co-dim">
                      {c.lessons} lessons · {formatDate(c.updated_at)}
                      {c.revision > 0 && ` · rev ${c.revision}`}
                    </span>
                  </span>
                  <span className="co-home__course-open" aria-hidden>→</span>
                </button>
              ))}
            </div>
          </section>
        )}
      </div>
    </div>
  );
}

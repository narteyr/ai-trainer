import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { DownloadButton } from "../components/DownloadButton";
import { GenerationReport } from "../components/GenerationReport";
import { SourcePreview } from "../components/SourcePreview";
import { TrainingPreview } from "../components/TrainingPreview";
import { getJob, getPreview } from "../api/trainingApi";
import { upsertHistory } from "../hooks/useJobHistory";
import type { JobPreview, JobStatusResponse } from "../types/training";

export function ReviewPage() {
  const { jobId = "" } = useParams();
  const navigate = useNavigate();
  const [preview, setPreview] = useState<JobPreview | null>(null);
  const [job, setJob] = useState<JobStatusResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([getJob(jobId), getPreview(jobId)])
      .then(([j, p]) => {
        setJob(j);
        setPreview(p);
        upsertHistory({
          jobId,
          title: p.deck?.title ?? "Training deck",
          savedAt: new Date().toISOString(),
          cost: j.total_cost_usd ?? null,
          pages: j.ocr_pages ?? null,
          slides: p.deck?.slides.length ?? null,
        });
      })
      .catch((e) => setError(e instanceof Error ? e.message : "Failed to load preview."));
  }, [jobId]);

  // Only surface actual errors (not warnings) to the user
  const errors = (preview?.validation?.issues ?? []).filter((i) => i.severity === "error");

  return (
    <div className="page">
      <header className="hero hero--row">
        <div>
          <h1>{preview?.deck?.title ?? "Your training deck"}</h1>
          <p className="muted">Review the generated content, then download the editable deck.</p>
        </div>
        <div className="hero__actions">
          <button className="btn" onClick={() => navigate("/")}>← New</button>
          <DownloadButton jobId={jobId} disabled={!job?.has_output} />
        </div>
      </header>

      {error && <div className="alert alert--error">{error}</div>}

      {preview && (
        <>
          <SourcePreview summary={preview.analysis_summary} plan={preview.course_plan} />

          {preview.deck && job && (
            <TrainingPreview documentId={job.document_id} slides={preview.deck.slides} />
          )}

          {/* Quality notes — collapsed by default, only errors shown */}
          {errors.length > 0 && (
            <details className="quality-notes">
              <summary className="quality-notes__summary">
                {errors.length} quality note{errors.length > 1 ? "s" : ""}
              </summary>
              <ul className="quality-notes__list">
                {errors.map((issue, i) => (
                  <li key={i}>{issue.suggestion || issue.message}</li>
                ))}
              </ul>
            </details>
          )}

          {/* Generation report — pipeline summary + image gallery */}
          {job && <GenerationReport job={job} />}
        </>
      )}

      {!preview && !error && <p className="muted">Loading preview…</p>}
    </div>
  );
}

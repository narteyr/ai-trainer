import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { DownloadButton } from "../components/DownloadButton";
import { SourcePreview } from "../components/SourcePreview";
import { TrainingPreview } from "../components/TrainingPreview";
import { getJob, getPreview } from "../api/trainingApi";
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
      })
      .catch((e) => setError(e instanceof Error ? e.message : "Failed to load preview."));
  }, [jobId]);

  const issues = preview?.validation?.issues ?? [];

  return (
    <div className="page">
      <header className="hero hero--row">
        <div>
          <h1>{preview?.deck?.title ?? "Training preview"}</h1>
          <p className="muted">Review the generated content, then download the editable deck.</p>
        </div>
        <div className="hero__actions">
          <button className="btn" onClick={() => navigate("/")}>
            ← New
          </button>
          <DownloadButton jobId={jobId} disabled={!job?.has_output} />
        </div>
      </header>

      {error && <div className="alert alert--error">{error}</div>}

      {issues.length > 0 && (
        <div className="alert alert--warn">
          <strong>{issues.length} validation note(s):</strong>
          <ul>
            {issues.map((i, idx) => (
              <li key={idx}>
                [{i.severity}] {i.message}
                {i.suggestion ? ` — ${i.suggestion}` : ""}
              </li>
            ))}
          </ul>
        </div>
      )}

      {preview && (
        <>
          <SourcePreview summary={preview.analysis_summary} plan={preview.course_plan} />
          {preview.deck && job && (
            <TrainingPreview documentId={job.document_id} slides={preview.deck.slides} />
          )}
        </>
      )}

      {!preview && !error && <p className="muted">Loading preview…</p>}
    </div>
  );
}

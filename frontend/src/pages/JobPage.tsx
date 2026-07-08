import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { ProcessingStatus } from "../components/ProcessingStatus";
import { getJob } from "../api/trainingApi";
import type { JobStatusResponse } from "../types/training";

export function JobPage() {
  const { jobId = "" } = useParams();
  const navigate = useNavigate();
  const [job, setJob] = useState<JobStatusResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    let timer: number;

    async function poll() {
      try {
        const data = await getJob(jobId);
        if (!active) return;
        setJob(data);
        if (data.status === "completed") {
          const dest = data.course_id ? `/course/${data.course_id}` : `/review/${jobId}`;
          setTimeout(() => navigate(dest), 1200);
          return;
        }
        if (data.status === "failed") return;
        timer = window.setTimeout(poll, 1200);
      } catch (e) {
        if (active) setError(e instanceof Error ? e.message : "Failed to connect to pipeline.");
      }
    }
    poll();
    return () => { active = false; window.clearTimeout(timer); };
  }, [jobId, navigate]);

  return (
    <div className="job-page">
      <div className="job-page__header">
        <div>
          <h1 className="job-page__title">Building your training course</h1>
          <p className="muted">Sit back — the AI is reading, analyzing and authoring your content.</p>
        </div>
        <button className="btn" onClick={() => navigate("/")}>✕ Cancel</button>
      </div>

      {error ? (
        <div className="alert alert--error" style={{ maxWidth: 720, margin: "32px auto" }}>
          Could not reach the backend: {error}
        </div>
      ) : (
        <ProcessingStatus job={job} />
      )}
    </div>
  );
}

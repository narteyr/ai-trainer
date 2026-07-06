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
          setTimeout(() => navigate(`/review/${jobId}`), 600);
          return;
        }
        if (data.status === "failed") return;
        timer = window.setTimeout(poll, 1200);
      } catch (e) {
        if (active) setError(e instanceof Error ? e.message : "Failed to load job.");
      }
    }
    poll();
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [jobId, navigate]);

  return (
    <div className="page page--narrow">
      <header className="hero">
        <h1>Generating training…</h1>
        <p className="muted">Job {jobId}</p>
      </header>
      <section className="card">
        {error ? (
          <div className="alert alert--error">{error}</div>
        ) : (
          <ProcessingStatus job={job} />
        )}
      </section>
      <div className="actions">
        <button className="btn" onClick={() => navigate("/")}>
          ← Start over
        </button>
      </div>
    </div>
  );
}

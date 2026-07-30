import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { ProcessingStatus } from "../components/ProcessingStatus";
import { getJob } from "../api/trainingApi";
import { removeActiveJob, updateActiveJob } from "../hooks/useActiveJobs";
import type { JobStatusResponse } from "../types/training";
import "../course.css";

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
        updateActiveJob(jobId, {
          status: data.status,
          progress: data.progress,
          courseId: data.course_id,
          error: data.error,
        });
        if (data.status === "completed") {
          removeActiveJob(jobId);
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
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [jobId, navigate]);

  return (
    <div className="co-studio__page">
      <header className="co-studio__page-head co-studio__page-head--row">
        <div>
          <h1>Building your course</h1>
          <p>Sit back — the AI is reading, analyzing, and authoring your content.</p>
        </div>
        <button type="button" className="co-float" onClick={() => navigate("/")}>
          ✕
        </button>
      </header>

      {error ? (
        <div className="co-home__error">Could not reach the backend: {error}</div>
      ) : (
        <div className="co-studio__job">
          <ProcessingStatus job={job} />
        </div>
      )}
    </div>
  );
}

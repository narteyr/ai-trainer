import type { JobStatus, JobStatusResponse } from "../types/training";

interface Props {
  job: JobStatusResponse | null;
}

const STEPS: { key: JobStatus; label: string }[] = [
  { key: "ingesting", label: "Parsing document" },
  { key: "analyzing_sources", label: "Analyzing sources" },
  { key: "planning_training", label: "Planning training" },
  { key: "generating_content", label: "Generating slides" },
  { key: "generating_annotations", label: "Annotating screenshots" },
  { key: "validating", label: "Validating content" },
  { key: "rendering", label: "Rendering PPTX" },
  { key: "completed", label: "Completed" },
];

function stepState(stepKey: JobStatus, job: JobStatusResponse): "done" | "active" | "todo" {
  const order = STEPS.map((s) => s.key);
  const current = job.status;
  if (current === "completed") return "done";
  if (current === "repairing" && stepKey === "validating") return "active";
  const ci = order.indexOf(current);
  const si = order.indexOf(stepKey);
  if (ci < 0) return "todo";
  if (si < ci) return "done";
  if (si === ci) return "active";
  return "todo";
}

export function ProcessingStatus({ job }: Props) {
  if (!job) return <p className="muted">Loading…</p>;

  return (
    <div>
      <div className="progress">
        <div className="progress__bar" style={{ width: `${job.progress}%` }} />
      </div>
      <p className="status-line">
        <span className="status-pct">{job.progress}%</span>
        {job.current_step}
      </p>

      {job.status === "failed" && (
        <div className="alert alert--error">Generation failed: {job.error}</div>
      )}

      <ul className="steps">
        {STEPS.map((step) => {
          const state = stepState(step.key, job);
          return (
            <li key={step.key} className={`step step--${state}`}>
              <span className="step__dot">
                {state === "done" ? "✓" : state === "active" ? "●" : ""}
              </span>
              {step.label}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

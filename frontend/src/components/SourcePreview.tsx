import type { CoursePlan } from "../types/training";

interface Props {
  summary: string;
  plan: CoursePlan | null;
}

export function SourcePreview({ summary, plan }: Props) {
  return (
    <div className="card">
      <h3>Source analysis</h3>
      <p className="muted">{summary || "No summary available."}</p>

      {plan && (
        <>
          <h4>Training plan: {plan.title}</h4>
          <ol className="module-list">
            {plan.modules.map((m) => (
              <li key={m.module_id}>
                <strong>{m.title}</strong>{" "}
                <span className="muted">({m.estimated_minutes} min)</span>
                <ul>
                  {m.learning_objectives.map((o, i) => (
                    <li key={i}>{o}</li>
                  ))}
                </ul>
                {m.source_pages.length > 0 && (
                  <span className="tag">pages {m.source_pages.join(", ")}</span>
                )}
              </li>
            ))}
          </ol>
        </>
      )}
    </div>
  );
}

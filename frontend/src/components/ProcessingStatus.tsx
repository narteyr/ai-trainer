import { useEffect, useRef, useState } from "react";
import { imageUrl } from "../api/trainingApi";
import { Lightbox } from "./Lightbox";
import type { JobStatus, JobStatusResponse, PageEvent } from "../types/training";

interface Props {
  job: JobStatusResponse | null;
}

// ── Stage config ───────────────────────────────────────────────────────────────

interface Stage {
  key: JobStatus;
  label: string;
  description: string;
  icon: string;
}

const STAGES: Stage[] = [
  { key: "ingesting",          label: "Reading",    icon: "📄", description: "OCR scanning every page — extracting text, tables and images…" },
  { key: "analyzing_sources",  label: "Analyzing",  icon: "🔍", description: "Understanding each page — pulling out facts, rules and concepts…" },
  { key: "planning_training",  label: "Planning",   icon: "🗂️",  description: "Designing the curriculum — modules, objectives, learning sequence…" },
  { key: "retrieving_context", label: "Connecting", icon: "🔗", description: "Matching content to each module — building focused context…" },
  { key: "generating_content", label: "Authoring",  icon: "✍️",  description: "Writing slides — titles, explanations, knowledge checks…" },
  { key: "validating",         label: "Reviewing",  icon: "✅", description: "Checking quality — verifying accuracy and completeness…" },
  { key: "rendering",          label: "Building",   icon: "📊", description: "Rendering the PowerPoint file with images and layout…" },
];

const STATUS_ORDER: JobStatus[] = [
  "queued", "ingesting", "analyzing_sources", "planning_training",
  "retrieving_context", "generating_content", "generating_annotations",
  "validating", "repairing", "rendering", "completed",
];

function stageState(key: JobStatus, current: JobStatus): "done" | "active" | "todo" {
  if (current === "completed") return "done";
  if (current === "repairing" && key === "validating") return "active";
  const ci = STATUS_ORDER.indexOf(current);
  const si = STATUS_ORDER.indexOf(key);
  if (ci < 0 || si < 0) return "todo";
  if (si < ci) return "done";
  if (si === ci) return "active";
  return "todo";
}

function stageCost(key: string, byStage?: Record<string, { cost_usd?: number }>): string | null {
  const map: Record<string, string> = {
    ingesting: "ingest", analyzing_sources: "analyze_sources",
    planning_training: "plan_training", retrieving_context: "retrieve_context",
    generating_content: "generate_content", validating: "validate",
  };
  const s = byStage?.[map[key] ?? key];
  return s?.cost_usd ? `$${s.cost_usd.toFixed(4)}` : null;
}

// ── Page event rows ────────────────────────────────────────────────────────────

const KIND_ICONS: Record<string, string> = {
  concept: "💡", business_rule: "📋", process_step: "→",
  role: "👤", system_change: "⚡", procedure: "📝",
};

function IngestRow({ ev, docId, isNew, onImageClick }: {
  ev: PageEvent; docId: string; isNew: boolean; onImageClick: (id: string) => void;
}) {
  const pct = Math.round((ev.page / (ev.total || 1)) * 100);
  const hasImage = Boolean(ev.image_id);
  return (
    <div className={`pev pev--ingest ${isNew ? "pev--new" : ""}`}>
      <span className="pev__badge pev__badge--ingest">pg {ev.page}</span>
      <div className="pev__body">
        <span className="pev__title">{ev.title}</span>
        <span className="pev__meta">
          {ev.words != null && <>{ev.words} lines</>}
          {ev.images != null && ev.images > 1 && <> · {ev.images - 1} embedded</>}
          <span className="pev__bar"><span style={{ width: `${pct}%` }} /></span>
        </span>
      </div>
      {hasImage && (
        <button
          className={`pev__thumb-btn ${ev.image_kind === "embedded" ? "pev__thumb-btn--embedded" : ""}`}
          onClick={() => onImageClick(ev.image_id!)}
          title={`Page ${ev.page} — click to zoom`}
        >
          <img
            src={imageUrl(docId, ev.image_id!)}
            alt={`Page ${ev.page}`}
            loading="lazy"
            className="pev__thumb"
          />
        </button>
      )}
      <span className="pev__time">{ev.ts}</span>
    </div>
  );
}

function AnalyzeRow({ ev, isNew }: { ev: PageEvent; isNew: boolean }) {
  return (
    <div className={`pev pev--analyze ${isNew ? "pev--new" : ""}`}>
      <span className="pev__badge pev__badge--analyze">pg {ev.page}</span>
      <div className="pev__body">
        <span className="pev__title">{ev.title}</span>
        <span className="pev__meta">
          {ev.facts != null && (
            <strong className="pev__facts">{ev.facts} fact{ev.facts !== 1 ? "s" : ""}</strong>
          )}
          {ev.kinds?.map((k) => (
            <span key={k} className="pev__kind">{KIND_ICONS[k] ?? "·"} {k.replace("_", " ")}</span>
          ))}
          {ev.total_so_far != null && (
            <span className="pev__running">{ev.total_so_far} total</span>
          )}
        </span>
      </div>
      <span className="pev__time">{ev.ts}</span>
    </div>
  );
}

// ── Main component ─────────────────────────────────────────────────────────────

export function ProcessingStatus({ job }: Props) {
  const feedRef = useRef<HTMLDivElement>(null);
  const prevCount = useRef(0);
  const [lightbox, setLightbox] = useState<string | null>(null);
  const [view, setView] = useState<"feed" | "gallery">("feed");

  const events = job?.page_events ?? [];
  const docId = job?.document_id ?? "";

  // Track which events are "new" for the slide-in animation
  const newStart = prevCount.current;
  useEffect(() => { prevCount.current = events.length; });

  // Auto-scroll feed
  useEffect(() => {
    if (view !== "feed") return;
    const el = feedRef.current;
    if (!el) return;
    const nearBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 140;
    if (nearBottom) el.scrollTop = el.scrollHeight;
  }, [events.length, view]);

  if (!job) return <p className="muted pipeline-loading">Connecting to pipeline…</p>;

  const activeStage = STAGES.find((s) => stageState(s.key, job.status) === "active");
  const byStage = job.token_usage?.by_stage;

  const ingestEvents = events.filter((e) => e.stage === "ingest");
  const analyzeEvents = events.filter((e) => e.stage === "analyze");
  const totalPages = ingestEvents[0]?.total ?? analyzeEvents[0]?.total ?? 0;
  const totalFactsSoFar = analyzeEvents[analyzeEvents.length - 1]?.total_so_far ?? 0;

  // Images for gallery (only ingest events with image_id)
  const imageEvents = ingestEvents.filter((e) => e.image_id);
  const embeddedEvents = imageEvents.filter((e) => e.image_kind === "embedded");

  const hasFeed = events.length > 0;

  return (
    <div className="pipeline">
      {/* Hero card */}
      <div className="pipeline__hero">
        {job.status === "completed" ? (
          <div className="pipeline__complete">
            <span className="pipeline__complete-icon">🎉</span>
            <div>
              <h2 className="pipeline__complete-title">Training deck is ready!</h2>
              {job.total_cost_usd != null && (
                <p className="pipeline__complete-cost">
                  Total cost: <strong>${job.total_cost_usd.toFixed(4)}</strong>
                  {job.ocr_pages ? ` · ${job.ocr_pages} pages` : ""}
                  {job.token_usage ? ` · ${job.token_usage.api_calls} AI calls` : ""}
                  {totalFactsSoFar > 0 && ` · ${totalFactsSoFar} facts`}
                </p>
              )}
            </div>
          </div>
        ) : job.status === "failed" ? (
          <div className="pipeline__failed">
            <span>❌</span>
            <div>
              <h2>Generation failed</h2>
              <p className="muted">{job.error || "An unexpected error occurred."}</p>
            </div>
          </div>
        ) : (
          <div className="pipeline__active-info">
            <span className="pipeline__active-icon">{activeStage?.icon ?? "⚙️"}</span>
            <div className="pipeline__active-text">
              <h2 className="pipeline__active-label">{activeStage?.label ?? "Processing"}</h2>
              <p className="pipeline__active-desc">{activeStage?.description ?? job.current_step}</p>
              {job.status === "ingesting" && ingestEvents.length > 0 && (
                <p className="pipeline__live-stat">
                  Page <strong>{ingestEvents[ingestEvents.length - 1]?.page}</strong> of <strong>{totalPages}</strong>
                  {embeddedEvents.length > 0 && <> · <strong>{embeddedEvents.length}</strong> embedded images found</>}
                </p>
              )}
              {job.status === "analyzing_sources" && analyzeEvents.length > 0 && (
                <p className="pipeline__live-stat">
                  <strong>{analyzeEvents.length}</strong> of <strong>{totalPages}</strong> pages analyzed
                  {totalFactsSoFar > 0 && <> · <strong>{totalFactsSoFar}</strong> facts extracted</>}
                </p>
              )}
            </div>
            <div className="pipeline__progress-ring">
              <svg viewBox="0 0 40 40">
                <circle cx="20" cy="20" r="16" fill="none" stroke="var(--border)" strokeWidth="3" />
                <circle
                  cx="20" cy="20" r="16" fill="none"
                  stroke="var(--accent-2)" strokeWidth="3"
                  strokeDasharray={`${(job.progress / 100) * 100.5} 100.5`}
                  strokeLinecap="round"
                  transform="rotate(-90 20 20)"
                />
              </svg>
              <span className="pipeline__progress-pct">{job.progress}%</span>
            </div>
          </div>
        )}
      </div>

      {/* Stage timeline */}
      <div className="pipeline__stages">
        {STAGES.map((stage, i) => {
          const state = stageState(stage.key, job.status);
          const cost = state === "done" ? stageCost(stage.key, byStage) : null;
          return (
            <div key={stage.key} className={`pipeline__stage pipeline__stage--${state}`}>
              <div className="pipeline__stage-node">
                {state === "done" ? "✓" : state === "active" ? stage.icon : "○"}
              </div>
              {i < STAGES.length - 1 && (
                <div className={`pipeline__connector pipeline__connector--${state === "done" ? "done" : "todo"}`} />
              )}
              <div className="pipeline__stage-info">
                <span className="pipeline__stage-label">{stage.label}</span>
                {cost && <span className="pipeline__stage-cost">{cost}</span>}
              </div>
            </div>
          );
        })}
      </div>

      {/* Live extraction panel */}
      {hasFeed && (
        <div className="pev-feed">
          <div className="pev-feed__header">
            {ingestEvents.length > 0 && (
              <span className="pev-feed__stat pev-feed__stat--ingest">
                📄 {ingestEvents.length}{totalPages ? `/${totalPages}` : ""} pages
              </span>
            )}
            {imageEvents.length > 0 && (
              <span className="pev-feed__stat pev-feed__stat--img">
                🖼 {imageEvents.length} images{embeddedEvents.length > 0 ? ` (${embeddedEvents.length} embedded)` : ""}
              </span>
            )}
            {analyzeEvents.length > 0 && (
              <span className="pev-feed__stat pev-feed__stat--analyze">
                🔍 {totalFactsSoFar} facts
              </span>
            )}

            {/* View toggle */}
            {imageEvents.length > 0 && (
              <div className="pev-feed__toggle">
                <button
                  className={`pev-toggle-btn ${view === "feed" ? "pev-toggle-btn--active" : ""}`}
                  onClick={() => setView("feed")}
                >≡ Feed</button>
                <button
                  className={`pev-toggle-btn ${view === "gallery" ? "pev-toggle-btn--active" : ""}`}
                  onClick={() => setView("gallery")}
                >⊞ Images</button>
              </div>
            )}
          </div>

          {view === "feed" ? (
            <div className="pev-feed__scroll" ref={feedRef}>
              {events.map((ev, i) =>
                ev.stage === "ingest"
                  ? <IngestRow key={i} ev={ev} docId={docId} isNew={i >= newStart}
                      onImageClick={(id) => setLightbox(imageUrl(docId, id))} />
                  : <AnalyzeRow key={i} ev={ev} isNew={i >= newStart} />
              )}
            </div>
          ) : (
            <div className="pev-gallery">
              {imageEvents.map((ev, i) => (
                <button
                  key={i}
                  className={`pev-gallery__item ${ev.image_kind === "embedded" ? "pev-gallery__item--embedded" : ""}`}
                  onClick={() => setLightbox(imageUrl(docId, ev.image_id!))}
                  title={`Page ${ev.page}: ${ev.title}`}
                >
                  <img
                    src={imageUrl(docId, ev.image_id!)}
                    alt={`Page ${ev.page}`}
                    loading="lazy"
                    className="pev-gallery__img"
                  />
                  <div className="pev-gallery__label">
                    <span>pg {ev.page}</span>
                    {ev.image_kind === "embedded" && <span className="pev-gallery__embedded-tag">embed</span>}
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Lightbox */}
      {lightbox && (
        <Lightbox src={lightbox} onClose={() => setLightbox(null)} />
      )}
    </div>
  );
}

import { useState } from "react";
import { imageUrl } from "../api/trainingApi";
import { Lightbox } from "./Lightbox";
import type { JobStatusResponse, PageEvent } from "../types/training";

interface Props {
  job: JobStatusResponse;
}

// ── Stage labels ───────────────────────────────────────────────────────────────

const STAGE_META: Record<string, { label: string; icon: string; backendKey: string }> = {
  ingesting:          { label: "Reading",    icon: "📄", backendKey: "ingest" },
  analyzing_sources:  { label: "Analyzing",  icon: "🔍", backendKey: "analyze_sources" },
  planning_training:  { label: "Planning",   icon: "🗂️",  backendKey: "plan_training" },
  retrieving_context: { label: "Connecting", icon: "🔗", backendKey: "retrieve_context" },
  generating_content: { label: "Authoring",  icon: "✍️",  backendKey: "generate_content" },
  validating:         { label: "Reviewing",  icon: "✅", backendKey: "validate" },
  rendering:          { label: "Building",   icon: "📊", backendKey: "rendering" },
};

const STAGE_ORDER = [
  "ingesting", "analyzing_sources", "planning_training",
  "retrieving_context", "generating_content", "validating", "rendering",
];

// ── Pipeline summary ───────────────────────────────────────────────────────────

function PipelineSummary({ job }: { job: JobStatusResponse }) {
  const byStage = job.token_usage?.by_stage ?? {};

  return (
    <div className="report-pipeline">
      {STAGE_ORDER.map((stageKey) => {
        const meta = STAGE_META[stageKey];
        const stats = byStage[meta.backendKey];
        const hasCost = stats?.cost_usd != null && stats.cost_usd > 0;
        const hasTokens = stats && (stats.prompt_tokens || stats.completion_tokens);
        return (
          <div key={stageKey} className={`report-stage ${stats ? "report-stage--ran" : "report-stage--skip"}`}>
            <span className="report-stage__icon">{meta.icon}</span>
            <div className="report-stage__body">
              <span className="report-stage__label">{meta.label}</span>
              {stats ? (
                <span className="report-stage__detail">
                  {stats.api_calls ? `${stats.api_calls} call${stats.api_calls > 1 ? "s" : ""}` : ""}
                  {hasTokens && ` · ${((stats.prompt_tokens ?? 0) / 1000).toFixed(1)}k in / ${((stats.completion_tokens ?? 0) / 1000).toFixed(1)}k out`}
                  {hasCost && ` · $${stats.cost_usd!.toFixed(4)}`}
                </span>
              ) : (
                <span className="report-stage__detail report-stage__detail--skip">skipped</span>
              )}
            </div>
            {hasCost && (
              <span className="report-stage__cost">${stats!.cost_usd!.toFixed(4)}</span>
            )}
          </div>
        );
      })}

      <div className="report-total">
        {job.ocr_pages != null && (
          <span className="report-total__item">📄 {job.ocr_pages} pages OCR'd</span>
        )}
        {job.token_usage?.api_calls != null && (
          <span className="report-total__item">🤖 {job.token_usage.api_calls} AI calls</span>
        )}
        {job.total_cost_usd != null && (
          <span className="report-total__item report-total__item--cost">
            Total: <strong>${job.total_cost_usd.toFixed(4)}</strong>
          </span>
        )}
      </div>
    </div>
  );
}

// ── Image gallery ──────────────────────────────────────────────────────────────

function ImageGallery({ events, documentId }: { events: PageEvent[]; documentId: string }) {
  const [lightbox, setLightbox] = useState<string | null>(null);
  const [filter, setFilter] = useState<"all" | "embedded" | "page">("all");

  const imageEvents = events.filter((e) => e.stage === "ingest" && e.image_id);
  const filtered = imageEvents.filter((e) => {
    if (filter === "embedded") return e.image_kind === "embedded";
    if (filter === "page") return e.image_kind !== "embedded";
    return true;
  });

  const embeddedCount = imageEvents.filter((e) => e.image_kind === "embedded").length;

  if (imageEvents.length === 0) {
    return <p className="muted" style={{ padding: "16px 0" }}>No images were captured during extraction.</p>;
  }

  return (
    <>
      <div className="img-gallery__toolbar">
        <span className="img-gallery__count">{imageEvents.length} images</span>
        {embeddedCount > 0 && (
          <div className="img-gallery__filters">
            {(["all", "embedded", "page"] as const).map((f) => (
              <button
                key={f}
                className={`img-gallery__filter-btn ${filter === f ? "img-gallery__filter-btn--active" : ""}`}
                onClick={() => setFilter(f)}
              >
                {f === "all" ? "All" : f === "embedded" ? `Embedded (${embeddedCount})` : "Page renders"}
              </button>
            ))}
          </div>
        )}
      </div>

      <div className="img-gallery__grid">
        {filtered.map((ev, i) => (
          <button
            key={i}
            className={`img-gallery__item ${ev.image_kind === "embedded" ? "img-gallery__item--embedded" : ""}`}
            onClick={() => setLightbox(imageUrl(documentId, ev.image_id!))}
            title={`Page ${ev.page}: ${ev.title}`}
          >
            <img
              src={imageUrl(documentId, ev.image_id!)}
              alt={`Page ${ev.page}`}
              loading="lazy"
              className="img-gallery__img"
            />
            <div className="img-gallery__caption">
              <span className="img-gallery__pg">pg {ev.page}</span>
              <span className="img-gallery__title">{ev.title}</span>
              {ev.image_kind === "embedded" && (
                <span className="img-gallery__embed-tag">embed</span>
              )}
            </div>
          </button>
        ))}
      </div>

      {lightbox && <Lightbox src={lightbox} onClose={() => setLightbox(null)} />}
    </>
  );
}

// ── Main export ────────────────────────────────────────────────────────────────

export function GenerationReport({ job }: Props) {
  const events = job.page_events ?? [];
  const imageEvents = events.filter((e) => e.stage === "ingest" && e.image_id);
  const lastAnalyze = [...events].reverse().find((e) => e.stage === "analyze");
  const totalFacts = lastAnalyze?.total_so_far ?? 0;

  return (
    <div className="gen-report">
      {/* Pipeline summary */}
      <details className="gen-report__section" open>
        <summary className="gen-report__summary">
          <span className="gen-report__summary-icon">⚙️</span>
          Generation pipeline
          <span className="gen-report__summary-meta">
            {job.total_cost_usd != null && `$${job.total_cost_usd.toFixed(4)}`}
            {totalFacts > 0 && ` · ${totalFacts} facts`}
            {job.ocr_pages != null && ` · ${job.ocr_pages} pages`}
          </span>
        </summary>
        <PipelineSummary job={job} />
      </details>

      {/* Image gallery */}
      {imageEvents.length > 0 && (
        <details className="gen-report__section">
          <summary className="gen-report__summary">
            <span className="gen-report__summary-icon">🖼</span>
            Extracted images
            <span className="gen-report__summary-meta">{imageEvents.length} captured</span>
          </summary>
          <ImageGallery events={events} documentId={job.document_id} />
        </details>
      )}
    </div>
  );
}

import { useEffect, useRef, useState } from "react";
import type { ReviewInvite, ReviewRole, ReviewSummary } from "../../types/review";
import {
  getReviewStatus,
  inviteReviewers,
  publishCourse,
  resolveReviewChanges,
  resolveReviewComment,
  reviewAccessUrl,
  startReview,
} from "../../api/reviewApi";

type ReviewTab = "share" | "people" | "feedback";

function useDialog(open: boolean, onClose: () => void) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (open && !el.open) el.showModal();
    if (!open && el.open) el.close();
  }, [open]);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const handler = () => onClose();
    el.addEventListener("close", handler);
    return () => el.removeEventListener("close", handler);
  }, [onClose]);
  const requestClose = () => {
    const el = ref.current;
    if (el?.open) el.close();
    else onClose();
  };
  return { ref, requestClose };
}

function statusLabel(status: string): string {
  const map: Record<string, string> = {
    pending: "Not started",
    viewed: "Viewed",
    approved: "Approved",
    changes_requested: "Changes requested",
    draft: "Draft",
    in_review: "In review",
    published: "Published",
  };
  return map[status] ?? status;
}

function statusClass(status: string): string {
  if (status === "approved" || status === "published") return "co-review__pill--ok";
  if (status === "changes_requested") return "co-review__pill--warn";
  if (status === "viewed" || status === "in_review") return "co-review__pill--info";
  return "co-review__pill--dim";
}

function moduleLabel(inv: ReviewInvite, sections: { id: string; title: string }[]): string {
  if (!inv.section_ids?.length) return "Entire course";
  return inv.section_ids
    .map((id) => sections.find((s) => s.id === id)?.title ?? id)
    .join(", ");
}

export interface ReviewSectionOption {
  id: string;
  title: string;
  lessonCount: number;
}

interface Props {
  open: boolean;
  courseId: string;
  courseTitle: string;
  sections: ReviewSectionOption[];
  onClose: () => void;
}

export function ReviewDialog({ open, courseId, courseTitle, sections, onClose }: Props) {
  const { ref, requestClose } = useDialog(open, onClose);
  const [summary, setSummary] = useState<ReviewSummary | null>(null);
  const [tab, setTab] = useState<ReviewTab>("share");
  const [emails, setEmails] = useState("");
  const [role, setRole] = useState<ReviewRole>("reviewer");
  const [selectedModules, setSelectedModules] = useState<Set<string>>(new Set());
  const [ownerEmail, setOwnerEmail] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    setError(null);
    setTab("share");
    getReviewStatus(courseId)
      .then(setSummary)
      .catch((e) => setError(e instanceof Error ? e.message : "Failed to load review"));
  }, [open, courseId]);

  function toggleModule(id: string) {
    setSelectedModules((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  function selectAllModules() {
    setSelectedModules(new Set(sections.map((s) => s.id)));
  }

  function clearModules() {
    setSelectedModules(new Set());
  }

  async function refresh() {
    setSummary(await getReviewStatus(courseId));
  }

  async function handleStart() {
    setBusy(true);
    setError(null);
    try {
      setSummary(await startReview(courseId, ownerEmail));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to start review");
    } finally {
      setBusy(false);
    }
  }

  async function handleInvite() {
    const list = emails
      .split(/[,;\s]+/)
      .map((e) => e.trim())
      .filter(Boolean);
    if (!list.length) {
      setError("Enter at least one email");
      setTab("share");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const sectionIds = Array.from(selectedModules);
      const result = await inviteReviewers(courseId, list, role, sectionIds);
      setSummary(result);
      setEmails("");
      setTab("people");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to send invites");
    } finally {
      setBusy(false);
    }
  }

  async function handlePublish() {
    setBusy(true);
    setError(null);
    try {
      setSummary(await publishCourse(courseId));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Cannot publish yet");
    } finally {
      setBusy(false);
    }
  }

  async function handleResolve() {
    setBusy(true);
    try {
      setSummary(await resolveReviewChanges(courseId));
    } finally {
      setBusy(false);
    }
  }

  async function handleResolveComment(commentId: string) {
    setBusy(true);
    try {
      setSummary(await resolveReviewComment(courseId, commentId));
    } finally {
      setBusy(false);
    }
  }

  function copyLink(token: string, email: string) {
    const url = reviewAccessUrl(token);
    navigator.clipboard.writeText(url).then(() => {
      setCopied(email);
      setTimeout(() => setCopied(null), 2000);
    });
  }

  const moduleSections = summary?.sections?.length
    ? summary.sections
    : sections.map((s) => ({
        section_id: s.id,
        title: s.title,
        has_approver: false,
        approved: false,
      }));

  const scopeText =
    selectedModules.size === 0
      ? "Entire course"
      : selectedModules.size === sections.length
        ? "All modules"
        : `${selectedModules.size} of ${sections.length} modules`;

  const pendingCount = summary?.invites.filter((i) => i.status === "pending").length ?? 0;
  const openComments = summary?.open_comments ?? 0;

  return (
    <dialog ref={ref} className="co-dialog co-dialog--review">
      <header className="co-review__top">
        <div className="co-review__top-main">
          <p className="co-review__eyebrow">Review &amp; approval</p>
          <h2 className="co-review__title">{courseTitle}</h2>
          {summary && (
            <div className="co-review__topline">
              <span className={`co-review__pill ${statusClass(summary.status)}`}>
                {statusLabel(summary.status)}
              </span>
              <span className="co-dim">
                {summary.responded}/{summary.total_invites || 0} responded
              </span>
              <span className="co-dim">
                {summary.approvers_approved}/{summary.approvers_total || 0} approvers
              </span>
              {openComments > 0 && (
                <span className="co-review__topline-warn">{openComments} open comments</span>
              )}
            </div>
          )}
        </div>
        <div className="co-review__top-actions">
          {summary?.status === "changes_requested" && (
            <button type="button" className="co-btn co-btn--ghost" disabled={busy} onClick={handleResolve}>
              Mark changes addressed
            </button>
          )}
          <button type="button" className="co-btn co-btn--ghost" disabled={busy || !summary} onClick={refresh}>
            Refresh
          </button>
          <button
            type="button"
            className="co-btn"
            disabled={busy || !summary?.can_publish}
            onClick={handlePublish}
            title={summary?.publish_blockers.join("; ") || undefined}
          >
            {summary?.status === "published" ? "Published" : "Publish"}
          </button>
          <button type="button" className="co-btn co-btn--ghost" onClick={requestClose} aria-label="Close">
            Close
          </button>
        </div>
      </header>

      {error && <p className="co-review__error co-review__error--banner">{error}</p>}

      {!summary && !error && (
        <div className="co-review__loading">
          <p className="co-dim">Loading review status…</p>
        </div>
      )}

      {summary && (
        <>
          <nav className="co-review__tabs" aria-label="Review sections">
            <button
              type="button"
              className={`co-review__tab ${tab === "share" ? "is-active" : ""}`}
              onClick={() => setTab("share")}
            >
              Share
            </button>
            <button
              type="button"
              className={`co-review__tab ${tab === "people" ? "is-active" : ""}`}
              onClick={() => setTab("people")}
            >
              People
              {summary.total_invites > 0 && (
                <span className="co-review__tab-count">{summary.total_invites}</span>
              )}
            </button>
            <button
              type="button"
              className={`co-review__tab ${tab === "feedback" ? "is-active" : ""}`}
              onClick={() => setTab("feedback")}
            >
              Feedback
              {openComments > 0 && <span className="co-review__tab-count">{openComments}</span>}
            </button>
          </nav>

          <div className="co-review__workspace">
            {tab === "share" && (
              <div className="co-review__share">
                <aside className="co-review__modules-pane">
                  <div className="co-review__pane-head">
                    <div>
                      <h3 className="co-review__heading">Modules to share</h3>
                      <p className="co-dim co-review__pane-sub">
                        Pick what this invite covers. Leave none selected for the entire course.
                      </p>
                    </div>
                    <div className="co-review__scope-actions">
                      <button type="button" className="co-btn co-btn--ghost co-btn--sm" onClick={selectAllModules}>
                        All
                      </button>
                      <button type="button" className="co-btn co-btn--ghost co-btn--sm" onClick={clearModules}>
                        Clear
                      </button>
                    </div>
                  </div>

                  <div className="co-review__scope-chip">
                    Sharing: <strong>{scopeText}</strong>
                  </div>

                  <ul className="co-review__module-cards">
                    {moduleSections.map((mod) => {
                      const option = sections.find((s) => s.id === mod.section_id);
                      const checked = selectedModules.has(mod.section_id);
                      const approval = !mod.has_approver
                        ? "Needs approver"
                        : mod.approved
                          ? "Approved"
                          : "Awaiting approval";
                      const pill = !mod.has_approver
                        ? "co-review__pill--warn"
                        : mod.approved
                          ? "co-review__pill--ok"
                          : "co-review__pill--info";
                      return (
                        <li key={mod.section_id}>
                          <label className={`co-review__module-card ${checked ? "is-selected" : ""}`}>
                            <input
                              type="checkbox"
                              checked={checked}
                              onChange={() => toggleModule(mod.section_id)}
                            />
                            <div className="co-review__module-card-body">
                              <span className="co-review__module-card-title">{mod.title}</span>
                              <span className="co-dim">
                                {option?.lessonCount ?? 0} lesson{(option?.lessonCount ?? 0) === 1 ? "" : "s"}
                              </span>
                            </div>
                            <span className={`co-review__pill ${pill}`}>{approval}</span>
                          </label>
                        </li>
                      );
                    })}
                  </ul>
                </aside>

                <section className="co-review__invite-pane">
                  {summary.status === "draft" && summary.total_invites === 0 && (
                    <div className="co-review__start-card">
                      <h3 className="co-review__heading">Start a review round</h3>
                      <p className="co-dim">
                        Open the round, then invite reviewers or approvers to specific modules.
                      </p>
                      <label className="co-review__field">
                        <span>Your email (optional)</span>
                        <input
                          type="email"
                          value={ownerEmail}
                          onChange={(e) => setOwnerEmail(e.target.value)}
                          placeholder="you@company.com"
                        />
                      </label>
                      <button type="button" className="co-btn" disabled={busy} onClick={handleStart}>
                        Start review
                      </button>
                    </div>
                  )}

                  <div className="co-review__invite-card">
                    <h3 className="co-review__heading">Invite people</h3>
                    <p className="co-dim co-review__pane-sub">
                      Reviewers comment. Approvers can approve their assigned modules.
                    </p>

                    <label className="co-review__field">
                      <span>Email addresses</span>
                      <textarea
                        value={emails}
                        onChange={(e) => setEmails(e.target.value)}
                        placeholder={"alex@company.com\njordan@company.com"}
                        rows={3}
                      />
                    </label>

                    <div className="co-review__role-block">
                      <span className="co-review__field-label">Role</span>
                      <div className="co-review__segment" role="group" aria-label="Invite role">
                        <button
                          type="button"
                          className={`co-review__segment-btn ${role === "reviewer" ? "is-active" : ""}`}
                          onClick={() => setRole("reviewer")}
                        >
                          Reviewer
                        </button>
                        <button
                          type="button"
                          className={`co-review__segment-btn ${role === "approver" ? "is-active" : ""}`}
                          onClick={() => setRole("approver")}
                        >
                          Approver
                        </button>
                      </div>
                    </div>

                    <div className="co-review__invite-footer">
                      <p className="co-dim">
                        Scope: <strong>{scopeText}</strong>
                      </p>
                      <button type="button" className="co-btn" disabled={busy} onClick={handleInvite}>
                        Send invites
                      </button>
                    </div>
                  </div>
                </section>
              </div>
            )}

            {tab === "people" && (
              <div className="co-review__people">
                {summary.invites.length === 0 ? (
                  <div className="co-review__empty">
                    <p>No one invited yet.</p>
                    <button type="button" className="co-btn" onClick={() => setTab("share")}>
                      Invite someone
                    </button>
                  </div>
                ) : (
                  <>
                    {pendingCount > 0 && (
                      <p className="co-review__people-summary">
                        {pendingCount} awaiting review — copy a link to remind them.
                      </p>
                    )}
                    <ul className="co-review__people-list">
                      {summary.invites.map((inv) => (
                        <li key={inv.invite_id} className="co-review__person">
                          <div className="co-review__person-main">
                            <div className="co-review__person-who">
                              <strong>{inv.name || inv.email}</strong>
                              {inv.name && <span className="co-dim">{inv.email}</span>}
                            </div>
                            <div className="co-review__person-meta">
                              <span className="co-review__pill co-review__pill--dim">
                                {inv.role === "approver" ? "Approver" : "Reviewer"}
                              </span>
                              <span className={`co-review__pill ${statusClass(inv.status)}`}>
                                {statusLabel(inv.status)}
                              </span>
                            </div>
                            <p className="co-review__person-scope">
                              <span className="co-dim">Modules · </span>
                              {moduleLabel(inv, sections)}
                            </p>
                          </div>
                          <button
                            type="button"
                            className="co-btn co-btn--ghost"
                            onClick={() => copyLink(inv.token, inv.email)}
                          >
                            {copied === inv.email ? "Copied" : "Copy link"}
                          </button>
                        </li>
                      ))}
                    </ul>
                  </>
                )}
              </div>
            )}

            {tab === "feedback" && (
              <div className="co-review__feedback">
                {summary.comments.length === 0 ? (
                  <div className="co-review__empty">
                    <p>No comments yet. Reviewers leave feedback from their review link.</p>
                  </div>
                ) : (
                  <ul className="co-review__comment-list">
                    {summary.comments.map((c) => (
                      <li key={c.comment_id} className={c.resolved ? "is-resolved" : ""}>
                        <div className="co-review__comment-meta">
                          <span>{c.author_name || c.author_email}</span>
                          {c.lesson_id && <span className="co-dim"> · {c.lesson_id}</span>}
                          {c.resolved ? (
                            <span className="co-review__pill co-review__pill--dim">Resolved</span>
                          ) : (
                            <button
                              type="button"
                              className="co-btn co-btn--ghost co-btn--sm"
                              disabled={busy}
                              onClick={() => handleResolveComment(c.comment_id)}
                            >
                              Resolve
                            </button>
                          )}
                        </div>
                        <p>{c.body}</p>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )}
          </div>
        </>
      )}
    </dialog>
  );
}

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
  return ref;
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
  if (!inv.section_ids?.length) return "All modules";
  return inv.section_ids
    .map((id) => sections.find((s) => s.id === id)?.title ?? id)
    .join(", ");
}

interface Props {
  open: boolean;
  courseId: string;
  courseTitle: string;
  sections: { id: string; title: string }[];
  onClose: () => void;
}

export function ReviewDialog({ open, courseId, courseTitle, sections, onClose }: Props) {
  const ref = useDialog(open, onClose);
  const [summary, setSummary] = useState<ReviewSummary | null>(null);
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
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const sectionIds = Array.from(selectedModules);
      const result = await inviteReviewers(courseId, list, role, sectionIds);
      setSummary(result);
      setEmails("");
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

  const pending = summary?.invites.filter((i) => i.status === "pending") ?? [];
  const moduleSections = summary?.sections?.length ? summary.sections : sections.map((s) => ({
    section_id: s.id,
    title: s.title,
    has_approver: false,
    approved: false,
  }));

  return (
    <dialog ref={ref} className="co-dialog co-dialog--review">
      <header className="co-dialog__head">
        <span>Review &amp; approval — {courseTitle}</span>
        <button type="button" className="co-btn co-btn--ghost" onClick={onClose}>
          Close
        </button>
      </header>

      <div className="co-dialog__body co-review">
        {error && <p className="co-review__error">{error}</p>}

        {!summary && !error && <p className="co-dim">Loading review status…</p>}

        {summary && (
          <>
            <div className="co-review__stats">
              <div>
                <div className="co-review__stat-label">Status</div>
                <span className={`co-review__pill ${statusClass(summary.status)}`}>
                  {statusLabel(summary.status)}
                </span>
              </div>
              <div>
                <div className="co-review__stat-label">Responded</div>
                <div className="co-review__stat-value">
                  {summary.responded} / {summary.total_invites}
                </div>
              </div>
              <div>
                <div className="co-review__stat-label">Approvers</div>
                <div className="co-review__stat-value">
                  {summary.approvers_approved} / {summary.approvers_total}
                </div>
              </div>
              <div>
                <div className="co-review__stat-label">Open comments</div>
                <div className="co-review__stat-value">{summary.open_comments}</div>
              </div>
            </div>

            {moduleSections.length > 0 && (
              <div className="co-review__section">
                <h3 className="co-review__heading">Module approval</h3>
                <ul className="co-review__module-list">
                  {moduleSections.map((mod) => (
                    <li key={mod.section_id}>
                      <span>{mod.title}</span>
                      <span className={`co-review__pill ${mod.approved ? "co-review__pill--ok" : mod.has_approver ? "co-review__pill--info" : "co-review__pill--warn"}`}>
                        {!mod.has_approver ? "No approver" : mod.approved ? "Approved" : "Pending"}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {summary.status === "draft" && summary.total_invites === 0 && (
              <div className="co-review__section">
                <h3 className="co-review__heading">Start a review round</h3>
                <p className="co-dim">Invite people to review specific modules or the full course.</p>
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

            <div className="co-review__section">
              <h3 className="co-review__heading">Invite people</h3>
              <div className="co-review__invite-row">
                <input
                  type="text"
                  value={emails}
                  onChange={(e) => setEmails(e.target.value)}
                  placeholder="email@company.com, another@company.com"
                />
                <select value={role} onChange={(e) => setRole(e.target.value as ReviewRole)}>
                  <option value="reviewer">Reviewer</option>
                  <option value="approver">Approver</option>
                </select>
                <button type="button" className="co-btn" disabled={busy} onClick={handleInvite}>
                  Invite
                </button>
              </div>

              {sections.length > 0 && (
                <div className="co-review__modules">
                  <span className="co-review__modules-label">Assign to modules (none selected = entire course)</span>
                  <div className="co-review__modules-grid">
                    {sections.map((section) => (
                      <label key={section.id} className="co-review__module-check">
                        <input
                          type="checkbox"
                          checked={selectedModules.has(section.id)}
                          onChange={() => toggleModule(section.id)}
                        />
                        <span>{section.title}</span>
                      </label>
                    ))}
                  </div>
                </div>
              )}

              <p className="co-dim co-review__hint">
                Reviewers can comment on their assigned modules. Each module needs an approver before publish.
              </p>
            </div>

            {summary.invites.length > 0 && (
              <div className="co-review__section">
                <h3 className="co-review__heading">Reviewer status</h3>
                <table className="co-review__table">
                  <thead>
                    <tr>
                      <th>Person</th>
                      <th>Role</th>
                      <th>Modules</th>
                      <th>Status</th>
                      <th>Link</th>
                    </tr>
                  </thead>
                  <tbody>
                    {summary.invites.map((inv) => (
                      <tr key={inv.invite_id}>
                        <td>
                          <div>{inv.name || inv.email}</div>
                          {inv.name && <div className="co-dim">{inv.email}</div>}
                        </td>
                        <td>{inv.role}</td>
                        <td className="co-dim">{moduleLabel(inv, sections)}</td>
                        <td>
                          <span className={`co-review__pill ${statusClass(inv.status)}`}>
                            {statusLabel(inv.status)}
                          </span>
                        </td>
                        <td>
                          <button
                            type="button"
                            className="co-btn co-btn--ghost co-btn--sm"
                            onClick={() => copyLink(inv.token, inv.email)}
                          >
                            {copied === inv.email ? "Copied" : "Copy link"}
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {pending.length > 0 && (
              <div className="co-review__section co-review__section--pending">
                <h3 className="co-review__heading">Awaiting review ({pending.length})</h3>
                <ul className="co-review__pending-list">
                  {pending.map((inv) => (
                    <li key={inv.invite_id}>
                      <span>{inv.email}</span>
                      <span className="co-dim">{moduleLabel(inv, sections)}</span>
                      <button
                        type="button"
                        className="co-btn co-btn--ghost co-btn--sm"
                        onClick={() => copyLink(inv.token, inv.email)}
                      >
                        Copy reminder link
                      </button>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {summary.comments.length > 0 && (
              <div className="co-review__section">
                <h3 className="co-review__heading">Comments</h3>
                <ul className="co-review__comment-list">
                  {summary.comments.map((c) => (
                    <li key={c.comment_id} className={c.resolved ? "is-resolved" : ""}>
                      <div className="co-review__comment-meta">
                        <span>{c.author_name || c.author_email}</span>
                        {c.lesson_id && <span className="co-dim"> · lesson {c.lesson_id}</span>}
                        {!c.resolved && (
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
              </div>
            )}

            <div className="co-review__footer">
              {summary.status === "changes_requested" && (
                <button type="button" className="co-btn co-btn--ghost" disabled={busy} onClick={handleResolve}>
                  Mark changes addressed
                </button>
              )}
              <button type="button" className="co-btn co-btn--ghost" disabled={busy} onClick={refresh}>
                Refresh
              </button>
              <button
                type="button"
                className="co-btn"
                disabled={busy || !summary.can_publish}
                onClick={handlePublish}
                title={summary.publish_blockers.join("; ")}
              >
                {summary.status === "published" ? "Published" : "Publish course"}
              </button>
            </div>

            {!summary.can_publish && summary.publish_blockers.length > 0 && summary.status !== "published" && (
              <p className="co-dim co-review__blockers">
                Blocked: {summary.publish_blockers.join(" · ")}
              </p>
            )}
          </>
        )}
      </div>
    </dialog>
  );
}

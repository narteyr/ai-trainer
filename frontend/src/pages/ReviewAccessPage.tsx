import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  addReviewComment,
  getReviewAccess,
  markReviewOpened,
  submitReviewDecision,
} from "../api/reviewApi";
import type { CourseLesson } from "../types/course";
import type { ReviewAccess, ReviewComment } from "../types/review";
import { CourseOutline } from "../components/player/CourseOutline";
import { LessonStage } from "../components/player/LessonStage";
import { ZoomDialog } from "../components/player/PlayerDialogs";
import "../course.css";

export function ReviewAccessPage() {
  const { token = "" } = useParams();
  const [data, setData] = useState<ReviewAccess | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [activeLessonId, setActiveLessonId] = useState("");
  const [visited, setVisited] = useState<Set<string>>(new Set());
  const [outlineCollapsed, setOutlineCollapsed] = useState(false);
  const [zoom, setZoom] = useState<{ src: string; caption: string } | null>(null);
  const [comment, setComment] = useState("");
  const [decisionNote, setDecisionNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [submitted, setSubmitted] = useState(false);

  const lessons: CourseLesson[] = useMemo(
    () => (data ? data.course.sections.flatMap((s) => s.lessons) : []),
    [data],
  );
  const activeIndex = lessons.findIndex((l) => l.id === activeLessonId);
  const activeLesson = activeIndex >= 0 ? lessons[activeIndex] : null;

  const lessonComments = useMemo(() => {
    if (!data || !activeLessonId) return [];
    return data.comments.filter((c) => c.lesson_id === activeLessonId);
  }, [data, activeLessonId]);

  useEffect(() => {
    getReviewAccess(token)
      .then((access) => {
        setData(access);
        const first = access.course.sections[0]?.lessons[0];
        if (first) {
          setActiveLessonId(first.id);
          setVisited(new Set([first.id]));
        }
        if (access.invite.status === "pending") {
          markReviewOpened(token).catch(() => undefined);
        }
      })
      .catch((e) => setError(e instanceof Error ? e.message : "Invalid review link"));
  }, [token]);

  const goTo = useCallback((lessonId: string) => {
    setActiveLessonId(lessonId);
    setVisited((prev) => new Set(prev).add(lessonId));
  }, []);

  const step = useCallback(
    (delta: number) => {
      const next = lessons[activeIndex + delta];
      if (next) goTo(next.id);
    },
    [lessons, activeIndex, goTo],
  );

  async function handleComment() {
    if (!comment.trim()) return;
    setBusy(true);
    try {
      await addReviewComment(token, comment, activeLessonId);
      const refreshed = await getReviewAccess(token);
      setData(refreshed);
      setComment("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to post comment");
    } finally {
      setBusy(false);
    }
  }

  async function handleDecision(decision: "approve" | "request_changes") {
    setBusy(true);
    setError(null);
    try {
      await submitReviewDecision(token, decision, decisionNote);
      const refreshed = await getReviewAccess(token);
      setData(refreshed);
      setSubmitted(true);
      setDecisionNote("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to submit decision");
    } finally {
      setBusy(false);
    }
  }

  if (error) {
    return (
      <div className="co-shell co-shell--message">
        <p>Could not open this review link: {error}</p>
        <Link to="/" className="co-btn">Back to home</Link>
      </div>
    );
  }

  if (!data || !activeLesson) {
    return (
      <div className="co-shell co-shell--message">
        <p className="co-dim">Loading review…</p>
      </div>
    );
  }

  const progress = lessons.length ? Math.round(((activeIndex + 1) / lessons.length) * 100) : 0;
  const invite = data.invite;
  const alreadyDecided = invite.status === "approved" || invite.status === "changes_requested";

  return (
    <div className="co-shell co-shell--review">
      <CourseOutline
        course={data.course}
        activeLessonId={activeLessonId}
        visited={visited}
        collapsed={outlineCollapsed}
        progressLabel={`Lesson ${activeIndex + 1} of ${lessons.length}`}
        progressPct={progress}
        onSelect={goTo}
      />

      <main className="co-stage">
        <div className="co-readbar" style={{ width: `${progress}%` }} aria-hidden />

        <div className="co-review-banner">
          <span className="co-review-banner__label">Review mode</span>
          <span className="co-dim">
            {data.invite.name || data.invite.email} · {data.invite.role} · {data.scope_label}
            {alreadyDecided && ` · ${invite.status.replace("_", " ")}`}
          </span>
        </div>

        <button
          type="button"
          className="co-float co-float--toggle"
          onClick={() => setOutlineCollapsed((v) => !v)}
          aria-label="Toggle outline"
        >
          {outlineCollapsed ? "›" : "‹"}
        </button>

        <LessonStage lesson={activeLesson} onZoom={(src, caption) => setZoom({ src, caption })} />

        <section className="co-review-comments">
          <h3 className="co-review-comments__title">Comments on this lesson</h3>
          {lessonComments.length === 0 && <p className="co-dim">No comments yet.</p>}
          <CommentList comments={lessonComments} />
          {!alreadyDecided && (
            <div className="co-review-comments__form">
              <textarea
                value={comment}
                onChange={(e) => setComment(e.target.value)}
                placeholder="Leave feedback on this lesson…"
                rows={3}
              />
              <button type="button" className="co-btn" disabled={busy || !comment.trim()} onClick={handleComment}>
                Add comment
              </button>
            </div>
          )}
        </section>

        <div className="co-float-nav">
          <button
            type="button"
            className="co-float co-float--round"
            disabled={activeIndex <= 0}
            onClick={() => step(-1)}
          >
            ←
          </button>
          <button
            type="button"
            className="co-float co-float--round co-float--primary"
            disabled={activeIndex >= lessons.length - 1}
            onClick={() => step(1)}
          >
            →
          </button>
        </div>
      </main>

      {!alreadyDecided && !submitted && (
        <footer className="co-review-decision">
          <textarea
            value={decisionNote}
            onChange={(e) => setDecisionNote(e.target.value)}
            placeholder="Optional note with your decision…"
            rows={2}
          />
          <div className="co-review-decision__actions">
            {data.can_approve ? (
              <button
                type="button"
                className="co-btn"
                disabled={busy}
                onClick={() => handleDecision("approve")}
              >
                Approve course
              </button>
            ) : null}
            <button
              type="button"
              className="co-btn co-btn--ghost"
              disabled={busy}
              onClick={() => handleDecision("request_changes")}
            >
              Request changes
            </button>
          </div>
        </footer>
      )}

      {(alreadyDecided || submitted) && (
        <footer className="co-review-decision co-review-decision--done">
          <p>
            Your response was recorded
            {invite.decision_note ? `: ${invite.decision_note}` : "."}
          </p>
        </footer>
      )}

      <ZoomDialog
        open={Boolean(zoom)}
        src={zoom?.src ?? ""}
        caption={zoom?.caption ?? ""}
        onClose={() => setZoom(null)}
      />
    </div>
  );
}

function CommentList({ comments }: { comments: ReviewComment[] }) {
  if (!comments.length) return null;
  return (
    <ul className="co-review-comments__list">
      {comments.map((c) => (
        <li key={c.comment_id}>
          <div className="co-dim">{c.author_name || c.author_email}</div>
          <p>{c.body}</p>
        </li>
      ))}
    </ul>
  );
}

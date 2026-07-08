import { useEffect, useRef } from "react";
import type { CourseSummary } from "../../api/courseApi";
import type { Course, CourseRevision } from "../../types/course";

/* ---- shared dialog behavior ---- */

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

/* ---- zoom ---- */

interface ZoomProps {
  open: boolean;
  src: string;
  caption: string;
  onClose: () => void;
}

export function ZoomDialog({ open, src, caption, onClose }: ZoomProps) {
  const ref = useDialog(open, onClose);
  return (
    <dialog ref={ref} className="co-dialog co-dialog--zoom">
      <header className="co-dialog__head">
        <span>{caption}</span>
        <button type="button" className="co-btn co-btn--ghost" onClick={onClose}>Close</button>
      </header>
      <div className="co-dialog__zoombox">{src && <img src={src} alt={caption} />}</div>
    </dialog>
  );
}

/* ---- resources ---- */

interface ResourcesProps {
  open: boolean;
  course: Course;
  onClose: () => void;
}

export function ResourcesDialog({ open, course, onClose }: ResourcesProps) {
  const ref = useDialog(open, onClose);
  return (
    <dialog ref={ref} className="co-dialog">
      <header className="co-dialog__head">
        <span>Resources</span>
        <button type="button" className="co-btn co-btn--ghost" onClick={onClose}>Close</button>
      </header>
      <div className="co-dialog__body">
        {course.resources.length === 0 && <p className="co-dim">No resources recorded for this course.</p>}
        {course.resources.map((r, i) => (
          <div className="co-resource" key={i}>
            <div className="co-resource__label">{r.label}</div>
            {r.detail && <div className="co-dim">{r.detail}</div>}
          </div>
        ))}
        <div className="co-resource">
          <div className="co-resource__label">Generation details</div>
          <div className="co-dim">
            Audience: {course.audience || "—"} · Goal: {course.training_goal || "—"} · {course.version}
          </div>
        </div>
      </div>
    </dialog>
  );
}

/* ---- library (all generated courses) ---- */

interface LibraryProps {
  open: boolean;
  courses: CourseSummary[];
  currentCourseId: string;
  onOpenCourse: (courseId: string) => void;
  onNewProject: () => void;
  onClose: () => void;
}

export function LibraryDialog({ open, courses, currentCourseId, onOpenCourse, onNewProject, onClose }: LibraryProps) {
  const ref = useDialog(open, onClose);
  return (
    <dialog ref={ref} className="co-dialog">
      <header className="co-dialog__head">
        <span>Course library</span>
        <div style={{ display: "flex", gap: 8 }}>
          <button type="button" className="co-btn" onClick={onNewProject}>+ New project</button>
          <button type="button" className="co-btn co-btn--ghost" onClick={onClose}>Close</button>
        </div>
      </header>
      <div className="co-dialog__body">
        {courses.length === 0 && <p className="co-dim">No courses generated yet.</p>}
        {courses.map((c) => (
          <div className="co-revision" key={c.course_id}>
            <div>
              <div className="co-resource__label">
                {c.title}
                {c.course_id === currentCourseId && <span className="co-chip">open</span>}
              </div>
              <div className="co-dim">
                {c.lessons} lessons · rev {c.revision} · {c.updated_at ? new Date(c.updated_at).toLocaleString() : "—"}
              </div>
            </div>
            {c.course_id !== currentCourseId && (
              <button type="button" className="co-btn co-btn--ghost" onClick={() => onOpenCourse(c.course_id)}>
                Open
              </button>
            )}
          </div>
        ))}
      </div>
    </dialog>
  );
}

/* ---- history / revisions ---- */

interface HistoryProps {
  open: boolean;
  revisions: CourseRevision[];
  currentRevision: number;
  busy: boolean;
  onRevert: (revision: number) => void;
  onClose: () => void;
}

export function HistoryDialog({ open, revisions, currentRevision, busy, onRevert, onClose }: HistoryProps) {
  const ref = useDialog(open, onClose);
  const ordered = [...revisions].reverse();
  return (
    <dialog ref={ref} className="co-dialog">
      <header className="co-dialog__head">
        <span>History</span>
        <button type="button" className="co-btn co-btn--ghost" onClick={onClose}>Close</button>
      </header>
      <div className="co-dialog__body">
        {ordered.map((rev) => (
          <div className="co-revision" key={rev.revision}>
            <div>
              <div className="co-resource__label">
                Revision {rev.revision}
                {rev.revision === currentRevision && <span className="co-chip">current</span>}
              </div>
              <div className="co-dim">
                {rev.note || "—"} · {new Date(rev.saved_at).toLocaleString()}
              </div>
            </div>
            {rev.revision !== currentRevision && (
              <button
                type="button"
                className="co-btn co-btn--ghost"
                disabled={busy}
                onClick={() => onRevert(rev.revision)}
              >
                Restore
              </button>
            )}
          </div>
        ))}
      </div>
    </dialog>
  );
}

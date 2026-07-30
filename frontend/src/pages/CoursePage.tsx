import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  exportCoursePptx,
  getCourse,
  getRevisions,
  listCourses,
  revertRevision,
  type CourseSummary,
} from "../api/courseApi";
import type { Course, CourseLesson, CourseRevision } from "../types/course";
import { CourseOutline } from "../components/player/CourseOutline";
import { LessonStage } from "../components/player/LessonStage";
import { ChatSidebar } from "../components/player/ChatSidebar";
import { HistoryDialog, LibraryDialog, ResourcesDialog, ZoomDialog } from "../components/player/PlayerDialogs";
import { ReviewDialog } from "../components/player/ReviewDialog";
import { TrainingWindow } from "../components/player/TrainingWindow";
import { ErrorBoundary } from "../components/ErrorBoundary";
import "../course.css";

export function CoursePage() {
  const { courseId = "" } = useParams();
  const navigate = useNavigate();
  const [course, setCourse] = useState<Course | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [activeLessonId, setActiveLessonId] = useState<string>("");
  const [visited, setVisited] = useState<Set<string>>(new Set());
  const [outlineCollapsed, setOutlineCollapsed] = useState(false);

  const [zoom, setZoom] = useState<{ src: string; caption: string } | null>(null);
  const [showResources, setShowResources] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const [chatCollapsed, setChatCollapsed] = useState(() => {
    const saved = localStorage.getItem("co-chat-collapsed");
    // Default collapsed so slides + notes own the viewport; expand when needed.
    return saved === null ? true : saved === "1";
  });
  const [showLibrary, setShowLibrary] = useState(false);
  const [showReview, setShowReview] = useState(false);
  const [showTraining, setShowTraining] = useState(false);
  const [library, setLibrary] = useState<CourseSummary[]>([]);
  const [revisions, setRevisions] = useState<CourseRevision[]>([]);
  const [busy, setBusy] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);
  const [showMenu, setShowMenu] = useState(false);
  const [theme, setTheme] = useState<"light" | "dark">(() => {
    const saved = localStorage.getItem("co-theme");
    if (saved === "light" || saved === "dark") return saved;
    return window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  });

  useEffect(() => {
    localStorage.setItem("co-theme", theme);
  }, [theme]);

  useEffect(() => {
    localStorage.setItem("co-chat-collapsed", chatCollapsed ? "1" : "0");
  }, [chatCollapsed]);

  const lessons: CourseLesson[] = useMemo(
    () => (course ? course.sections.flatMap((s) => s.lessons) : []),
    [course],
  );
  const activeIndex = lessons.findIndex((l) => l.id === activeLessonId);
  const activeLesson = activeIndex >= 0 ? lessons[activeIndex] : null;

  useEffect(() => {
    getCourse(courseId)
      .then((data) => {
        setCourse(data);
        const first = data.sections[0]?.lessons[0];
        if (first) {
          setActiveLessonId(first.id);
          setVisited(new Set([first.id]));
        }
      })
      .catch((e) => setError(e instanceof Error ? e.message : "Failed to load course"));
  }, [courseId]);

  const [flashLessonId, setFlashLessonId] = useState<string | null>(null);
  const flashTimer = useRef<number | null>(null);

  const goTo = useCallback((lessonId: string) => {
    setActiveLessonId(lessonId);
    setVisited((prev) => new Set(prev).add(lessonId));
  }, []);

  const openLessonFromChat = useCallback(
    (lessonId: string) => {
      goTo(lessonId);
      if (flashTimer.current) window.clearTimeout(flashTimer.current);
      setFlashLessonId(lessonId);
      flashTimer.current = window.setTimeout(() => setFlashLessonId(null), 1400);
      // On narrow layouts chat is full-screen — return to the course after jumping.
      if (typeof window !== "undefined" && window.matchMedia("(max-width: 1180px)").matches) {
        setChatCollapsed(true);
      }
    },
    [goTo],
  );

  const step = useCallback(
    (delta: number) => {
      const next = lessons[activeIndex + delta];
      if (next) goTo(next.id);
    },
    [lessons, activeIndex, goTo],
  );

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (zoom || showResources || showHistory || showLibrary || showTraining) return;
      if ((e.target as HTMLElement)?.tagName === "TEXTAREA") return;
      if (e.key === "ArrowRight") step(1);
      if (e.key === "ArrowLeft") step(-1);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [step, zoom, showResources, showHistory, showLibrary, showTraining]);

  // close the overflow menu on any outside click
  useEffect(() => {
    if (!showMenu) return;
    function onDocClick(e: MouseEvent) {
      if (!menuRef.current?.contains(e.target as Node)) setShowMenu(false);
    }
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, [showMenu]);

  async function openLibrary() {
    setShowMenu(false);
    setShowLibrary(true);
    try {
      setLibrary(await listCourses());
    } catch {
      /* dialog shows empty state */
    }
  }

  async function openHistory() {
    setShowMenu(false);
    setShowHistory(true);
    try {
      setRevisions(await getRevisions(courseId));
    } catch {
      /* dialog shows empty state */
    }
  }

  async function handleRevert(revision: number) {
    setBusy(true);
    try {
      const restored = await revertRevision(courseId, revision);
      setCourse(restored);
      setRevisions(await getRevisions(courseId));
    } finally {
      setBusy(false);
    }
  }

  async function handleExport() {
    setShowMenu(false);
    setBusy(true);
    try {
      const blob = await exportCoursePptx(courseId);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${course?.title || "training_deck"}.pptx`;
      a.click();
      URL.revokeObjectURL(url);
    } finally {
      setBusy(false);
    }
  }

  if (error) {
    return (
      <div className="co-shell co-shell--message" data-theme={theme}>
        <p>Could not load this course: {error}</p>
        <p className="co-dim" style={{ maxWidth: 420, textAlign: "center" }}>
          This may be an older generation without course data. You can still open its
          generation report, or start a new project.
        </p>
        <div style={{ display: "flex", gap: 10 }}>
          <Link to={`/review/${courseId}`} className="co-btn co-btn--ghost">View report</Link>
          <Link to="/" className="co-btn">Back to upload</Link>
        </div>
      </div>
    );
  }
  if (!course || !activeLesson) {
    return <div className="co-shell co-shell--message" data-theme={theme}><p className="co-dim">Loading course…</p></div>;
  }

  const progress = lessons.length ? Math.round(((activeIndex + 1) / lessons.length) * 100) : 0;

  const shellClass = [
    "co-shell",
    "co-shell--chat",
    chatCollapsed ? "co-shell--chat-collapsed" : "co-shell--chat-open",
  ].join(" ");

  return (
    <div className={shellClass} data-theme={theme}>
      <CourseOutline
        course={course}
        activeLessonId={activeLessonId}
        visited={visited}
        collapsed={outlineCollapsed}
        progressLabel={`Lesson ${activeIndex + 1} of ${lessons.length}`}
        progressPct={progress}
        onSelect={goTo}
      />

      <main className="co-stage">
        <div className="co-readbar" style={{ width: `${progress}%` }} aria-hidden />

        <button
          type="button"
          className="co-float co-float--toggle"
          onClick={() => setOutlineCollapsed((v) => !v)}
          aria-label="Toggle outline"
          title="Toggle outline"
        >
          {outlineCollapsed ? "›" : "‹"}
        </button>

        <div className="co-float-cluster">
          <button
            type="button"
            className="co-float co-float--label co-float--primary"
            onClick={() => {
              setShowMenu(false);
              setShowTraining(true);
            }}
          >
            Start training
          </button>
          <button
            type="button"
            className="co-float"
            onClick={() => setTheme((t) => (t === "dark" ? "light" : "dark"))}
            aria-label="Toggle theme"
            title={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
          >
            {theme === "dark" ? "☀" : "☾"}
          </button>
          <button
            type="button"
            className={`co-float co-float--label ${showReview ? "is-on" : ""}`}
            onClick={() => setShowReview((v) => !v)}
          >
            Review
          </button>
          <button
            type="button"
            className={`co-float co-float--label ${chatCollapsed ? "" : "is-on"}`}
            onClick={() => setChatCollapsed((v) => !v)}
          >
            Assistant
          </button>
          <div className="co-menu-anchor" ref={menuRef}>
            <button
              type="button"
              className={`co-float ${showMenu ? "is-on" : ""}`}
              onClick={() => setShowMenu((v) => !v)}
              aria-label="More actions"
              title="More"
            >
              ···
            </button>
            {showMenu && (
              <div className="co-menu" role="menu">
                <button type="button" role="menuitem" onClick={openLibrary}>Library</button>
                <button type="button" role="menuitem" onClick={() => { setShowMenu(false); setShowResources(true); }}>
                  Resources
                </button>
                <button type="button" role="menuitem" onClick={openHistory}>History</button>
                <button type="button" role="menuitem" onClick={() => { setShowMenu(false); setShowReview(true); }}>
                  Review &amp; approval
                </button>
                <div className="co-menu__rule" />
                <button type="button" role="menuitem" disabled={busy} onClick={handleExport}>
                  {busy ? "Working…" : "Export PPTX"}
                </button>
              </div>
            )}
          </div>
        </div>

        <LessonStage
          key={activeLesson.id}
          lesson={activeLesson}
          highlight={flashLessonId === activeLesson.id}
          onZoom={(src, caption) => setZoom({ src, caption })}
        />

        <div className="co-float-nav">
          <button
            type="button"
            className="co-float co-float--round"
            disabled={activeIndex <= 0}
            onClick={() => step(-1)}
            aria-label="Previous lesson"
            title="Previous (←)"
          >
            ←
          </button>
          <button
            type="button"
            className="co-float co-float--round co-float--primary"
            disabled={activeIndex >= lessons.length - 1}
            onClick={() => step(1)}
            aria-label="Next lesson"
            title="Next (→)"
          >
            →
          </button>
        </div>
      </main>

      <ChatSidebar
        courseId={courseId}
        collapsed={chatCollapsed}
        onCourseUpdated={setCourse}
        onCollapse={() => setChatCollapsed(true)}
        onExpand={() => setChatCollapsed(false)}
        onOpenLesson={openLessonFromChat}
      />

      <ZoomDialog open={Boolean(zoom)} src={zoom?.src ?? ""} caption={zoom?.caption ?? ""} onClose={() => setZoom(null)} />
      <ResourcesDialog open={showResources} course={course} onClose={() => setShowResources(false)} />
      <LibraryDialog
        open={showLibrary}
        courses={library}
        currentCourseId={courseId}
        onOpenCourse={(id) => {
          setShowLibrary(false);
          navigate(`/course/${id}`);
        }}
        onNewProject={() => navigate("/")}
        onClose={() => setShowLibrary(false)}
      />
      <HistoryDialog
        open={showHistory}
        revisions={revisions}
        currentRevision={course.revision}
        busy={busy}
        onRevert={handleRevert}
        onClose={() => setShowHistory(false)}
      />
      <ReviewDialog
        open={showReview}
        courseId={courseId}
        courseTitle={course.title}
        sections={course.sections.map((s) => ({
          id: s.id,
          title: s.title,
          lessonCount: s.lessons.length,
        }))}
        onClose={() => setShowReview(false)}
      />
      <ErrorBoundary
        fallback={
          <div style={{ padding: "20px", textAlign: "center" }}>
            <h3>Training Preview Error</h3>
            <p>There was an error loading the training preview.</p>
            <button
              onClick={() => setShowTraining(false)}
              style={{
                marginTop: "10px",
                padding: "8px 16px",
                background: "#e2231a",
                color: "white",
                border: "none",
                borderRadius: "6px",
                cursor: "pointer",
              }}
            >
              Close Preview
            </button>
          </div>
        }
      >
        <TrainingWindow
          open={showTraining}
          course={course}
          theme={theme}
          onClose={() => setShowTraining(false)}
        />
      </ErrorBoundary>
    </div>
  );
}

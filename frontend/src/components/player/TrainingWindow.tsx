import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { Course, CourseLesson } from "../../types/course";
import { CourseOutline } from "./CourseOutline";
import { LessonStage } from "./LessonStage";
import { ZoomDialog } from "./PlayerDialogs";
import { buildLessonScript, useLessonSpeech } from "../../hooks/useLessonSpeech";

interface Props {
  open: boolean;
  course: Course;
  theme: "light" | "dark";
  onClose: () => void;
}

function estimateDurationMs(lesson: CourseLesson): number {
  const chars = buildLessonScript(lesson).length;
  // ~14 chars/sec narration, clamp to a usable scrubber range
  return Math.min(180_000, Math.max(5_000, (chars / 14) * 1000));
}

export function TrainingWindow({ open, course, theme, onClose }: Props) {
  const lessons: CourseLesson[] = useMemo(
    () => course.sections.flatMap((s) => s.lessons),
    [course],
  );

  const [activeLessonId, setActiveLessonId] = useState(lessons[0]?.id ?? "");
  const [visited, setVisited] = useState<Set<string>>(() => new Set(lessons[0] ? [lessons[0].id] : []));
  const [completedIds, setCompletedIds] = useState<Set<string>>(() => new Set());
  const [outlineCollapsed, setOutlineCollapsed] = useState(false);
  const [zoom, setZoom] = useState<{ src: string; caption: string } | null>(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [quizGate, setQuizGate] = useState(false);
  const [courseDone, setCourseDone] = useState(false);
  const [clipProgress, setClipProgress] = useState(0);

  const isPlayingRef = useRef(isPlaying);
  const quizGateRef = useRef(quizGate);
  const activeLessonIdRef = useRef(activeLessonId);
  const clipElapsedRef = useRef(0);
  const clipStartedAtRef = useRef<number | null>(null);
  const clipDurationRef = useRef(5000);

  useEffect(() => {
    isPlayingRef.current = isPlaying;
  }, [isPlaying]);
  useEffect(() => {
    quizGateRef.current = quizGate;
  }, [quizGate]);
  useEffect(() => {
    activeLessonIdRef.current = activeLessonId;
  }, [activeLessonId]);

  // Reset session each time the preview opens.
  useEffect(() => {
    if (!open) return;
    const first = lessons[0];
    if (first) {
      setActiveLessonId(first.id);
      setVisited(new Set([first.id]));
    }
    setCompletedIds(new Set());
    setOutlineCollapsed(false);
    setIsPlaying(false);
    setQuizGate(false);
    setCourseDone(false);
    setZoom(null);
    setClipProgress(0);
    clipElapsedRef.current = 0;
    clipStartedAtRef.current = null;
  }, [open, course.course_id]); // eslint-disable-line react-hooks/exhaustive-deps

  const activeIndex = lessons.findIndex((l) => l.id === activeLessonId);
  const activeLesson = activeIndex >= 0 ? lessons[activeIndex] : null;

  const unlockedIds = useMemo(() => {
    const ids = new Set<string>();
    if (!lessons.length) return ids;
    ids.add(lessons[0].id);
    for (let i = 1; i < lessons.length; i++) {
      if (completedIds.has(lessons[i - 1].id)) ids.add(lessons[i].id);
      else break;
    }
    return ids;
  }, [lessons, completedIds]);

  const resetClipProgress = useCallback((lesson: CourseLesson | null) => {
    clipElapsedRef.current = 0;
    clipStartedAtRef.current = null;
    clipDurationRef.current = lesson ? estimateDurationMs(lesson) : 5000;
    setClipProgress(0);
  }, []);

  const markComplete = useCallback((lessonId: string) => {
    setCompletedIds((prev) => {
      if (prev.has(lessonId)) return prev;
      const next = new Set(prev);
      next.add(lessonId);
      return next;
    });
  }, []);

  const goTo = useCallback(
    (lessonId: string) => {
      setActiveLessonId(lessonId);
      setVisited((prev) => new Set(prev).add(lessonId));
      setQuizGate(false);
      setCourseDone(false);
      const lesson = lessons.find((l) => l.id === lessonId) ?? null;
      resetClipProgress(lesson);
    },
    [lessons, resetClipProgress],
  );

  const advanceFrom = useCallback(
    (fromId: string) => {
      const idx = lessons.findIndex((l) => l.id === fromId);
      if (idx < 0) return;
      markComplete(fromId);
      const next = lessons[idx + 1];
      if (!next) {
        setCourseDone(true);
        setIsPlaying(false);
        setQuizGate(false);
        setClipProgress(1);
        return;
      }
      setQuizGate(false);
      goTo(next.id);
    },
    [lessons, markComplete, goTo],
  );

  const handleSpeechEnd = useCallback(() => {
    const lessonId = activeLessonIdRef.current;
    const lesson = lessons.find((l) => l.id === lessonId);
    if (!lesson) return;

    setClipProgress(1);
    clipElapsedRef.current = clipDurationRef.current;
    clipStartedAtRef.current = null;

    if (lesson.quiz) {
      setQuizGate(true);
      return;
    }

    if (!isPlayingRef.current) {
      markComplete(lesson.id);
      return;
    }
    advanceFrom(lesson.id);
  }, [lessons, markComplete, advanceFrom]);

  const speech = useLessonSpeech(open ? activeLesson : null, { onEnd: handleSpeechEnd });

  // Drive the scrubber while narrating.
  useEffect(() => {
    if (!open) return;

    if (speech.status === "speaking") {
      if (clipStartedAtRef.current == null) {
        clipStartedAtRef.current = performance.now();
      }
      let raf = 0;
      const tick = () => {
        const started = clipStartedAtRef.current;
        if (started == null) return;
        const elapsed = clipElapsedRef.current + (performance.now() - started);
        const pct = Math.min(0.97, elapsed / clipDurationRef.current);
        setClipProgress(pct);
        raf = requestAnimationFrame(tick);
      };
      raf = requestAnimationFrame(tick);
      return () => cancelAnimationFrame(raf);
    }

    if (speech.status === "paused" && clipStartedAtRef.current != null) {
      clipElapsedRef.current += performance.now() - clipStartedAtRef.current;
      clipStartedAtRef.current = null;
    }
  }, [open, speech.status]);

  // Auto-start narration when entering a lesson while playing (and not gated).
  useEffect(() => {
    if (!open || !activeLesson || !isPlaying || quizGate || courseDone) return;
    const t = window.setTimeout(() => speech.play(), 40);
    return () => window.clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only re-run on lesson / play / gate changes
  }, [open, activeLessonId, isPlaying, quizGate, courseDone]);

  const handlePlayPause = useCallback(() => {
    if (!speech.supported) return;
    if (isPlaying) {
      setIsPlaying(false);
      if (speech.status === "speaking") speech.pause();
      return;
    }

    setCourseDone(false);

    if (speech.status === "paused" && !quizGate) {
      setIsPlaying(true);
      speech.play();
      return;
    }

    if (completedIds.has(activeLessonId) && !quizGate) {
      const next = lessons[activeIndex + 1];
      if (!next) {
        setCourseDone(true);
        return;
      }
      goTo(next.id);
      setIsPlaying(true);
      return;
    }

    setIsPlaying(true);
  }, [isPlaying, speech, quizGate, completedIds, activeLessonId, lessons, activeIndex, goTo]);

  const handleQuizPassed = useCallback(() => {
    const lessonId = activeLessonIdRef.current;
    if (!lessonId) return;
    window.setTimeout(() => {
      if (isPlayingRef.current) {
        advanceFrom(lessonId);
      } else {
        markComplete(lessonId);
        setQuizGate(false);
      }
    }, 650);
  }, [advanceFrom, markComplete]);

  const stepBack = useCallback(() => {
    const prev = lessons[activeIndex - 1];
    if (!prev || !unlockedIds.has(prev.id)) return;
    speech.cancel();
    goTo(prev.id);
  }, [lessons, activeIndex, unlockedIds, speech, goTo]);

  const seekToLesson = useCallback(
    (lessonId: string) => {
      if (!unlockedIds.has(lessonId)) return;
      speech.cancel();
      goTo(lessonId);
    },
    [unlockedIds, speech, goTo],
  );

  const handleClose = useCallback(() => {
    speech.cancel();
    setIsPlaying(false);
    onClose();
  }, [speech, onClose]);

  useEffect(() => {
    if (!open) return;
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") {
        handleClose();
        return;
      }
      if (zoom || quizGateRef.current) return;
      if ((e.target as HTMLElement)?.tagName === "TEXTAREA") return;
      if (e.key === " " || e.key === "k") {
        e.preventDefault();
        handlePlayPause();
      }
      if (e.key === "ArrowLeft") stepBack();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, handleClose, handlePlayPause, stepBack, zoom]);

  if (!open || !activeLesson) return null;

  const completedCount = completedIds.size;
  const progress = lessons.length ? Math.round((completedCount / lessons.length) * 100) : 0;
  const previewUrl = `training.app/learn/${course.course_id}`;

  let statusLabel = "Ready";
  if (!speech.supported) statusLabel = "Speech not supported";
  else if (courseDone) statusLabel = "Course complete";
  else if (quizGate) statusLabel = "Knowledge check";
  else if (isPlaying && speech.status === "speaking") statusLabel = "Playing";
  else if (!isPlaying || speech.status === "paused") statusLabel = "Paused";
  else statusLabel = "Playing";

  return (
    <div className="co-trainwin" role="dialog" aria-modal="true" aria-label="Trainee preview">
      <button type="button" className="co-trainwin__scrim" aria-label="Close preview" onClick={handleClose} />

      <div className="co-trainwin__frame" data-theme={theme}>
        <header className="co-trainwin__chrome">
          <div className="co-trainwin__lights" aria-hidden>
            <button type="button" className="co-trainwin__light co-trainwin__light--close" onClick={handleClose} title="Close" />
            <span className="co-trainwin__light co-trainwin__light--min" />
            <span className="co-trainwin__light co-trainwin__light--max" />
          </div>
          <div className="co-trainwin__url" title={previewUrl}>
            <span className="co-trainwin__lock" aria-hidden />
            <span className="co-trainwin__url-text">{previewUrl}</span>
          </div>
          <span className="co-trainwin__badge">Trainee preview</span>
        </header>

        <div className="co-trainwin__body co-shell co-shell--training co-shell--chat-collapsed" data-theme={theme}>
          <CourseOutline
            course={course}
            activeLessonId={activeLessonId}
            visited={visited}
            collapsed={outlineCollapsed}
            progressLabel={`${completedCount} of ${lessons.length} complete`}
            progressPct={progress}
            onSelect={seekToLesson}
            learnerMode
            unlockedIds={unlockedIds}
            completedIds={completedIds}
          />

          <main className="co-stage co-stage--trainee">
            <button
              type="button"
              className="co-float co-float--toggle"
              onClick={() => setOutlineCollapsed((v) => !v)}
              aria-label="Toggle outline"
              title="Toggle outline"
            >
              {outlineCollapsed ? "›" : "‹"}
            </button>

            <LessonStage
              key={activeLesson.id}
              lesson={activeLesson}
              traineeMode
              showQuiz={quizGate}
              onQuizPassed={handleQuizPassed}
              onZoom={(src, caption) => setZoom({ src, caption })}
            />

            {courseDone && (
              <div className="co-train-complete">
                <p>Training complete</p>
                <button type="button" className="co-float co-float--primary" onClick={handleClose}>
                  Close
                </button>
              </div>
            )}

            <div className="co-vplayer" role="group" aria-label="Playback controls">
              <div className="co-vplayer__scrub" aria-hidden={!lessons.length}>
                {lessons.map((lesson, i) => {
                  const done = completedIds.has(lesson.id);
                  const active = lesson.id === activeLessonId;
                  const unlocked = unlockedIds.has(lesson.id);
                  let fill = 0;
                  if (done) fill = 1;
                  else if (active) fill = quizGate ? 1 : clipProgress;
                  return (
                    <button
                      key={lesson.id}
                      type="button"
                      className={[
                        "co-vplayer__seg",
                        active ? "is-active" : "",
                        done ? "is-done" : "",
                        !unlocked ? "is-locked" : "",
                      ].join(" ")}
                      disabled={!unlocked}
                      title={unlocked ? lesson.title : "Locked"}
                      aria-label={`Lesson ${i + 1}${done ? ", completed" : ""}`}
                      onClick={() => seekToLesson(lesson.id)}
                    >
                      <span className="co-vplayer__seg-fill" style={{ width: `${fill * 100}%` }} />
                    </button>
                  );
                })}
              </div>

              <div className="co-vplayer__row">
                <button
                  type="button"
                  className="co-vplayer__btn"
                  disabled={activeIndex <= 0}
                  onClick={stepBack}
                  aria-label="Previous lesson"
                  title="Previous (←)"
                >
                  <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden>
                    <path fill="currentColor" d="M6 6h2v12H6zm3.5 6 8.5 6V6z" />
                  </svg>
                </button>
                <button
                  type="button"
                  className="co-vplayer__btn co-vplayer__btn--play"
                  onClick={handlePlayPause}
                  disabled={!speech.supported || courseDone}
                  aria-label={isPlaying ? "Pause" : "Play"}
                >
                  {isPlaying ? (
                    <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden>
                      <path fill="currentColor" d="M6 5h4v14H6zm8 0h4v14h-4z" />
                    </svg>
                  ) : (
                    <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden>
                      <path fill="currentColor" d="M8 5v14l11-7z" />
                    </svg>
                  )}
                </button>
                <div className="co-vplayer__meta">
                  <span className="co-vplayer__status">{statusLabel}</span>
                  <span className="co-vplayer__title">{activeLesson.title}</span>
                </div>
                <span className="co-vplayer__pos">
                  {activeIndex + 1} / {lessons.length}
                </span>
              </div>
            </div>
          </main>
        </div>
      </div>

      <ZoomDialog open={Boolean(zoom)} src={zoom?.src ?? ""} caption={zoom?.caption ?? ""} onClose={() => setZoom(null)} />
    </div>
  );
}

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { Course, CourseLesson } from "../../types/course";
import { CourseOutline } from "./CourseOutline";
import { LessonStage } from "./LessonStage";
import { ZoomDialog } from "./PlayerDialogs";
import { useLessonSpeech } from "../../hooks/useLessonSpeech";
import { useTrainingProgress } from "../../hooks/useTrainingProgress";
import { useClipTimer } from "../../hooks/useClipTimer";

interface Props {
  open: boolean;
  course: Course;
  theme: "light" | "dark";
  onClose: () => void;
}

/**
 * TrainingWindow component provides an immersive, video-like training experience
 * with sequential lesson unlocking and text-to-speech narration.
 * 
 * Key features:
 * - Sequential unlock: Lessons unlock only after completing previous ones
 * - Progress tracking: Visual scrubber shows completion per lesson
 * - TTS narration: Web Speech API narrates lesson content
 * - Knowledge checks: Quiz gates prevent advancement until passed
 * - Keyboard shortcuts: Space/K to play/pause, Left arrow for previous lesson
 * 
 * Business rules:
 * - First lesson is always unlocked
 * - Completing a lesson unlocks the next
 * - Lessons with quizzes gate progress until quiz is passed
 * - Users cannot skip ahead (enforced via UI disabling)
 * - Progress resets each time the window opens
 */
export function TrainingWindow({ open, course, theme, onClose }: Props) {
  const lessons: CourseLesson[] = useMemo(
    () => course.sections.flatMap((s) => s.lessons),
    [course],
  );

  // Use custom hooks for cleaner state management
  const progress = useTrainingProgress(lessons, lessons[0]?.id ?? "");
  const timer = useClipTimer(progress.activeLesson);
  
  const [outlineCollapsed, setOutlineCollapsed] = useState(false);
  const [zoom, setZoom] = useState<{ src: string; caption: string } | null>(null);
  const [isPlaying, setIsPlaying] = useState(false);
  const [quizGate, setQuizGate] = useState(false);

  // Refs to avoid stale closures in async callbacks
  const isPlayingRef = useRef(isPlaying);
  const quizGateRef = useRef(quizGate);

  useEffect(() => {
    isPlayingRef.current = isPlaying;
  }, [isPlaying]);
  
  useEffect(() => {
    quizGateRef.current = quizGate;
  }, [quizGate]);

  // Reset session each time the preview opens.
  useEffect(() => {
    if (!open) return;
    progress.resetProgress();
    setOutlineCollapsed(false);
    setIsPlaying(false);
    setQuizGate(false);
    setZoom(null);
    timer.resetTimer(progress.activeLesson);
  }, [open, course.course_id]); // eslint-disable-line react-hooks/exhaustive-deps

  /**
   * Navigate to a specific lesson and reset state for the new lesson.
   */
  const goTo = useCallback(
    (lessonId: string) => {
      const success = progress.navigateToLesson(lessonId);
      if (success) {
        setQuizGate(false);
        timer.resetTimer(lessons.find((l) => l.id === lessonId) ?? null);
      }
    },
    [progress, lessons, timer],
  );

  /**
   * Advance from the current lesson to the next, marking current as complete.
   * If at the end, marks course as done.
   */
  const advanceFrom = useCallback(
    (fromId: string) => {
      progress.markComplete(fromId);
      const success = progress.goToNext();
      if (!success) {
        // Course complete
        setIsPlaying(false);
        setQuizGate(false);
        return;
      }
      setQuizGate(false);
    },
    [progress],
  );

  /**
   * Handle when speech narration ends naturally (not cancelled).
   * Shows quiz if present, otherwise completes the lesson.
   */
  const handleSpeechEnd = useCallback(() => {
    const lesson = progress.activeLesson;
    if (!lesson) return;

    // Mark timer as complete
    timer.seek(100);

    // If there's a quiz, gate further progress
    if (lesson.quiz) {
      setQuizGate(true);
      return;
    }

    // If not auto-playing, just mark complete
    if (!isPlayingRef.current) {
      progress.markComplete(lesson.id);
      return;
    }
    
    // Auto-advance to next lesson
    advanceFrom(lesson.id);
  }, [progress, timer, advanceFrom]);

  const speech = useLessonSpeech(open ? progress.activeLesson : null, {
    onEnd: handleSpeechEnd,
    onError: (error) => {
      console.error("Speech synthesis failed:", error);
      // Continue playback even if TTS fails
    },
  });

  // Sync timer with speech playback state
  useEffect(() => {
    if (!open) return;
    
    if (speech.status === "speaking" && !timer.isPlaying) {
      timer.play();
    } else if (speech.status === "paused" && timer.isPlaying) {
      timer.pause();
    }
  }, [open, speech.status, timer]);

  // Auto-start narration when entering a lesson while playing (and not gated).
  useEffect(() => {
    if (!open || !progress.activeLesson || !isPlaying || quizGate || progress.courseDone) return;
    const t = window.setTimeout(() => speech.play(), 40);
    return () => window.clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only re-run on lesson / play / gate changes
  }, [open, progress.activeLessonId, isPlaying, quizGate, progress.courseDone]);

  const handlePlayPause = useCallback(() => {
    if (!speech.supported) return;
    
    if (isPlaying) {
      setIsPlaying(false);
      if (speech.status === "speaking") speech.pause();
      return;
    }

    if (speech.status === "paused" && !quizGate) {
      setIsPlaying(true);
      speech.play();
      return;
    }

    // If current lesson is complete and not gated, advance to next
    if (progress.completedIds.has(progress.activeLessonId) && !quizGate) {
      const success = progress.goToNext();
      if (!success) {
        // Course complete, nothing to do
        return;
      }
      setIsPlaying(true);
      return;
    }

    setIsPlaying(true);
  }, [isPlaying, speech, quizGate, progress]);

  const handleQuizPassed = useCallback(() => {
    const lessonId = progress.activeLessonId;
    if (!lessonId) return;
    window.setTimeout(() => {
      if (isPlayingRef.current) {
        advanceFrom(lessonId);
      } else {
        progress.markComplete(lessonId);
        setQuizGate(false);
      }
    }, 650);
  }, [progress, advanceFrom]);

  const stepBack = useCallback(() => {
    const success = progress.goToPrevious();
    if (success) {
      speech.cancel();
    }
  }, [progress, speech]);

  const seekToLesson = useCallback(
    (lessonId: string) => {
      if (!progress.unlockedIds.has(lessonId)) return;
      speech.cancel();
      goTo(lessonId);
    },
    [progress.unlockedIds, speech, goTo],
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

  if (!open || !progress.activeLesson) return null;

  const completedCount = progress.completedIds.size;
  const progressPercent = lessons.length ? Math.round((completedCount / lessons.length) * 100) : 0;
  const previewUrl = `training.app/learn/${course.course_id}`;

  let statusLabel = "Ready";
  if (!speech.supported) statusLabel = "Speech not supported";
  else if (progress.courseDone) statusLabel = "Course complete";
  else if (quizGate) statusLabel = "Knowledge check";
  else if (isPlaying && speech.status === "speaking") statusLabel = "Playing";
  else if (!isPlaying || speech.status === "paused") statusLabel = "Paused";
  else if (speech.status === "error") statusLabel = "Speech error";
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
            activeLessonId={progress.activeLessonId}
            visited={progress.visited}
            collapsed={outlineCollapsed}
            progressLabel={`${completedCount} of ${lessons.length} complete`}
            progressPct={progressPercent}
            onSelect={seekToLesson}
            learnerMode
            unlockedIds={progress.unlockedIds}
            completedIds={progress.completedIds}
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
              key={progress.activeLesson.id}
              lesson={progress.activeLesson}
              traineeMode
              showQuiz={quizGate}
              onQuizPassed={handleQuizPassed}
              onZoom={(src, caption) => setZoom({ src, caption })}
            />

            {progress.courseDone && (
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
                  const done = progress.completedIds.has(lesson.id);
                  const active = lesson.id === progress.activeLessonId;
                  const unlocked = progress.unlockedIds.has(lesson.id);
                  let fill = 0;
                  if (done) fill = 1;
                  else if (active) fill = quizGate ? 1 : timer.clipProgress / 100;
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
                  disabled={progress.activeIndex <= 0}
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
                  disabled={!speech.supported || progress.courseDone}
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
                  <span className="co-vplayer__title">{progress.activeLesson.title}</span>
                </div>
                <span className="co-vplayer__pos">
                  {progress.activeIndex + 1} / {lessons.length}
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

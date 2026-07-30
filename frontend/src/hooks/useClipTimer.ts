import { useCallback, useEffect, useRef, useState } from "react";
import type { CourseLesson } from "../types/course";
import { buildLessonScript } from "./useLessonSpeech";
import { TRAINING_CONFIG } from "../config/trainingConfig";

/**
 * Estimate the duration of a lesson based on its content length.
 * Uses configured characters-per-second rate for narration.
 */
function estimateDurationMs(lesson: CourseLesson): number {
  const chars = buildLessonScript(lesson).length;
  const config = TRAINING_CONFIG;
  
  const estimatedMs = (chars / config.speech.charsPerSecond) * 1000;
  
  // Clamp to a usable scrubber range
  return Math.min(
    config.duration.maxMs,
    Math.max(config.duration.minMs, estimatedMs)
  );
}

interface UseClipTimerOptions {
  /** Called when the timer reaches 100% completion */
  onComplete?: () => void;
}

/**
 * Manages the progress timer for a lesson "clip" - the visual scrubber
 * that shows how much of the lesson has played.
 * 
 * This hook handles:
 * - Progress tracking (0-100%)
 * - Play/pause state
 * - Automatic timer updates
 * - Integration with lesson duration
 * 
 * The timer runs independently of speech synthesis to ensure consistent
 * progress even if TTS is unavailable or slower than expected.
 */
export function useClipTimer(
  activeLesson: CourseLesson | null,
  options: UseClipTimerOptions = {}
) {
  const [isPlaying, setIsPlaying] = useState(false);
  const [clipProgress, setClipProgress] = useState(0);
  
  // Use refs to avoid stale closures in the interval callback
  const isPlayingRef = useRef(isPlaying);
  const clipElapsedRef = useRef(0);
  const clipStartedAtRef = useRef<number | null>(null);
  const clipDurationRef = useRef(TRAINING_CONFIG.duration.minMs);
  const onCompleteRef = useRef(options.onComplete);

  useEffect(() => {
    isPlayingRef.current = isPlaying;
  }, [isPlaying]);

  useEffect(() => {
    onCompleteRef.current = options.onComplete;
  }, [options.onComplete]);

  /**
   * Reset the timer for a new lesson.
   */
  const resetTimer = useCallback((lesson: CourseLesson | null) => {
    clipElapsedRef.current = 0;
    clipStartedAtRef.current = null;
    clipDurationRef.current = lesson
      ? estimateDurationMs(lesson)
      : TRAINING_CONFIG.duration.minMs;
    setClipProgress(0);
    setIsPlaying(false);
  }, []);

  /**
   * Start or resume the timer.
   */
  const play = useCallback(() => {
    if (!clipStartedAtRef.current) {
      clipStartedAtRef.current = Date.now() - clipElapsedRef.current;
    }
    setIsPlaying(true);
  }, []);

  /**
   * Pause the timer.
   */
  const pause = useCallback(() => {
    setIsPlaying(false);
  }, []);

  /**
   * Toggle play/pause state.
   */
  const toggle = useCallback(() => {
    if (isPlaying) {
      pause();
    } else {
      play();
    }
  }, [isPlaying, play, pause]);

  /**
   * Seek to a specific progress percentage (0-100).
   */
  const seek = useCallback((progressPercent: number) => {
    const clamped = Math.max(0, Math.min(100, progressPercent));
    const newElapsed = (clamped / 100) * clipDurationRef.current;
    
    clipElapsedRef.current = newElapsed;
    clipStartedAtRef.current = Date.now() - newElapsed;
    setClipProgress(clamped);
  }, []);

  // Reset timer when lesson changes
  useEffect(() => {
    resetTimer(activeLesson);
  }, [activeLesson?.id, resetTimer, activeLesson]);

  // Timer interval for progress updates
  useEffect(() => {
    if (!isPlaying) return;

    const interval = setInterval(() => {
      const now = Date.now();
      const started = clipStartedAtRef.current;
      
      if (!started) return;

      const elapsed = now - started;
      clipElapsedRef.current = elapsed;

      const duration = clipDurationRef.current;
      const progress = Math.min(100, (elapsed / duration) * 100);
      
      setClipProgress(progress);

      // Auto-complete when reaching 100%
      if (progress >= 100) {
        setIsPlaying(false);
        onCompleteRef.current?.();
      }
    }, TRAINING_CONFIG.progress.updateIntervalMs);

    return () => clearInterval(interval);
  }, [isPlaying]);

  return {
    isPlaying,
    clipProgress,
    clipDuration: clipDurationRef.current,
    play,
    pause,
    toggle,
    seek,
    resetTimer,
  };
}

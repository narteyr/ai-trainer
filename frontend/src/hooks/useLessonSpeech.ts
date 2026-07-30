import { useCallback, useEffect, useRef, useState } from "react";
import type { CourseLesson } from "../types/course";
import { TRAINING_CONFIG } from "../config/trainingConfig";

export type SpeechStatus = "idle" | "speaking" | "paused" | "unsupported" | "error";

/**
 * Build a narration script from a lesson's content.
 * Concatenates title, summary, points, and callout with sentence delimiters.
 * 
 * @param lesson - The lesson to build a script from
 * @returns A single string suitable for text-to-speech narration
 */
export function buildLessonScript(lesson: CourseLesson): string {
  const parts: string[] = [];
  if (lesson.title) parts.push(lesson.title);
  if (lesson.summary) parts.push(lesson.summary);
  for (const point of lesson.points) {
    if (point.trim()) parts.push(point.trim());
  }
  if (lesson.callout) parts.push(lesson.callout);
  // Join with ". " to create natural pauses between content sections
  return parts.join(". ").replace(/\s+/g, " ").trim();
}

/**
 * Select the best available voice for narration.
 * Priority order:
 * 1. High-quality US English voices (Google, Microsoft Natural, Samantha)
 * 2. Any English voice
 * 3. First available voice as fallback
 * 
 * Note: Voice availability varies by browser and OS. Chrome and Safari
 * typically have the most voices available.
 */
function pickVoice(): SpeechSynthesisVoice | null {
  const voices = window.speechSynthesis.getVoices();
  if (!voices.length) return null;
  return (
    voices.find((v) => /en[-_]US/i.test(v.lang) && /Google|Samantha|Microsoft|Natural/i.test(v.name)) ||
    voices.find((v) => /^en/i.test(v.lang)) ||
    voices[0] ||
    null
  );
}

interface Options {
  /** Fires when an utterance finishes normally (not cancel/lesson-switch). */
  onEnd?: () => void;
  
  /** Fires when a speech synthesis error occurs. */
  onError?: (error: SpeechSynthesisErrorEvent) => void;
}

/**
 * Hook for managing Web Speech API narration of lesson content.
 * 
 * Features:
 * - Automatic voice selection (prioritizes high-quality English voices)
 * - Play/pause/cancel controls
 * - Status tracking (idle, speaking, paused, error, unsupported)
 * - Automatic cleanup on lesson changes
 * - Configurable speech rate and pitch
 * 
 * Browser support:
 * - Chrome/Edge: Full support with multiple voices
 * - Safari: Full support with system voices
 * - Firefox: Limited voice selection
 * - IE/Old browsers: Returns "unsupported" status
 * 
 * @param lesson - The lesson to narrate
 * @param options - Callbacks for end and error events
 */
export function useLessonSpeech(lesson: CourseLesson | null, options: Options = {}) {
  const supported = typeof window !== "undefined" && "speechSynthesis" in window;
  const [status, setStatus] = useState<SpeechStatus>(supported ? "idle" : "unsupported");
  const [lastError, setLastError] = useState<string | null>(null);
  
  const utteranceRef = useRef<SpeechSynthesisUtterance | null>(null);
  const lessonIdRef = useRef<string | null>(null);
  const onEndRef = useRef(options.onEnd);
  const onErrorRef = useRef(options.onError);
  const intentionalCancel = useRef(false);

  useEffect(() => {
    onEndRef.current = options.onEnd;
  }, [options.onEnd]);

  useEffect(() => {
    onErrorRef.current = options.onError;
  }, [options.onError]);

  const cancel = useCallback(() => {
    if (!supported) return;
    intentionalCancel.current = true;
    window.speechSynthesis.cancel();
    utteranceRef.current = null;
    setStatus("idle");
    // Clear the cancel flag after the sync error/end events flush.
    queueMicrotask(() => {
      intentionalCancel.current = false;
    });
  }, [supported]);

  // Stop when the lesson changes.
  useEffect(() => {
    if (lessonIdRef.current && lesson && lesson.id !== lessonIdRef.current) {
      cancel();
    }
    lessonIdRef.current = lesson?.id ?? null;
  }, [lesson?.id, cancel, lesson]);

  useEffect(() => () => cancel(), [cancel]);

  useEffect(() => {
    if (!supported) return;
    const warm = () => window.speechSynthesis.getVoices();
    warm();
    window.speechSynthesis.addEventListener("voiceschanged", warm);
    return () => window.speechSynthesis.removeEventListener("voiceschanged", warm);
  }, [supported]);

  const play = useCallback(() => {
    if (!supported || !lesson) return;
    
    setLastError(null);
    
    const text = buildLessonScript(lesson);
    if (!text) {
      setStatus("idle");
      onEndRef.current?.();
      return;
    }

    if (status === "paused" && utteranceRef.current) {
      window.speechSynthesis.resume();
      setStatus("speaking");
      return;
    }

    intentionalCancel.current = true;
    window.speechSynthesis.cancel();
    intentionalCancel.current = false;

    const utter = new SpeechSynthesisUtterance(text);
    const voice = pickVoice();
    if (voice) utter.voice = voice;
    
    // Use configured rate and pitch from training config
    const config = TRAINING_CONFIG.speech;
    utter.rate = config.rate;
    utter.pitch = config.pitch;
    
    utter.onstart = () => setStatus("speaking");
    utter.onend = () => {
      utteranceRef.current = null;
      setStatus("idle");
      if (!intentionalCancel.current) onEndRef.current?.();
    };
    utter.onerror = (event) => {
      if (intentionalCancel.current) return;
      
      const errorMsg = event.error || "Unknown speech synthesis error";
      console.error("Speech synthesis error:", errorMsg, event);
      setLastError(errorMsg);
      setStatus("error");
      utteranceRef.current = null;
      
      // Notify via callback if provided
      onErrorRef.current?.(event);
    };
    utter.onpause = () => setStatus("paused");
    utter.onresume = () => setStatus("speaking");

    utteranceRef.current = utter;
    
    try {
      window.speechSynthesis.speak(utter);
    } catch (err) {
      const errorMsg = err instanceof Error ? err.message : "Failed to start speech";
      console.error("Failed to start speech synthesis:", err);
      setLastError(errorMsg);
      setStatus("error");
    }
  }, [supported, lesson, status]);

  const pause = useCallback(() => {
    if (!supported) return;
    if (window.speechSynthesis.speaking && !window.speechSynthesis.paused) {
      window.speechSynthesis.pause();
      setStatus("paused");
    }
  }, [supported]);

  return {
    status,
    supported,
    lastError,
    play,
    pause,
    cancel,
    hasScript: Boolean(lesson && buildLessonScript(lesson)),
  };
}

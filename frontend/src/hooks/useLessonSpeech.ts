import { useCallback, useEffect, useRef, useState } from "react";
import type { CourseLesson } from "../types/course";

export type SpeechStatus = "idle" | "speaking" | "paused" | "unsupported";

export function buildLessonScript(lesson: CourseLesson): string {
  const parts: string[] = [];
  if (lesson.title) parts.push(lesson.title);
  if (lesson.summary) parts.push(lesson.summary);
  for (const point of lesson.points) {
    if (point.trim()) parts.push(point.trim());
  }
  if (lesson.callout) parts.push(lesson.callout);
  return parts.join(". ").replace(/\s+/g, " ").trim();
}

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
}

export function useLessonSpeech(lesson: CourseLesson | null, options: Options = {}) {
  const supported = typeof window !== "undefined" && "speechSynthesis" in window;
  const [status, setStatus] = useState<SpeechStatus>(supported ? "idle" : "unsupported");
  const utteranceRef = useRef<SpeechSynthesisUtterance | null>(null);
  const lessonIdRef = useRef<string | null>(null);
  const onEndRef = useRef(options.onEnd);
  const intentionalCancel = useRef(false);

  useEffect(() => {
    onEndRef.current = options.onEnd;
  }, [options.onEnd]);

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
    utter.rate = 1;
    utter.pitch = 1;
    utter.onstart = () => setStatus("speaking");
    utter.onend = () => {
      utteranceRef.current = null;
      setStatus("idle");
      if (!intentionalCancel.current) onEndRef.current?.();
    };
    utter.onerror = () => {
      utteranceRef.current = null;
      setStatus("idle");
    };
    utteranceRef.current = utter;
    window.speechSynthesis.speak(utter);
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
    play,
    pause,
    cancel,
    hasScript: Boolean(lesson && buildLessonScript(lesson)),
  };
}

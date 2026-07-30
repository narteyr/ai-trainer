import { useCallback, useMemo, useState } from "react";
import type { CourseLesson } from "../types/course";

/**
 * Manages training progress state including visited lessons, completed lessons,
 * and sequential unlock logic.
 * 
 * Sequential unlock algorithm:
 * - The first lesson is always unlocked
 * - A lesson becomes unlocked when the previous lesson is completed
 * - Completion requires:
 *   1. Watching the full lesson (progress bar reaches end)
 *   2. Passing any knowledge check/quiz if present
 * - Users cannot skip ahead; they must complete lessons in order
 * 
 * @param lessons - Flat array of all lessons in the course
 * @param initialLessonId - ID of the first lesson to activate
 */
export function useTrainingProgress(lessons: CourseLesson[], initialLessonId: string) {
  const [activeLessonId, setActiveLessonId] = useState(initialLessonId);
  const [visited, setVisited] = useState<Set<string>>(
    () => new Set(initialLessonId ? [initialLessonId] : [])
  );
  const [completedIds, setCompletedIds] = useState<Set<string>>(() => new Set());
  const [courseDone, setCourseDone] = useState(false);

  /**
   * Calculate which lessons are unlocked based on completion state.
   * Uses sequential unlock: each lesson unlocks only after completing the previous one.
   */
  const unlockedIds = useMemo(() => {
    const ids = new Set<string>();
    if (!lessons.length) return ids;
    
    // First lesson is always unlocked
    ids.add(lessons[0].id);
    
    // Unlock subsequent lessons only if previous one is completed
    for (let i = 1; i < lessons.length; i++) {
      if (completedIds.has(lessons[i - 1].id)) {
        ids.add(lessons[i].id);
      } else {
        break; // Stop at first locked lesson
      }
    }
    
    return ids;
  }, [lessons, completedIds]);

  /**
   * Mark a lesson as completed. This may unlock the next lesson.
   * If all lessons are completed, marks the course as done.
   */
  const markComplete = useCallback((lessonId: string) => {
    setCompletedIds((prev) => {
      if (prev.has(lessonId)) return prev;
      const next = new Set(prev);
      next.add(lessonId);
      
      // Check if course is complete
      if (next.size === lessons.length) {
        setCourseDone(true);
      }
      
      return next;
    });
  }, [lessons.length]);

  /**
   * Navigate to a lesson (only if it's unlocked).
   * Also marks the lesson as visited.
   */
  const navigateToLesson = useCallback((lessonId: string) => {
    if (!unlockedIds.has(lessonId)) {
      console.warn(`Lesson ${lessonId} is locked`);
      return false;
    }
    
    setActiveLessonId(lessonId);
    setVisited((prev) => {
      if (prev.has(lessonId)) return prev;
      const next = new Set(prev);
      next.add(lessonId);
      return next;
    });
    
    return true;
  }, [unlockedIds]);

  /**
   * Navigate to the next lesson in sequence (if available and unlocked).
   */
  const goToNext = useCallback(() => {
    const currentIndex = lessons.findIndex((l) => l.id === activeLessonId);
    if (currentIndex < 0 || currentIndex >= lessons.length - 1) {
      return false;
    }
    
    const nextLesson = lessons[currentIndex + 1];
    return navigateToLesson(nextLesson.id);
  }, [lessons, activeLessonId, navigateToLesson]);

  /**
   * Navigate to the previous lesson in sequence (if available).
   */
  const goToPrevious = useCallback(() => {
    const currentIndex = lessons.findIndex((l) => l.id === activeLessonId);
    if (currentIndex <= 0) {
      return false;
    }
    
    const prevLesson = lessons[currentIndex - 1];
    return navigateToLesson(prevLesson.id);
  }, [lessons, activeLessonId, navigateToLesson]);

  /**
   * Reset all progress (useful when reopening the training window).
   */
  const resetProgress = useCallback(() => {
    const first = lessons[0];
    if (first) {
      setActiveLessonId(first.id);
      setVisited(new Set([first.id]));
    }
    setCompletedIds(new Set());
    setCourseDone(false);
  }, [lessons]);

  const activeIndex = lessons.findIndex((l) => l.id === activeLessonId);
  const activeLesson = activeIndex >= 0 ? lessons[activeIndex] : null;

  return {
    // State
    activeLessonId,
    activeLesson,
    activeIndex,
    visited,
    completedIds,
    unlockedIds,
    courseDone,
    
    // Actions
    setActiveLessonId,
    markComplete,
    navigateToLesson,
    goToNext,
    goToPrevious,
    resetProgress,
  };
}

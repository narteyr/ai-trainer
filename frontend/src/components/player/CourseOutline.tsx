import { Link } from "react-router-dom";
import type { Course } from "../../types/course";

interface Props {
  course: Course;
  activeLessonId: string;
  visited: Set<string>;
  collapsed: boolean;
  progressLabel: string;
  progressPct: number;
  onSelect: (lessonId: string) => void;
  /** Hide authoring home link — used in trainee preview. */
  learnerMode?: boolean;
  /** When set, lessons not in the set are locked (not clickable). */
  unlockedIds?: Set<string>;
  /** Lessons the trainee has fully finished (narration + quiz). */
  completedIds?: Set<string>;
}

export function CourseOutline({
  course,
  activeLessonId,
  visited,
  collapsed,
  progressLabel,
  progressPct,
  onSelect,
  learnerMode = false,
  unlockedIds,
  completedIds,
}: Props) {
  return (
    <aside className={`co-outline ${collapsed ? "co-outline--collapsed" : ""}`}>
      <header className="co-outline__brand">
        {learnerMode ? (
          <span className="co-outline__home co-outline__home--static" aria-hidden>
            ⌂
          </span>
        ) : (
          <Link to="/" className="co-outline__home" title="Back to upload — start a new project" aria-label="Home">
            ⌂
          </Link>
        )}
        <div className="co-outline__course">
          <span className="co-outline__course-title">{course.title}</span>
          <span className="co-outline__course-meta">{course.version}</span>
        </div>
      </header>

      <nav className="co-outline__nav" aria-label="Course outline">
        {course.sections.map((section, si) => (
          <div className="co-outline__section" key={section.id}>
            <div className="co-outline__section-title">
              <span className="co-outline__section-num">{String(si + 1).padStart(2, "0")}</span>
              {section.title}
            </div>
            <ul>
              {section.lessons.map((lesson) => {
                const isActive = lesson.id === activeLessonId;
                const isVisited = visited.has(lesson.id);
                const isUnlocked = !unlockedIds || unlockedIds.has(lesson.id);
                const isCompleted = completedIds?.has(lesson.id) ?? false;
                const locked = !isUnlocked;
                return (
                  <li key={lesson.id}>
                    <button
                      type="button"
                      className={[
                        "co-outline__lesson",
                        isActive ? "is-active" : "",
                        isVisited && !isActive ? "is-visited" : "",
                        isCompleted ? "is-completed" : "",
                        locked ? "is-locked" : "",
                      ].join(" ")}
                      onClick={() => {
                        if (!locked) onSelect(lesson.id);
                      }}
                      disabled={locked}
                      aria-disabled={locked}
                      title={locked ? "Complete the previous lesson to unlock" : lesson.title}
                    >
                      {isCompleted ? (
                        <span className="co-outline__tick" aria-hidden>
                          <svg viewBox="0 0 16 16" width="12" height="12" fill="none" aria-hidden>
                            <path
                              d="M3.5 8.2 6.4 11l6.1-6.4"
                              stroke="currentColor"
                              strokeWidth="2"
                              strokeLinecap="round"
                              strokeLinejoin="round"
                            />
                          </svg>
                        </span>
                      ) : (
                        <span className="co-outline__dot" aria-hidden />
                      )}
                      <span className="co-outline__lesson-title">{lesson.title}</span>
                      {locked && <span className="co-outline__lock" aria-hidden />}
                    </button>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </nav>

      <footer className="co-outline__footer">
        <div className="co-outline__progress-track">
          <div className="co-outline__progress-fill" style={{ width: `${progressPct}%` }} />
        </div>
        <span className="co-outline__progress-label">{progressLabel}</span>
      </footer>
    </aside>
  );
}

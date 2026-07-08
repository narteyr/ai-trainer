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
}

export function CourseOutline({
  course,
  activeLessonId,
  visited,
  collapsed,
  progressLabel,
  progressPct,
  onSelect,
}: Props) {
  return (
    <aside className={`co-outline ${collapsed ? "co-outline--collapsed" : ""}`}>
      <header className="co-outline__brand">
        <Link to="/" className="co-outline__home" title="Back to upload — start a new project" aria-label="Home">
          ⌂
        </Link>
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
                return (
                  <li key={lesson.id}>
                    <button
                      type="button"
                      className={[
                        "co-outline__lesson",
                        isActive ? "is-active" : "",
                        isVisited && !isActive ? "is-visited" : "",
                      ].join(" ")}
                      onClick={() => onSelect(lesson.id)}
                    >
                      <span className="co-outline__dot" aria-hidden />
                      <span className="co-outline__lesson-title">{lesson.title}</span>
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

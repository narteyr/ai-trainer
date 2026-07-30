import { useCallback, useEffect, useState, type ReactNode } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { listCourses, type CourseSummary } from "../../api/courseApi";
import {
  getActiveJobs,
  refreshActiveJobs,
  removeActiveJob,
  type ActiveJob,
} from "../../hooks/useActiveJobs";
import { getStudioSettings } from "../../hooks/useStudioSettings";

interface Props {
  children: ReactNode;
}

function formatRelative(iso: string) {
  if (!iso) return "";
  const d = new Date(iso);
  const diff = Date.now() - d.getTime();
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const hours = Math.floor(mins / 60);
  if (hours < 48) return `${hours}h ago`;
  return d.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

function statusLabel(status: string) {
  if (status === "failed") return "Failed";
  if (status === "queued") return "Queued";
  return "Generating";
}

export function StudioShell({ children }: Props) {
  const navigate = useNavigate();
  const location = useLocation();
  const [theme, setTheme] = useState(() => getStudioSettings().theme);
  const [courses, setCourses] = useState<CourseSummary[]>([]);
  const [jobs, setJobs] = useState<ActiveJob[]>(() => getActiveJobs());
  const [collapsed, setCollapsed] = useState(false);

  const reloadCourses = useCallback(() => {
    listCourses().then(setCourses).catch(() => setCourses([]));
  }, []);

  const reloadJobs = useCallback(() => {
    setJobs(getActiveJobs());
  }, []);

  useEffect(() => {
    setTheme(getStudioSettings().theme);
    reloadCourses();
    reloadJobs();
    refreshActiveJobs().then(setJobs).catch(() => reloadJobs());

    const onJobs = () => reloadJobs();
    const onSettings = () => setTheme(getStudioSettings().theme);
    const onFocus = () => {
      reloadCourses();
      refreshActiveJobs().then(setJobs).catch(() => reloadJobs());
    };

    window.addEventListener("ai-trainer-active-jobs", onJobs);
    window.addEventListener("ai-trainer-settings", onSettings);
    window.addEventListener("focus", onFocus);
    const poll = window.setInterval(() => {
      const before = getActiveJobs().length;
      refreshActiveJobs()
        .then((next) => {
          setJobs(next);
          if (next.length < before) reloadCourses();
        })
        .catch(() => undefined);
    }, 4000);

    return () => {
      window.removeEventListener("ai-trainer-active-jobs", onJobs);
      window.removeEventListener("ai-trainer-settings", onSettings);
      window.removeEventListener("focus", onFocus);
      window.clearInterval(poll);
    };
  }, [reloadCourses, reloadJobs]);

  // Refresh course list when returning from a completed job route
  useEffect(() => {
    if (location.pathname === "/" || location.pathname === "/settings") {
      reloadCourses();
    }
  }, [location.pathname, reloadCourses]);

  const onCreate = location.pathname === "/";
  const onSettings = location.pathname === "/settings";

  return (
    <div className={`co-shell co-studio ${collapsed ? "co-studio--collapsed" : ""}`} data-theme={theme}>
      <aside className="co-studio__rail" aria-label="Studio navigation">
        <div className="co-studio__rail-top">
          <Link to="/" className="co-studio__brand" title="AI Trainer">
            <span className="co-home__brand-dot" aria-hidden />
            {!collapsed && <span>AI Trainer</span>}
          </Link>
          <button
            type="button"
            className="co-studio__collapse"
            onClick={() => setCollapsed((c) => !c)}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            title={collapsed ? "Expand" : "Collapse"}
          >
            {collapsed ? "»" : "«"}
          </button>
        </div>

        <nav className="co-studio__nav">
          <Link
            to="/"
            className={`co-studio__nav-item ${onCreate ? "co-studio__nav-item--active" : ""}`}
          >
            <span className="co-studio__nav-icon" aria-hidden>+</span>
            {!collapsed && <span>New course</span>}
          </Link>
        </nav>

        {!collapsed && jobs.length > 0 && (
          <section className="co-studio__section">
            <div className="co-studio__section-label">In progress</div>
            <ul className="co-studio__list">
              {jobs.map((job) => (
                <li key={job.jobId}>
                  <button
                    type="button"
                    className={`co-studio__list-item ${
                      location.pathname === `/job/${job.jobId}` ? "co-studio__list-item--active" : ""
                    } ${job.status === "failed" ? "co-studio__list-item--failed" : ""}`}
                    onClick={() => navigate(`/job/${job.jobId}`)}
                    title={job.title}
                  >
                    <span className="co-studio__list-title">{job.title}</span>
                    <span className="co-studio__list-meta">
                      {statusLabel(String(job.status))}
                      {job.status !== "failed" && job.progress > 0 ? ` · ${Math.round(job.progress)}%` : ""}
                    </span>
                  </button>
                  {job.status === "failed" && (
                    <button
                      type="button"
                      className="co-studio__dismiss"
                      aria-label="Dismiss failed job"
                      onClick={() => {
                        removeActiveJob(job.jobId);
                        setJobs(getActiveJobs());
                      }}
                    >
                      ×
                    </button>
                  )}
                </li>
              ))}
            </ul>
          </section>
        )}

        {!collapsed && (
          <section className="co-studio__section co-studio__section--grow">
            <div className="co-studio__section-label">
              Courses {courses.length > 0 && <span className="co-dim">· {courses.length}</span>}
            </div>
            {courses.length === 0 ? (
              <p className="co-studio__empty">No courses yet. Create one to get started.</p>
            ) : (
              <ul className="co-studio__list">
                {courses.map((c) => (
                  <li key={c.course_id}>
                    <button
                      type="button"
                      className={`co-studio__list-item ${
                        location.pathname === `/course/${c.course_id}`
                          ? "co-studio__list-item--active"
                          : ""
                      }`}
                      onClick={() => navigate(`/course/${c.course_id}`)}
                      title={c.title}
                    >
                      <span className="co-studio__list-title">{c.title}</span>
                      <span className="co-studio__list-meta">
                        {c.lessons} lessons · {formatRelative(c.updated_at)}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>
        )}

        <div className="co-studio__rail-foot">
          <Link
            to="/settings"
            className={`co-studio__nav-item ${onSettings ? "co-studio__nav-item--active" : ""}`}
          >
            <span className="co-studio__nav-icon" aria-hidden>⚙</span>
            {!collapsed && <span>Settings</span>}
          </Link>
        </div>
      </aside>

      <div className="co-studio__main">{children}</div>
    </div>
  );
}

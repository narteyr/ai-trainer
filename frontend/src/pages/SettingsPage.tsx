import { useEffect, useState } from "react";
import { getConfig } from "../api/trainingApi";
import type { GenerationConfig } from "../types/training";
import {
  getStudioSettings,
  saveStudioSettings,
  type StudioDefaults,
  type StudioSettings,
} from "../hooks/useStudioSettings";
import "../course.css";

const OUTPUT_OPTIONS = [
  { id: "pptx", label: "PowerPoint deck" },
  { id: "speaker_notes", label: "Speaker notes" },
  { id: "quiz", label: "Knowledge check" },
];

export function SettingsPage() {
  const [settings, setSettings] = useState<StudioSettings>(() => getStudioSettings());
  const [config, setConfig] = useState<GenerationConfig | null>(null);
  const [savedFlash, setSavedFlash] = useState(false);

  useEffect(() => {
    getConfig().then(setConfig).catch(() => setConfig(null));
  }, []);

  function patchDefaults(patch: Partial<StudioDefaults>) {
    setSettings((s) => ({
      ...s,
      defaults: {
        ...s.defaults,
        ...patch,
        pageRange: { ...s.defaults.pageRange, ...(patch.pageRange ?? {}) },
        outputs: patch.outputs ? [...patch.outputs] : s.defaults.outputs,
      },
    }));
  }

  function toggleOutput(id: string) {
    const has = settings.defaults.outputs.includes(id);
    patchDefaults({
      outputs: has
        ? settings.defaults.outputs.filter((o) => o !== id)
        : [...settings.defaults.outputs, id],
    });
  }

  function handleSave() {
    saveStudioSettings(settings);
    setSavedFlash(true);
    window.setTimeout(() => setSavedFlash(false), 1600);
  }

  function setTheme(theme: "light" | "dark") {
    const next = { ...settings, theme };
    setSettings(next);
    saveStudioSettings(next);
  }

  return (
      <div className="co-studio__page co-studio__page--settings">
        <header className="co-studio__page-head">
          <h1>Settings</h1>
          <p>Appearance, generation defaults, and model connection status.</p>
        </header>

        <section className="co-studio__settings-card">
          <h2>Appearance</h2>
          <div className="co-studio__theme-row">
            <button
              type="button"
              className={`co-studio__theme-btn ${settings.theme === "light" ? "is-active" : ""}`}
              onClick={() => setTheme("light")}
            >
              Light
            </button>
            <button
              type="button"
              className={`co-studio__theme-btn ${settings.theme === "dark" ? "is-active" : ""}`}
              onClick={() => setTheme("dark")}
            >
              Dark
            </button>
          </div>
        </section>

        <section className="co-studio__settings-card">
          <h2>Generation defaults</h2>
          <p className="co-studio__card-lead">
            Used when you create a new course. Override per run in Advanced on the create page.
          </p>
          <div className="form">
            <label className="field">
              <span>Default audience</span>
              <input
                type="text"
                value={settings.defaults.audience}
                onChange={(e) => patchDefaults({ audience: e.target.value })}
              />
            </label>
            <label className="field">
              <span>Default training goal</span>
              <textarea
                rows={3}
                value={settings.defaults.trainingGoal}
                onChange={(e) => patchDefaults({ trainingGoal: e.target.value })}
              />
            </label>
            <div className="field">
              <span>Default outputs</span>
              <div className="checkbox-row">
                {OUTPUT_OPTIONS.map((opt) => (
                  <label key={opt.id} className="checkbox">
                    <input
                      type="checkbox"
                      checked={settings.defaults.outputs.includes(opt.id)}
                      onChange={() => toggleOutput(opt.id)}
                    />
                    {opt.label}
                  </label>
                ))}
              </div>
            </div>
          </div>
          <div className="co-studio__settings-actions">
            <button type="button" className="co-btn" onClick={handleSave}>
              {savedFlash ? "Saved" : "Save defaults"}
            </button>
          </div>
        </section>

        <section className="co-studio__settings-card">
          <h2>Connection</h2>
          <p className="co-studio__card-lead">
            Read-only status from the backend. API keys and model routing still live in{" "}
            <code>backend/.env</code>.
          </p>
          {config ? (
            <dl className="co-studio__kv">
              <div>
                <dt>Mode</dt>
                <dd>{config.mock_mode ? "Mock (no live model)" : "Live"}</dd>
              </div>
              <div>
                <dt>API style</dt>
                <dd>{config.api_style}</dd>
              </div>
              <div>
                <dt>Model</dt>
                <dd>{config.model_name ?? "—"}</dd>
              </div>
              <div>
                <dt>Vision</dt>
                <dd>{config.vision_enabled ? "Enabled" : "Disabled"}</dd>
              </div>
            </dl>
          ) : (
            <p className="co-dim">Could not load generation config. Is the backend running?</p>
          )}
        </section>
      </div>
  );
}

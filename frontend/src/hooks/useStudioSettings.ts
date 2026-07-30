const STORAGE_KEY = "ai-trainer-studio-settings";

export interface StudioDefaults {
  audience: string;
  trainingGoal: string;
  outputs: string[];
  usePageRange: boolean;
  pageRange: { start: number; end: number };
}

export interface StudioSettings {
  theme: "light" | "dark";
  defaults: StudioDefaults;
}

function preferredTheme(): "light" | "dark" {
  try {
    const saved = localStorage.getItem("co-theme");
    if (saved === "light" || saved === "dark") return saved;
  } catch {
    /* ignore */
  }
  return typeof window !== "undefined" &&
    window.matchMedia?.("(prefers-color-scheme: dark)").matches
    ? "dark"
    : "light";
}

export const DEFAULT_STUDIO_DEFAULTS: StudioDefaults = {
  audience: "Contract Center key users",
  trainingGoal: "Teach users how to configure GTP contracts",
  outputs: ["pptx", "speaker_notes", "quiz"],
  usePageRange: false,
  pageRange: { start: 1, end: 10 },
};

function load(): StudioSettings {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) {
      return { theme: preferredTheme(), defaults: { ...DEFAULT_STUDIO_DEFAULTS, pageRange: { ...DEFAULT_STUDIO_DEFAULTS.pageRange }, outputs: [...DEFAULT_STUDIO_DEFAULTS.outputs] } };
    }
    const parsed = JSON.parse(raw) as Partial<StudioSettings>;
    return {
      theme: parsed.theme === "dark" || parsed.theme === "light" ? parsed.theme : preferredTheme(),
      defaults: {
        ...DEFAULT_STUDIO_DEFAULTS,
        ...(parsed.defaults ?? {}),
        pageRange: {
          ...DEFAULT_STUDIO_DEFAULTS.pageRange,
          ...(parsed.defaults?.pageRange ?? {}),
        },
        outputs: parsed.defaults?.outputs?.length
          ? [...parsed.defaults.outputs]
          : [...DEFAULT_STUDIO_DEFAULTS.outputs],
      },
    };
  } catch {
    return {
      theme: preferredTheme(),
      defaults: {
        ...DEFAULT_STUDIO_DEFAULTS,
        pageRange: { ...DEFAULT_STUDIO_DEFAULTS.pageRange },
        outputs: [...DEFAULT_STUDIO_DEFAULTS.outputs],
      },
    };
  }
}

function persist(settings: StudioSettings): void {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(settings));
  localStorage.setItem("co-theme", settings.theme);
}

export function getStudioSettings(): StudioSettings {
  return load();
}

export function saveStudioSettings(settings: StudioSettings): void {
  persist(settings);
  window.dispatchEvent(new Event("ai-trainer-settings"));
}

export function updateStudioSettings(patch: {
  theme?: "light" | "dark";
  defaults?: Partial<StudioDefaults>;
}): StudioSettings {
  const current = load();
  const merged: StudioSettings = {
    theme: patch.theme ?? current.theme,
    defaults: patch.defaults
      ? {
          ...current.defaults,
          ...patch.defaults,
          pageRange: {
            ...current.defaults.pageRange,
            ...(patch.defaults.pageRange ?? {}),
          },
          outputs: patch.defaults.outputs
            ? [...patch.defaults.outputs]
            : [...current.defaults.outputs],
        }
      : current.defaults,
  };
  persist(merged);
  window.dispatchEvent(new Event("ai-trainer-settings"));
  return merged;
}

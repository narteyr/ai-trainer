import { useRef } from "react";
import type { PageRange } from "../types/training";

export interface GenerationFormValue {
  audience: string;
  trainingGoal: string;
  outputs: string[];
  usePageRange: boolean;
  pageRange: PageRange;
  instructions: string;
}

interface Props {
  value: GenerationFormValue;
  onChange: (value: GenerationFormValue) => void;
  disabled?: boolean;
}

const OUTPUT_OPTIONS = [
  { id: "pptx", label: "PowerPoint deck" },
  { id: "speaker_notes", label: "Speaker notes" },
  { id: "quiz", label: "Knowledge check (quiz)" },
];

// Text-like files we can read directly in the browser and append as instructions.
const INSTRUCTION_ACCEPT = ".md,.markdown,.txt,.text,text/plain,text/markdown";

export function GenerationForm({ value, onChange, disabled }: Props) {
  const fileInputRef = useRef<HTMLInputElement>(null);

  function toggleOutput(id: string) {
    const has = value.outputs.includes(id);
    const outputs = has
      ? value.outputs.filter((o) => o !== id)
      : [...value.outputs, id];
    onChange({ ...value, outputs });
  }

  async function handleAttach(files: FileList | null) {
    if (!files || files.length === 0) return;
    const blocks: string[] = [];
    for (const file of Array.from(files)) {
      try {
        const text = (await file.text()).trim();
        if (text) blocks.push(`# ${file.name}\n${text}`);
      } catch {
        /* skip files we can't read as text */
      }
    }
    if (blocks.length === 0) return;
    const existing = value.instructions.trim();
    const merged = [existing, ...blocks].filter(Boolean).join("\n\n");
    onChange({ ...value, instructions: merged });
    // allow re-attaching the same file later
    if (fileInputRef.current) fileInputRef.current.value = "";
  }

  return (
    <div className="form">
      <label className="field">
        <span>Audience</span>
        <input
          type="text"
          value={value.audience}
          disabled={disabled}
          placeholder="e.g. Contract Center key users"
          onChange={(e) => onChange({ ...value, audience: e.target.value })}
        />
      </label>

      <label className="field">
        <span>Training goal</span>
        <textarea
          rows={3}
          value={value.trainingGoal}
          disabled={disabled}
          placeholder="e.g. Teach users how to configure GTP contracts"
          onChange={(e) => onChange({ ...value, trainingGoal: e.target.value })}
        />
      </label>

      <div className="field">
        <div className="field-head">
          <span>Instructions for the AI <span className="field-optional">· optional</span></span>
          <button
            type="button"
            className="attach-btn"
            disabled={disabled}
            onClick={() => fileInputRef.current?.click()}
          >
            ＋ Attach
          </button>
          <input
            ref={fileInputRef}
            type="file"
            accept={INSTRUCTION_ACCEPT}
            multiple
            hidden
            onChange={(e) => handleAttach(e.target.files)}
          />
        </div>
        <textarea
          rows={3}
          value={value.instructions}
          disabled={disabled}
          placeholder="How should the AI build this course? e.g. Structure it role-based, one module per user role. Keep lessons task-focused. Attach a skill file (.md / .txt) or type here."
          onChange={(e) => onChange({ ...value, instructions: e.target.value })}
        />
        <span className="field-hint">
          Steers course structure and writing. Attach .md/.txt files or paste text — combined and sent with the job.
        </span>
      </div>

      <div className="field">
        <span>Outputs</span>
        <div className="checkbox-row">
          {OUTPUT_OPTIONS.map((opt) => (
            <label key={opt.id} className="checkbox">
              <input
                type="checkbox"
                checked={value.outputs.includes(opt.id)}
                disabled={disabled}
                onChange={() => toggleOutput(opt.id)}
              />
              {opt.label}
            </label>
          ))}
        </div>
      </div>

      <div className="field">
        <label className="checkbox">
          <input
            type="checkbox"
            checked={value.usePageRange}
            disabled={disabled}
            onChange={(e) => onChange({ ...value, usePageRange: e.target.checked })}
          />
          Limit to a page range
        </label>
        {value.usePageRange && (
          <div className="range-row">
            <label>
              From
              <input
                type="number"
                min={1}
                value={value.pageRange.start}
                disabled={disabled}
                onChange={(e) =>
                  onChange({
                    ...value,
                    pageRange: { ...value.pageRange, start: Number(e.target.value) },
                  })
                }
              />
            </label>
            <label>
              To
              <input
                type="number"
                min={1}
                value={value.pageRange.end}
                disabled={disabled}
                onChange={(e) =>
                  onChange({
                    ...value,
                    pageRange: { ...value.pageRange, end: Number(e.target.value) },
                  })
                }
              />
            </label>
          </div>
        )}
      </div>
    </div>
  );
}

import type { PageRange } from "../types/training";

export interface GenerationFormValue {
  audience: string;
  trainingGoal: string;
  outputs: string[];
  usePageRange: boolean;
  pageRange: PageRange;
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

export function GenerationForm({ value, onChange, disabled }: Props) {
  function toggleOutput(id: string) {
    const has = value.outputs.includes(id);
    const outputs = has
      ? value.outputs.filter((o) => o !== id)
      : [...value.outputs, id];
    onChange({ ...value, outputs });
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

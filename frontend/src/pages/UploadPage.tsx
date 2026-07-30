import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { FileUploader } from "../components/FileUploader";
import { createJob, uploadDocument } from "../api/trainingApi";
import { trackActiveJob } from "../hooks/useActiveJobs";
import { getStudioSettings, type StudioDefaults } from "../hooks/useStudioSettings";
import "../course.css";

const INSTRUCTION_ACCEPT = ".md,.markdown,.txt,.text,text/plain,text/markdown";

const OUTPUT_OPTIONS = [
  { id: "pptx", label: "PowerPoint deck" },
  { id: "speaker_notes", label: "Speaker notes" },
  { id: "quiz", label: "Knowledge check" },
];

export function UploadPage() {
  const navigate = useNavigate();
  const attachRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [brief, setBrief] = useState("");
  const [advancedOpen, setAdvancedOpen] = useState(false);
  const [advanced, setAdvanced] = useState<StudioDefaults>(() => getStudioSettings().defaults);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const sync = () => setAdvanced(getStudioSettings().defaults);
    sync();
    window.addEventListener("ai-trainer-settings", sync);
    return () => window.removeEventListener("ai-trainer-settings", sync);
  }, []);

  function toggleOutput(id: string) {
    const has = advanced.outputs.includes(id);
    setAdvanced({
      ...advanced,
      outputs: has ? advanced.outputs.filter((o) => o !== id) : [...advanced.outputs, id],
    });
  }

  async function handleAttach(files: FileList | null) {
    if (!files || files.length === 0) return;
    const blocks: string[] = [];
    for (const f of Array.from(files)) {
      try {
        const text = (await f.text()).trim();
        if (text) blocks.push(`# ${f.name}\n${text}`);
      } catch {
        /* skip */
      }
    }
    if (blocks.length === 0) return;
    setBrief((prev) => [prev.trim(), ...blocks].filter(Boolean).join("\n\n"));
    if (attachRef.current) attachRef.current.value = "";
  }

  async function handleGenerate() {
    if (!file) {
      setError("Drop a source document first.");
      return;
    }
    if (advanced.outputs.length === 0) {
      setError("Select at least one output in Advanced.");
      setAdvancedOpen(true);
      return;
    }
    setError(null);
    setBusy(true);
    try {
      const uploaded = await uploadDocument(file);
      const job = await createJob({
        document_id: uploaded.document_id,
        audience: advanced.audience.trim() || "Learners",
        training_goal: advanced.trainingGoal.trim() || "Build a practical training course",
        outputs: advanced.outputs,
        page_range: advanced.usePageRange ? advanced.pageRange : null,
        instructions: brief.trim() || undefined,
      });
      trackActiveJob({
        jobId: job.job_id,
        title: file.name.replace(/\.[^.]+$/, "") || "New course",
        status: job.status,
      });
      navigate(`/job/${job.job_id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong.");
      setBusy(false);
    }
  }

  return (
      <div className="co-studio__page">
        <header className="co-studio__page-head">
          <h1>Create a course</h1>
          <p>Upload a source deck or PDF, describe what learners need, and generate.</p>
        </header>

        <section className="co-studio__composer">
          <div className="co-studio__drop">
            <FileUploader onFileSelected={setFile} selectedFile={file} disabled={busy} />
          </div>

          <div className="co-studio__brief">
            <div className="co-studio__brief-head">
              <label htmlFor="studio-brief">Brief</label>
              <button
                type="button"
                className="attach-btn"
                disabled={busy}
                onClick={() => attachRef.current?.click()}
              >
                ＋ Attach
              </button>
              <input
                ref={attachRef}
                type="file"
                accept={INSTRUCTION_ACCEPT}
                multiple
                hidden
                onChange={(e) => handleAttach(e.target.files)}
              />
            </div>
            <textarea
              id="studio-brief"
              rows={4}
              value={brief}
              disabled={busy}
              placeholder="Who is this for, and what should they learn? Add any structure notes or attach a .md skill file."
              onChange={(e) => setBrief(e.target.value)}
            />
            <p className="co-studio__hint">
              Sent as instructions to the model. Audience and training goal come from Settings defaults
              (or Advanced below).
            </p>
          </div>

          <div className="co-studio__advanced">
            <button
              type="button"
              className="co-studio__advanced-toggle"
              onClick={() => setAdvancedOpen((o) => !o)}
              aria-expanded={advancedOpen}
            >
              <span>Advanced</span>
              <span className="co-dim">{advancedOpen ? "▾" : "▸"}</span>
            </button>

            {advancedOpen && (
              <div className="co-studio__advanced-body form">
                <label className="field">
                  <span>Audience</span>
                  <input
                    type="text"
                    value={advanced.audience}
                    disabled={busy}
                    onChange={(e) => setAdvanced({ ...advanced, audience: e.target.value })}
                  />
                </label>
                <label className="field">
                  <span>Training goal</span>
                  <textarea
                    rows={2}
                    value={advanced.trainingGoal}
                    disabled={busy}
                    onChange={(e) => setAdvanced({ ...advanced, trainingGoal: e.target.value })}
                  />
                </label>
                <div className="field">
                  <span>Outputs</span>
                  <div className="checkbox-row">
                    {OUTPUT_OPTIONS.map((opt) => (
                      <label key={opt.id} className="checkbox">
                        <input
                          type="checkbox"
                          checked={advanced.outputs.includes(opt.id)}
                          disabled={busy}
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
                      checked={advanced.usePageRange}
                      disabled={busy}
                      onChange={(e) => setAdvanced({ ...advanced, usePageRange: e.target.checked })}
                    />
                    Limit to a page range
                  </label>
                  {advanced.usePageRange && (
                    <div className="range-row">
                      <label>
                        From
                        <input
                          type="number"
                          min={1}
                          value={advanced.pageRange.start}
                          disabled={busy}
                          onChange={(e) =>
                            setAdvanced({
                              ...advanced,
                              pageRange: { ...advanced.pageRange, start: Number(e.target.value) },
                            })
                          }
                        />
                      </label>
                      <label>
                        To
                        <input
                          type="number"
                          min={1}
                          value={advanced.pageRange.end}
                          disabled={busy}
                          onChange={(e) =>
                            setAdvanced({
                              ...advanced,
                              pageRange: { ...advanced.pageRange, end: Number(e.target.value) },
                            })
                          }
                        />
                      </label>
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>

          {error && <div className="co-home__error">{error}</div>}

          <div className="co-studio__actions">
            <button className="co-btn co-btn--lg" type="button" onClick={handleGenerate} disabled={busy}>
              {busy ? "Starting…" : "Generate course →"}
            </button>
          </div>
        </section>
      </div>
  );
}

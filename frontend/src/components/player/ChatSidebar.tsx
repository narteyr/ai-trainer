import { useEffect, useRef, useState } from "react";
import { revertRevision, sendChat } from "../../api/courseApi";
import type { Course } from "../../types/course";

export interface ChatTurn {
  role: "user" | "assistant";
  content: string;
  changes?: string[];
  prevRevision?: number;
  revision?: number;
  undone?: boolean;
}

interface Props {
  courseId: string;
  open: boolean;
  onCourseUpdated: (course: Course) => void;
  onClose: () => void;
}

const SUGGESTIONS = [
  "Make the summaries shorter and punchier",
  "Add a checkpoint to every module's last lesson",
  "Add a knowledge-check quiz for Module 1",
];

export function ChatSidebar({ courseId, open, onCourseUpdated, onClose }: Props) {
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const threadRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    threadRef.current?.scrollTo({ top: threadRef.current.scrollHeight, behavior: "smooth" });
  }, [turns, busy]);

  async function submit(text: string) {
    const message = text.trim();
    if (!message || busy) return;
    setError(null);
    setInput("");
    setTurns((prev) => [...prev, { role: "user", content: message }]);
    setBusy(true);
    try {
      const history = turns.map((t) => ({ role: t.role, content: t.content }));
      const res = await sendChat(courseId, message, history);
      setTurns((prev) => [
        ...prev,
        {
          role: "assistant",
          content: res.reply,
          changes: res.changes,
          prevRevision: res.prev_revision,
          revision: res.revision,
        },
      ]);
      if (res.changes.length > 0) onCourseUpdated(res.course);
    } catch (e) {
      setError(e instanceof Error ? e.message : "The assistant could not be reached.");
      setTurns((prev) => prev.slice(0, -1));
      setInput(message);
    } finally {
      setBusy(false);
    }
  }

  async function undoTurn(index: number) {
    const turn = turns[index];
    if (turn.prevRevision === undefined || busy) return;
    setBusy(true);
    try {
      const restored = await revertRevision(courseId, turn.prevRevision);
      onCourseUpdated(restored);
      setTurns((prev) => prev.map((t, i) => (i === index ? { ...t, undone: true } : t)));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Undo failed.");
    } finally {
      setBusy(false);
    }
  }

  if (!open) return null;

  return (
    <aside className="co-chat">
      <header className="co-chat__head">
        <div>
          <span className="co-chat__title">Assistant</span>
          <span className="co-chat__hint">edits the guide — never your slides</span>
        </div>
        <button type="button" className="co-btn co-btn--ghost" onClick={onClose}>Close</button>
      </header>

      <div className="co-chat__thread" ref={threadRef}>
        {turns.length === 0 && (
          <div className="co-chat__empty">
            <p className="co-dim">
              Ask for changes in plain language. Every edit is validated, recorded in History, and undoable.
            </p>
            <div className="co-chat__suggestions">
              {SUGGESTIONS.map((s) => (
                <button key={s} type="button" className="co-chat__suggestion" onClick={() => submit(s)}>
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}

        {turns.map((turn, i) => (
          <div key={i} className={`co-msg co-msg--${turn.role}`}>
            <div className="co-msg__bubble">{turn.content}</div>
            {turn.changes && turn.changes.length > 0 && (
              <div className={`co-msg__changes ${turn.undone ? "is-undone" : ""}`}>
                {turn.changes.map((change, j) => (
                  <div className="co-change" key={j}>
                    <span className="co-change__mark">✎</span>
                    {change}
                  </div>
                ))}
                <button
                  type="button"
                  className="co-change__undo"
                  disabled={busy || turn.undone}
                  onClick={() => undoTurn(i)}
                >
                  {turn.undone ? "Undone" : "Undo"}
                </button>
              </div>
            )}
          </div>
        ))}

        {busy && <div className="co-msg co-msg--assistant"><div className="co-msg__bubble co-msg__bubble--busy">Working…</div></div>}
        {error && <div className="co-chat__error">{error}</div>}
      </div>

      <form
        className="co-chat__composer"
        onSubmit={(e) => {
          e.preventDefault();
          submit(input);
        }}
      >
        <div className="co-chat__inputbox">
          <textarea
            value={input}
            rows={1}
            placeholder="Describe a change…"
            onChange={(e) => {
              setInput(e.target.value);
              const el = e.currentTarget;
              el.style.height = "auto";
              el.style.height = `${Math.min(el.scrollHeight, 140)}px`;
            }}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                submit(input);
              }
            }}
            disabled={busy}
          />
          <div className="co-chat__inputhint">
            <span>{busy ? "working…" : "⏎ send · ⇧⏎ newline"}</span>
          </div>
        </div>
      </form>
    </aside>
  );
}

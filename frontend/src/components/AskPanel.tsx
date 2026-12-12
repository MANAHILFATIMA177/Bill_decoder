import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import type { QA } from "../types";

interface Props {
  billId: string;
  history: QA[];
  suggestions: string[];
  onAnswered: (qa: QA) => void;
}

export function AskPanel({ billId, history, suggestions, onAnswered }: Props) {
  const [text, setText] = useState("");
  const [pending, setPending] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [sugOpen, setSugOpen] = useState(true);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => { endRef.current?.scrollIntoView({ block: "nearest" }); }, [history.length, pending]);

  async function submit(q: string) {
    const question = q.trim();
    if (question.length < 3 || pending) return;
    setPending(question);
    setError(null);
    setText("");
    try {
      onAnswered(await api.ask(billId, question));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong.");
      setText(question); // give the question back so nothing is lost
    } finally {
      setPending(null);
    }
  }

  async function copy(qa: QA) {
    try { await navigator.clipboard.writeText(`${qa.question}\n\n${qa.answer}`); setCopiedId(qa.id); setTimeout(() => setCopiedId(null), 1500); } catch { /* clipboard blocked */ }
  }

  const asked = new Set(history.map((h) => h.question));
  const open = suggestions.filter((s) => !asked.has(s));

  return (
    <div className="ask">
      <div className="thread" aria-live="polite">
        {history.length === 0 && !pending && (
          <p className="muted">Ask anything about this bill. Answers use only what is printed on it, and any estimate is labelled as one.</p>
        )}
        {history.map((h) => (
          <article key={h.id} className="qa">
            <p className="q">{h.question}</p>
            <p className="a prewrap">{h.answer}</p>
            <button className="link-btn" onClick={() => copy(h)}>{copiedId === h.id ? "Copied" : "Copy"}</button>
          </article>
        ))}
        {pending && (
          <article className="qa">
            <p className="q">{pending}</p>
            <p className="a working">Working it out. This can take up to a minute.</p>
          </article>
        )}
        <div ref={endRef} />
      </div>

      {error && <p className="error" role="alert">{error}</p>}

      <form className="composer" onSubmit={(e) => { e.preventDefault(); void submit(text); }}>
        <label htmlFor="q" className="sr-only">Your question</label>
        <textarea id="q" ref={inputRef} rows={2} maxLength={500} value={text} disabled={!!pending}
                  placeholder="For example: Why is this bill higher than last month?"
                  onChange={(e) => setText(e.target.value)}
                  onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); void submit(text); } }} />
        <button className="btn primary" type="submit" disabled={!!pending || text.trim().length < 3}>Ask</button>
        <p className="muted small hint">Enter to send, Shift+Enter for a new line. Tap a suggestion to ask it straight away.</p>
      </form>

      {open.length > 0 && (
        <details className="suggest" open={sugOpen} onToggle={(e) => setSugOpen(e.currentTarget.open)}>
          <summary>Questions to try</summary>
          <ul>
            {open.map((s) => (
              <li key={s}><button type="button" className="chip" disabled={!!pending}
                                  onClick={() => void submit(s)}>{s}</button></li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}

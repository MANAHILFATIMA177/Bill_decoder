import { useRef } from "react";
import { PROVIDER_NAMES, monthLabel, money } from "../format";
import type { BillSummary, Health } from "../types";
import type { Theme } from "../theme";

interface Props {
  bills: BillSummary[];
  selectedId: string | null;
  busy: boolean;
  health: Health | null;
  onSelect: (id: string) => void;
  onNew: () => void;
  onFile: (f: File) => void;
  onDelete: (id: string) => void;
  onCompare: () => void;
  comparing: boolean;
  theme: Theme;
  onTheme: () => void;
}

export function Sidebar({ bills, selectedId, busy, health, onSelect, onNew, onFile, onDelete, onCompare, comparing, theme, onTheme }: Props) {
  const input = useRef<HTMLInputElement>(null);
  return (
    <aside className="rail">
      <button className="brand" onClick={onNew}><span className="logo" aria-hidden="true" />Bill Decoder</button>
      <button className="btn primary" disabled={busy} onClick={() => input.current?.click()}>
        {busy ? "Reading…" : "Add a bill"}
      </button>
      <input ref={input} type="file" accept="image/png,image/jpeg,image/webp" hidden
             onChange={(e) => { const f = e.target.files?.[0]; if (f) onFile(f); e.target.value = ""; }} />

      {bills.filter((b) => b.status === "done").length >= 2 && (
        <button className={`btn ${comparing ? "on" : ""}`} onClick={onCompare}>Compare bills</button>
      )}

      <nav aria-label="Your bills">
        {bills.length === 0 ? (
          <p className="muted small">Bills you add will appear here.</p>
        ) : (
          <ul className="bill-list">
            {bills.map((b) => (
              <li key={b.id}>
                <button className={`bill-item ${b.id === selectedId && !comparing ? "active" : ""}`}
                        aria-current={b.id === selectedId && !comparing ? "true" : undefined} onClick={() => onSelect(b.id)}>
                  {b.status === "done" ? (
                    <>
                      <span className="bi-top">{PROVIDER_NAMES[b.provider ?? ""] ?? "Bill"}, {monthLabel(b.bill_month, true)}</span>
                      <span className="bi-sub">{money(b.current_bill, 0)}{b.warnings > 0 ? ", check values" : ""}</span>
                    </>
                  ) : (
                    <>
                      <span className="bi-top">{b.filename}</span>
                      <span className="bi-sub">{b.status === "processing" ? "Reading…" : "Could not read"}</span>
                    </>
                  )}
                </button>
                <button className="icon-btn" aria-label={`Delete ${b.filename}`}
                        onClick={() => { if (confirm(`Delete ${b.filename}? This also removes its saved answers.`)) onDelete(b.id); }}>×</button>
              </li>
            ))}
          </ul>
        )}
      </nav>

      <footer className="rail-foot">
        <button className="btn small-btn theme-btn" onClick={onTheme} aria-label={`Theme: ${theme}. Click to change.`}>
          Theme: {theme === "auto" ? "match system" : theme}
        </button>
        {health && (
          <p className={`status ${health.configured ? "ok" : "bad"}`}>
            {health.provider === "demo" ? "Demo mode: samples only" : health.configured ? <>Model: {health.model}</> : "Model not configured"}
          </p>
        )}
        {bills.some((b) => b.status === "done") && (
          <p className="small"><a href="/api/export/level1.csv">level1.csv</a> and <a href="/api/export/level2.csv">level2.csv</a></p>
        )}
      </footer>
    </aside>
  );
}

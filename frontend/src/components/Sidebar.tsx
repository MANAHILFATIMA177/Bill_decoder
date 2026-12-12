import { useRef } from "react";
import { PROVIDER_NAMES, monthLabel, money } from "../format";
import type { BillSummary, Health } from "../types";

interface Props {
  bills: BillSummary[];
  selectedId: string | null;
  busy: boolean;
  health: Health | null;
  onSelect: (id: string) => void;
  onNew: () => void;
  onFile: (f: File) => void;
  onDelete: (id: string) => void;
}

export function Sidebar({ bills, selectedId, busy, health, onSelect, onNew, onFile, onDelete }: Props) {
  const input = useRef<HTMLInputElement>(null);
  return (
    <aside className="rail">
      <button className="brand" onClick={onNew}>Bill Decoder</button>
      <button className="btn primary" disabled={busy} onClick={() => input.current?.click()}>
        {busy ? "Reading…" : "Add a bill"}
      </button>
      <input ref={input} type="file" accept="image/png,image/jpeg,image/webp" hidden
             onChange={(e) => { const f = e.target.files?.[0]; if (f) onFile(f); e.target.value = ""; }} />

      <nav aria-label="Your bills">
        {bills.length === 0 ? (
          <p className="muted small">Bills you add will appear here.</p>
        ) : (
          <ul className="bill-list">
            {bills.map((b) => (
              <li key={b.id}>
                <button className={`bill-item ${b.id === selectedId ? "active" : ""}`}
                        aria-current={b.id === selectedId ? "true" : undefined} onClick={() => onSelect(b.id)}>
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
        {health && (
          <p className={`status ${health.configured ? "ok" : "bad"}`}>
            {health.configured ? <>Model: {health.model}</> : "Model not configured"}
          </p>
        )}
        {bills.some((b) => b.status === "done") && (
          <p className="small"><a href="/api/export/level1.csv">level1.csv</a> and <a href="/api/export/level2.csv">level2.csv</a></p>
        )}
      </footer>
    </aside>
  );
}

import { useState } from "react";
import { summaryText } from "../insights";
import type { DoneBill } from "../types";

export function ShareBar({ bill, title }: { bill: DoneBill; title: string }) {
  const [copied, setCopied] = useState(false);
  const text = summaryText(title, bill.level1, bill.stats);

  async function copy() {
    try { await navigator.clipboard.writeText(text); setCopied(true); setTimeout(() => setCopied(false), 1800); } catch { /* clipboard blocked */ }
  }
  return (
    <div className="actions no-print">
      <button className="btn small-btn" onClick={copy}>{copied ? "Copied" : "Copy summary"}</button>
      <a className="btn small-btn" href={`https://wa.me/?text=${encodeURIComponent(text)}`} target="_blank" rel="noopener noreferrer">WhatsApp</a>
      <button className="btn small-btn" onClick={() => window.print()}>Print / PDF</button>
    </div>
  );
}

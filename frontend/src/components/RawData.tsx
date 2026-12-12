import { useState } from "react";
import type { DoneBill } from "../types";

export function RawData({ bill }: { bill: DoneBill }) {
  const [copied, setCopied] = useState(false);
  const json = JSON.stringify(bill.level1, null, 2);

  async function copy() {
    try {
      await navigator.clipboard.writeText(json);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch { /* clipboard blocked: the text is still selectable */ }
  }
  function download() {
    const url = URL.createObjectURL(new Blob([json], { type: "application/json" }));
    const a = Object.assign(document.createElement("a"), { href: url, download: `${bill.filename.replace(/\.[^.]+$/, "")}.json` });
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <section className="card">
      <div className="row-between">
        <h2>Extracted data</h2>
        <div className="actions">
          <button className="btn" onClick={copy}>{copied ? "Copied" : "Copy JSON"}</button>
          <button className="btn" onClick={download}>Download JSON</button>
        </div>
      </div>
      <p className="muted">Exactly what is printed on the bill, in the Level 1 format. Names, addresses and ID numbers are never included.</p>
      <pre className="json" tabIndex={0}>{json}</pre>
    </section>
  );
}

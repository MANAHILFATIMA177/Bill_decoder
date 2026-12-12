import { useRef, useState } from "react";

interface Props { busy: boolean; onFile: (f: File) => void; onSamples: () => void; canUpload: boolean }

const STEPS: [string, string][] = [
  ["Add a photo", "A clear photo or screenshot of a K-Electric, LESCO or IESCO bill."],
  ["It is read and checked", "Every figure is cross-checked against the printed totals."],
  ["Ask anything", "Plain-language answers, with the maths done in code."],
];

export function DropZone({ busy, onFile, onSamples, canUpload }: Props) {
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);

  return (
    <div className="landing">
      <div className={`drop ${over ? "over" : ""} ${busy ? "busy" : ""}`}
           onDragOver={(e) => { e.preventDefault(); setOver(true); }}
           onDragLeave={() => setOver(false)}
           onDrop={(e) => { e.preventDefault(); setOver(false); const f = e.dataTransfer.files[0]; if (f && !busy && canUpload) onFile(f); }}>
        <p className="eyebrow">Utility Bill Decoder</p>
        <h1>Understand your electricity bill</h1>
        <p className="lede">Add a photo of a K-Electric, LESCO or IESCO bill. You get every charge, tax and due date in plain language, and you can ask questions about it.</p>
        <div className="cta">
          <button className="btn primary big" disabled={busy || !canUpload} onClick={() => input.current?.click()}>
            {busy ? "Uploading…" : "Choose a bill image"}
          </button>
          <button className="btn big" onClick={onSamples} disabled={busy}>Try a sample bill</button>
        </div>
        <p className="muted">{canUpload ? "or drop it here. PNG, JPG or WebP, up to 10 MB." : "Uploads need a model key on the server. The sample bills work without one."}</p>
        <input ref={input} type="file" accept="image/png,image/jpeg,image/webp" hidden
               onChange={(e) => { const f = e.target.files?.[0]; if (f) onFile(f); e.target.value = ""; }} />
      </div>
      <ol className="steps">
        {STEPS.map(([t, d], i) => (<li key={t}><span className="step-n">{i + 1}</span><div><strong>{t}</strong><p>{d}</p></div></li>))}
      </ol>
      <p className="muted small privacy">Names, addresses and ID numbers are never returned. Bills are deleted after 30 days, or any time you remove them.</p>
    </div>
  );
}

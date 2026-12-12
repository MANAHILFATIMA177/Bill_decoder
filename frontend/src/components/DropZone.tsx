import { useRef, useState } from "react";

interface Props { busy: boolean; onFile: (f: File) => void }

export function DropZone({ busy, onFile }: Props) {
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);

  return (
    <div className={`drop ${over ? "over" : ""} ${busy ? "busy" : ""}`}
         onDragOver={(e) => { e.preventDefault(); setOver(true); }}
         onDragLeave={() => setOver(false)}
         onDrop={(e) => { e.preventDefault(); setOver(false); const f = e.dataTransfer.files[0]; if (f && !busy) onFile(f); }}>
      <h1>Understand your electricity bill</h1>
      <p className="lede">Add a photo or screenshot of a K-Electric, LESCO or IESCO bill. You get the numbers in plain language and can ask questions about it.</p>
      <button className="btn primary big" disabled={busy} onClick={() => input.current?.click()}>
        {busy ? "Uploading…" : "Choose a bill image"}
      </button>
      <p className="muted">or drop it here. PNG, JPG or WebP, up to 10 MB.</p>
      <input ref={input} type="file" accept="image/png,image/jpeg,image/webp" hidden
             onChange={(e) => { const f = e.target.files?.[0]; if (f) onFile(f); e.target.value = ""; }} />
    </div>
  );
}

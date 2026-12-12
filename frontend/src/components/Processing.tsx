import { useEffect, useState } from "react";

const STAGES = ["Reading the figures", "Checking the totals", "Reading the usage history", "Getting it ready"];

/** Shown while a bill is being analysed: a running timer and a step marker that advances with elapsed time. */
export function Processing({ filename, since }: { filename: string; since: string }) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => { const t = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(t); }, []);
  const secs = Math.max(0, Math.round((now - new Date(since).getTime()) / 1000));
  const stage = Math.min(STAGES.length - 1, Math.floor(secs / 12));
  return (
    <section className="drop busy" role="status" aria-live="polite">
      <p className="eyebrow">{secs}s elapsed</p>
      <h1>Reading your bill…</h1>
      <ol className="stages">
        {STAGES.map((s, i) => (<li key={s} className={i < stage ? "done" : i === stage ? "now" : ""}>{s}</li>))}
      </ol>
      <p className="muted">This usually takes 20 to 60 seconds. You can leave this page open or add another bill. <span className="muted">({filename})</span></p>
    </section>
  );
}

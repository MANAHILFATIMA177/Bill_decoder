import { useCallback, useEffect, useState } from "react";
import { ApiError, api } from "./api";
import { AskPanel } from "./components/AskPanel";
import { Compare } from "./components/Compare";
import { DropZone } from "./components/DropZone";
import { Overview } from "./components/Overview";
import { Processing } from "./components/Processing";
import { RawData } from "./components/RawData";
import { ShareBar } from "./components/ShareBar";
import { Sidebar } from "./components/Sidebar";
import { PROVIDER_NAMES, monthLabel } from "./format";
import { useTheme } from "./theme";
import type { Bill, BillSummary, DoneBill, Health, QA } from "./types";

const ALLOWED = ["image/png", "image/jpeg", "image/webp"];
const POLL_MS = 2500;

type Tab = "overview" | "ask" | "original" | "data";
const TABS: [Tab, string][] = [["overview", "Overview"], ["ask", "Ask a question"], ["original", "Original bill"], ["data", "Extracted data"]];

export default function App() {
  const [health, setHealth] = useState<Health | null>(null);
  const [bills, setBills] = useState<BillSummary[]>([]);
  const [bill, setBill] = useState<Bill | null>(null);
  const [tab, setTab] = useState<Tab>("overview");
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [comparing, setComparing] = useState(false);
  const [theme, cycleTheme] = useTheme();

  const fail = (e: unknown) => setError(e instanceof ApiError || e instanceof Error ? e.message : "Something went wrong.");

  const refresh = useCallback(async () => setBills(await api.listBills()), []);

  const open = useCallback(async (id: string) => {
    setError(null);
    setComparing(false);
    try { setBill(await api.getBill(id)); setTab("overview"); } catch (e) { fail(e); }
  }, []);

  useEffect(() => {
    api.health().then(setHealth).catch(fail);
    api.questions().then(setSuggestions).catch(() => undefined);
    refresh().catch(fail);
  }, [refresh]);

  // While anything is still being read, check back until it finishes or fails.
  const waiting = bills.some((b) => b.status === "processing") || bill?.status === "processing";
  const openId = bill?.id;
  useEffect(() => {
    if (!waiting) return;
    const t = setInterval(async () => {
      try {
        const list = await api.listBills();
        setBills(list);
        if (openId && list.find((b) => b.id === openId)?.status !== "processing") {
          const fresh = await api.getBill(openId);
          setBill((cur) => (cur?.id === openId && cur.status === "processing" ? fresh : cur));
        }
      } catch { /* a missed poll is fine; the next one retries */ }
    }, POLL_MS);
    return () => clearInterval(t);
  }, [waiting, openId]);

  async function upload(file: File) {
    if (!ALLOWED.includes(file.type)) { setError("Choose a PNG, JPG or WebP image of the bill."); return; }
    setBusy(true);
    setError(null);
    try {
      const created = await api.uploadBill(file);
      setBill(created);
      setTab("overview");
      await refresh();
    } catch (e) { fail(e); } finally { setBusy(false); }
  }

  async function samples() {
    setBusy(true);
    setError(null);
    try {
      const added = await api.addSamples();
      await refresh();
      if (added[0]) { setBill(await api.getBill(added[0].id)); setTab("overview"); setComparing(false); }
      else setError("The sample bills are already in your list.");
    } catch (e) { fail(e); } finally { setBusy(false); }
  }

  async function remove(id: string) {
    try {
      await api.deleteBill(id);
      if (bill?.id === id) setBill(null);
      await refresh();
    } catch (e) { fail(e); }
  }

  const answered = (qa: QA) => setBill((b) => (b ? { ...b, qa: [...b.qa, qa] } : b));
  const done: DoneBill | null = bill && bill.status === "done" && bill.level1 ? (bill as DoneBill) : null;
  const title = done ? `${PROVIDER_NAMES[done.level1.provider ?? ""] ?? "Electricity bill"}, ${monthLabel(done.level1.bill_month)}` : "";

  return (
    <div className="shell">
      <Sidebar bills={bills} selectedId={bill?.id ?? null} busy={busy} health={health}
               onSelect={open} onNew={() => { setBill(null); setComparing(false); }} onFile={upload} onDelete={remove}
               onCompare={() => setComparing(true)} comparing={comparing} theme={theme} onTheme={cycleTheme} />
      <main>
        {health && !health.configured && (
          <p className="error" role="alert">The reading service is not available right now. {health.detail}</p>
        )}
        {error && <p className="error" role="alert">{error}</p>}

        {comparing ? (
          <Compare bills={bills} onOpen={open} />
        ) : !bill ? (
          <DropZone busy={busy} onFile={upload} onSamples={samples} canUpload={!!health?.configured && health.provider !== "demo"} />
        ) : bill.status === "processing" ? (
          <Processing filename={bill.filename} since={bill.created_at} />
        ) : !done ? (
          <section className="drop" role="alert">
            <h1>We could not read this bill</h1>
            <p className="lede">{bill.error ?? "Something went wrong."}</p>
            <button className="btn primary big" onClick={() => remove(bill.id)}>Remove and try another image</button>
          </section>
        ) : (
          <>
            <header className="bill-head">
              <div className="row-between"><h1>{title}</h1><ShareBar bill={done} title={title} /></div>
              <p className="muted">
                {done.level1.tariff ? <>Tariff {done.level1.tariff}</> : "Tariff not printed"}
                {done.level1.sanctioned_load_kw !== null && <>, sanctioned load {done.level1.sanctioned_load_kw} kW</>}
              </p>
            </header>
            <div className="tabs no-print" role="tablist">
              {TABS.map(([id, label]) => (
                <button key={id} role="tab" id={`tab-${id}`} aria-selected={tab === id} aria-controls="panel"
                        className={tab === id ? "tab on" : "tab"} onClick={() => setTab(id)}>
                  {label}{id === "ask" && done.qa.length > 0 ? ` (${done.qa.length})` : ""}
                </button>
              ))}
            </div>
            <div id="panel" role="tabpanel" aria-labelledby={`tab-${tab}`}>
              {tab === "overview" && <Overview bill={done} />}
              {tab === "ask" && <AskPanel key={done.id} billId={done.id} history={done.qa} suggestions={suggestions} onAnswered={answered} />}
              {tab === "original" && (
                <section className="card"><img className="original" src={api.imageUrl(done.id)} alt={`Uploaded bill ${done.filename}`} /></section>
              )}
              {tab === "data" && <RawData bill={done} />}
            </div>
          </>
        )}
      </main>
    </div>
  );
}

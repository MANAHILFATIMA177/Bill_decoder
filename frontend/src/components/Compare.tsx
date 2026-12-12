import { PROVIDER_NAMES, monthLabel, money } from "../format";
import { costPerUnit } from "../insights";
import type { BillSummary } from "../types";

/** Side-by-side view of every bill the visitor has added, oldest to newest. */
export function Compare({ bills, onOpen }: { bills: BillSummary[]; onOpen: (id: string) => void }) {
  const rows = bills.filter((b) => b.status === "done" && b.current_bill !== null)
    .sort((a, b) => (a.bill_month ?? "").localeCompare(b.bill_month ?? ""));
  const max = Math.max(1, ...rows.map((r) => r.current_bill ?? 0));
  const lo = rows.length ? rows.reduce((m, r) => ((r.current_bill ?? 0) < (m.current_bill ?? 0) ? r : m)) : null;
  const hi = rows.length ? rows.reduce((m, r) => ((r.current_bill ?? 0) > (m.current_bill ?? 0) ? r : m)) : null;

  return (
    <div className="stack">
      <header className="bill-head"><h1>Compare your bills</h1>
        <p className="muted">{rows.length} bills, oldest first. Bars show each month's bill. Compare like with like: different providers and tariffs are priced differently.</p></header>
      <section className="card">
        <ul className="cmp">
          {rows.map((r) => {
            const rate = costPerUnit({ current_bill: r.current_bill, units_consumed: r.units_consumed });
            return (
              <li key={r.id}>
                <button className="cmp-row" onClick={() => onOpen(r.id)}>
                  <span className="cmp-name">{PROVIDER_NAMES[r.provider ?? ""] ?? "Bill"}, {monthLabel(r.bill_month, true)}</span>
                  <span className="cmp-bar"><span style={{ width: `${((r.current_bill ?? 0) / max) * 100}%` }} className={r === hi ? "hi" : r === lo ? "lo" : ""} /></span>
                  <span className="amt">{money(r.current_bill, 0)}</span>
                  <span className="amt muted">{r.units_consumed ?? "–"} units</span>
                  <span className="amt muted">{rate ? `${money(rate, 1)}/unit` : "–"}</span>
                </button>
              </li>
            );
          })}
        </ul>
      </section>
      {hi && lo && hi !== lo && (
        <p className="notice">Highest: <strong>{PROVIDER_NAMES[hi.provider ?? ""]}, {monthLabel(hi.bill_month)}</strong> at {money(hi.current_bill, 0)}.
          Lowest: <strong>{PROVIDER_NAMES[lo.provider ?? ""]}, {monthLabel(lo.bill_month)}</strong> at {money(lo.current_bill, 0)}.</p>
      )}
    </div>
  );
}

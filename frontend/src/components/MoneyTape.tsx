import { lineLabel, money } from "../format";
import type { Level1, Stats } from "../types";

interface Seg { label: string; amount: number; kind: "charge" | "tax" }

function segments(b: Level1): Seg[] {
  const segs: Seg[] = b.charges.filter((c) => c.amount > 0)
    .map((c) => ({ label: lineLabel(c.type), amount: c.amount, kind: "charge" as const }));
  if (!segs.length && b.total_charges && b.total_charges > 0)
    segs.push({ label: "Charges", amount: b.total_charges, kind: "charge" });
  if (b.taxes.length)
    segs.push(...b.taxes.filter((t) => t.amount > 0)
      .map((t) => ({ label: lineLabel(t.type), amount: t.amount, kind: "tax" as const })));
  else if (b.total_taxes && b.total_taxes > 0)
    segs.push({ label: "Taxes (one combined amount)", amount: b.total_taxes, kind: "tax" });
  return segs;
}

/** A ledger tape: one bar, every printed line is a segment sized by its amount. */
export function MoneyTape({ bill, stats }: { bill: Level1; stats: Stats }) {
  const raw = segments(bill);
  if (!raw.length) return null;
  const taxPct = stats.tax_pct_of_current_bill;
  const counts = { charge: 0, tax: 0 };
  const segs = raw.map((s) => ({ ...s, shade: counts[s.kind]++ % 4 })); // shade cycles per kind

  return (
    <section className="card" aria-labelledby="tape-h">
      <h2 id="tape-h">Where your money goes</h2>
      {taxPct !== undefined && (
        <p className="lede">Taxes are <strong>{taxPct}%</strong> of this month's bill.</p>
      )}
      <div className="tape" role="img"
           aria-label={segs.map((s) => `${s.label} ${money(s.amount)}`).join(", ")}>
        {segs.map((s, i) => (
          <span key={i} className={`seg ${s.kind} s${s.shade}`} style={{ flexGrow: s.amount }}
                title={`${s.label}: ${money(s.amount)}`} />
        ))}
      </div>
      <ul className="legend">
        {segs.map((s, i) => (
          <li key={i}>
            <span className={`swatch ${s.kind} s${s.shade}`} aria-hidden="true" />
            <span>{s.label}</span>
            <span className="amt">{money(s.amount)}</span>
          </li>
        ))}
      </ul>
      {bill.charges.some((c) => c.amount < 0) && (
        <p className="muted">Credits and subsidies ({money(bill.charges.filter((c) => c.amount < 0).reduce((a, c) => a + c.amount, 0))}) are taken off the total and are not shown in the bar.</p>
      )}
    </section>
  );
}

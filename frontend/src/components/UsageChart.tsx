import { useState } from "react";
import { monthLabel, money } from "../format";
import type { BillingRow, Context, Stats } from "../types";

const W = 640, H = 230, PAD = { l: 38, r: 10, t: 14, b: 34 };

export function UsageChart({ context, stats, currentMonth }:
  { context: Context; stats: Stats; currentMonth: string | null }) {
  const data = context.usage_history ?? [];
  const [hot, setHot] = useState<number | null>(null);
  if (!data.length) {
    return (
      <section className="card">
        <h2>Your usage over time</h2>
        <p className="muted">This bill does not print a usage history, so there is nothing to chart.</p>
      </section>
    );
  }
  const vals = data.map((d) => d.units);
  const hi = Math.max(0, ...vals), lo = Math.min(0, ...vals);
  const span = hi - lo || 1;
  const innerW = W - PAD.l - PAD.r, innerH = H - PAD.t - PAD.b;
  const y = (v: number) => PAD.t + ((hi - v) / span) * innerH;
  const slot = innerW / data.length, bar = Math.min(34, slot * 0.68);
  const avg = stats.avg_excluding_current;
  const cur = context.current_month_in_history ?? currentMonth;
  const diff = stats.difference_vs_previous_month, pct = stats.pct_change_vs_previous_month;

  return (
    <section className="card" aria-labelledby="usage-h">
      <h2 id="usage-h">Your usage over time</h2>
      {stats.has_negative_values && (
        <p className="notice">Some months are below zero. This usually means solar export, so these are net units (imported minus exported).</p>
      )}
      <p className="chart-read" aria-hidden="true">
        {hot !== null ? <><strong>{monthLabel(data[hot].month)}</strong>: {data[hot].units} units</> : <span className="muted">Hover or tab to a bar to see its month.</span>}
      </p>
      <svg viewBox={`0 0 ${W} ${H}`} className="chart" role="img"
           aria-label={`Units per month: ${data.map((d) => `${monthLabel(d.month)} ${d.units}`).join(", ")}`}>
        {[0, 0.5, 1].map((t) => {
          const v = lo + span * t;
          return (
            <g key={t}>
              <line x1={PAD.l} x2={W - PAD.r} y1={y(v)} y2={y(v)} className="grid" />
              <text x={PAD.l - 6} y={y(v) + 4} textAnchor="end" className="tick">{Math.round(v)}</text>
            </g>
          );
        })}
        {data.map((d, i) => {
          const x = PAD.l + slot * i + (slot - bar) / 2;
          const top = Math.min(y(d.units), y(0)), h = Math.abs(y(d.units) - y(0)) || 1;
          const isCur = d.month === cur;
          return (
            <g key={d.month}>
              <rect x={x} y={top} width={bar} height={h} rx={3} className={isCur ? "bar now" : "bar"} tabIndex={0}
                    onMouseEnter={() => setHot(i)} onMouseLeave={() => setHot(null)} onFocus={() => setHot(i)} onBlur={() => setHot(null)}>
                <title>{`${monthLabel(d.month)}: ${d.units} units`}</title>
              </rect>
              {data.length <= 14 && (
                <text x={x + bar / 2} y={H - 12} textAnchor="middle" className="tick">{monthLabel(d.month, true).split(" ")[0]}</text>
              )}
            </g>
          );
        })}
        {avg !== undefined && !stats.has_negative_values && (
          <g>
            <line x1={PAD.l} x2={W - PAD.r} y1={y(avg)} y2={y(avg)} className="avg" />
            <text x={W - PAD.r} y={y(avg) - 5} textAnchor="end" className="avg-label">average {Math.round(avg)}</text>
          </g>
        )}
      </svg>
      <dl className="facts">
        {avg !== undefined && <div><dt>Average of earlier months</dt><dd>{avg.toLocaleString("en-PK")} units</dd></div>}
        {stats.highest_month && <div><dt>Highest month</dt><dd>{monthLabel(stats.highest_month.month)}, {stats.highest_month.units} units</dd></div>}
        {diff !== undefined && (
          <div><dt>Compared with last month</dt>
            <dd>{diff >= 0 ? "+" : ""}{diff} units{pct !== undefined && <> ({pct >= 0 ? "+" : ""}{pct}%)</>}</dd></div>
        )}
      </dl>
    </section>
  );
}

export function BillingHistory({ rows }: { rows: BillingRow[] }) {
  if (!rows.length) return null;
  return (
    <section className="card" aria-labelledby="bh-h">
      <h2 id="bh-h">Billing and payment history</h2>
      <table className="ledger">
        <thead><tr><th scope="col">Month</th><th scope="col">Billed</th><th scope="col">Paid</th></tr></thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}><th scope="row">{monthLabel(r.month)}</th><td>{money(r.billed_amount)}</td><td>{r.payment ? money(r.payment) : "No payment recorded"}</td></tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

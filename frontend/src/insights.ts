import { dateLabel, lineLabel, monthLabel, money } from "./format";
import type { Context, Level1, Stats } from "./types";

export type Tone = "good" | "warn" | "info";
export interface Insight { tone: Tone; title: string; text: string }

const rs = (n: number) => money(Math.round(n), 0);
const pct = (n: number) => `${Math.abs(Math.round(n))}%`;

/** Cost of one unit: this month's bill divided by the units billed. Null when it cannot be worked out. */
export function costPerUnit(l1: Pick<Level1, "current_bill" | "units_consumed">): number | null {
  const { current_bill: b, units_consumed: u } = l1;
  return b !== null && u !== null && u > 0 && b > 0 ? b / u : null;
}

/** Plain-language observations, all computed from numbers printed on the bill. Estimates say so. */
export function computeInsights(l1: Level1, stats: Stats, ctx: Context = {}): Insight[] {
  const out: Insight[] = [];
  const units = l1.units_consumed;
  const rate = costPerUnit(l1);
  const avg = stats.avg_excluding_current;

  if (units !== null && avg !== undefined && avg > 0 && !stats.has_negative_values) {
    const d = ((units - avg) / avg) * 100;
    if (Math.abs(d) < 8) out.push({ tone: "info", title: "Usage is normal", text: `${units} units is close to your usual ${Math.round(avg)} units a month.` });
    else if (d > 0) out.push({ tone: "warn", title: `Usage is ${pct(d)} above your usual`, text: `You used ${units} units against an average of ${Math.round(avg)} in earlier months.` });
    else out.push({ tone: "good", title: `Usage is ${pct(d)} below your usual`, text: `You used ${units} units against an average of ${Math.round(avg)} in earlier months.` });
  }

  if (rate !== null) {
    out.push({ tone: "info", title: `About ${money(rate, 1)} per unit`, text: `This month's bill (${rs(l1.current_bill!)}) divided by ${units} units. It includes fixed charges, adjustments and taxes, so it is higher than the plain energy rate.` });
  }

  const subsidy = l1.charges.filter((c) => c.amount < 0).reduce((a, c) => a + c.amount, 0);
  if (subsidy < 0) {
    const label = l1.charges.find((c) => c.amount < 0)!.type;
    out.push({ tone: "good", title: `${rs(-subsidy)} taken off by ${lineLabel(label).toLowerCase()}`, text: "Credits and subsidies are already subtracted from the total you pay." });
  }

  if (stats.tax_pct_of_current_bill !== undefined && stats.tax_pct_of_current_bill > 0) {
    out.push({ tone: "info", title: `Taxes are ${stats.tax_pct_of_current_bill}% of the bill`, text: l1.total_taxes !== null ? `${rs(l1.total_taxes)} out of ${rs(l1.current_bill ?? 0)}.` : "" });
  }

  const extra = stats.late_payment_extra;
  const within = l1.payable_within_due_date;
  if (extra && extra > 0 && within && within > 0) {
    out.push({ tone: "warn", title: `Paying late costs ${rs(extra)} more`, text: `Pay ${rs(within)} by ${dateLabel(l1.due_date)} to avoid the surcharge (${pct((extra / within) * 100)} extra).` });
  }

  const missed = stats.months_with_no_payment_recorded ?? [];
  if (missed.length) {
    out.push({ tone: "warn", title: `No payment recorded for ${missed.map((m) => monthLabel(m, true)).join(", ")}`, text: "Check that these were paid. Unpaid amounts can be carried into later bills." });
  }

  if (stats.has_negative_values) {
    out.push({ tone: "good", title: "Net-metered (solar) connection", text: "Negative months mean you exported more than you imported." });
  }

  if (within !== null && within <= 0) {
    out.push({ tone: "good", title: "Nothing to pay this month", text: "Your balance is in credit." });
  }

  if (rate !== null && avg !== undefined && avg > 0 && !stats.has_negative_values) {
    out.push({ tone: "info", title: `Estimate: about ${rs(rate * avg)} next month`, text: `If you use your usual ${Math.round(avg)} units at this month's cost per unit. Rates, adjustments and taxes can change.` });
  }

  if (stats.highest_month && ctx.usage_history && ctx.usage_history.length > 3) {
    out.push({ tone: "info", title: `Peak month: ${monthLabel(stats.highest_month.month)}`, text: `${stats.highest_month.units} units, the most in the history on this bill.` });
  }
  return out;
}

/** A short text version of the bill, ready to paste into WhatsApp or a message. */
export function summaryText(title: string, l1: Level1, stats: Stats): string {
  const lines = [`*${title}*`];
  if (l1.units_consumed !== null) lines.push(`Units: ${l1.units_consumed}`);
  if (l1.current_bill !== null) lines.push(`This month's bill: ${money(l1.current_bill)}`);
  if (l1.total_taxes !== null) lines.push(`Taxes: ${money(l1.total_taxes)}${stats.tax_pct_of_current_bill !== undefined ? ` (${stats.tax_pct_of_current_bill}%)` : ""}`);
  if (l1.payable_within_due_date !== null) lines.push(`Pay by ${dateLabel(l1.due_date)}: ${money(l1.payable_within_due_date)}`);
  if (l1.payable_after_due_date !== null && stats.late_payment_extra) lines.push(`After due date: ${money(l1.payable_after_due_date)} (${money(stats.late_payment_extra)} more)`);
  lines.push("", "Decoded with Bill Decoder");
  return lines.join("\n");
}

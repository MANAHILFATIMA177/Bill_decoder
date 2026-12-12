import { PROVIDER_NAMES } from "../format";
import type { DoneBill } from "../types";
import { Insights } from "./Insights";
import { Ledger } from "./Ledger";
import { MoneyTape } from "./MoneyTape";
import { Odometer } from "./Odometer";
import { PayBox } from "./PayBox";
import { BillingHistory, UsageChart } from "./UsageChart";

export function Overview({ bill }: { bill: DoneBill }) {
  const { level1: l1, stats, context, issues } = bill;
  const problems = issues.filter((i) => i.level === "error" || i.code !== "readings");
  return (
    <div className="stack">
      {problems.length > 0 && (
        <aside className="notice" role="note">
          <strong>Check these values against your paper bill.</strong>
          <ul>{problems.map((i, k) => <li key={k}>{i.message}</li>)}</ul>
        </aside>
      )}
      <div className="grid-2">
        <Odometer bill={l1} />
        <PayBox bill={l1} stats={stats} />
      </div>
      <Insights bill={bill} />
      <MoneyTape bill={l1} stats={stats} />
      <div className="grid-2">
        <Ledger title="Charges" lines={l1.charges} total={l1.total_charges}
                emptyNote="No individual charge lines are printed on this bill." />
        <Ledger title="Taxes" lines={l1.taxes} total={l1.total_taxes}
                emptyNote={l1.total_taxes !== null
                  ? "This bill prints one combined tax amount instead of separate lines."
                  : "No taxes are printed on this bill."} />
      </div>
      <UsageChart context={context} stats={stats} currentMonth={l1.bill_month} />
      <BillingHistory rows={context.billing_history ?? []} />
      {context.messages && (
        <section className="card"><h2>Message from {PROVIDER_NAMES[l1.provider ?? ""] ?? "your provider"}</h2>
          <p className="prewrap">{context.messages}</p></section>
      )}
    </div>
  );
}

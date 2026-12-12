import { dateLabel, money } from "../format";
import type { Level1, Stats } from "../types";

export function PayBox({ bill, stats }: { bill: Level1; stats: Stats }) {
  const within = bill.payable_within_due_date;
  const after = bill.payable_after_due_date;
  const credit = within !== null && within <= 0;
  const extra = stats.late_payment_extra;

  return (
    <section className="card pay" aria-label="Amount to pay">
      {credit ? (
        <>
          <p className="pay-label">Nothing to pay</p>
          <p className="pay-amount">{money(Math.abs(within))} credit</p>
          <p className="muted">Your balance is in credit, so no payment is due.</p>
        </>
      ) : (
        <>
          <p className="pay-label">Pay by {dateLabel(bill.due_date)}</p>
          <p className="pay-amount">{money(within)}</p>
          <p className="pay-late">
            {after === null
              ? "No late amount is printed on this bill."
              : <>After that: <strong>{money(after)}</strong>{extra ? <> (Rs {extra.toLocaleString("en-PK")} more)</> : null}</>}
          </p>
        </>
      )}
      {bill.arrears !== null && bill.arrears !== 0 && (
        <p className="muted pay-arrears">
          {bill.arrears < 0 ? "Credit carried over" : "Unpaid from earlier"}: {money(Math.abs(bill.arrears))}
        </p>
      )}
    </section>
  );
}

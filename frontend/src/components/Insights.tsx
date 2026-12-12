import { computeInsights } from "../insights";
import type { DoneBill } from "../types";

const ICON = { good: "↓", warn: "!", info: "i" } as const;

export function Insights({ bill }: { bill: DoneBill }) {
  const items = computeInsights(bill.level1, bill.stats, bill.context);
  if (!items.length) return null;
  return (
    <section className="card" aria-labelledby="ins-h">
      <h2 id="ins-h">What stands out</h2>
      <ul className="insights">
        {items.map((i, k) => (
          <li key={k} className={`insight ${i.tone}`}>
            <span className="ins-icon" aria-hidden="true">{ICON[i.tone]}</span>
            <div><strong>{i.title}</strong>{i.text && <p>{i.text}</p>}</div>
          </li>
        ))}
      </ul>
    </section>
  );
}

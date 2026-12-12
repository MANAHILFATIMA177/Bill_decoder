import { lineLabel, money } from "../format";
import type { Line } from "../types";

interface Props { title: string; lines: Line[]; total: number | null; emptyNote: string }

export function Ledger({ title, lines, total, emptyNote }: Props) {
  return (
    <section className="card" aria-label={title}>
      <h2>{title}</h2>
      {lines.length === 0 ? (
        <p className="muted">{emptyNote}</p>
      ) : (
        <table className="ledger">
          <tbody>
            {lines.map((l, i) => (
              <tr key={i}><th scope="row">{lineLabel(l.type)}</th><td>{money(l.amount)}</td></tr>
            ))}
          </tbody>
          {total !== null && (
            <tfoot><tr><th scope="row">Total printed on the bill</th><td>{money(total)}</td></tr></tfoot>
          )}
        </table>
      )}
      {lines.length === 0 && total !== null && <p className="ledger-total">Total: <strong>{money(total)}</strong></p>}
    </section>
  );
}

import { dateLabel, meterDigits, units } from "../format";
import type { Level1 } from "../types";

/** The signature element: the bill's current reading drawn like a mechanical meter window. */
export function Odometer({ bill }: { bill: Level1 }) {
  const { current_reading: cur, previous_reading: prev, units_consumed: used, reading_date } = bill;
  const width = Math.max(String(Math.round(cur ?? 0)).length, String(Math.round(prev ?? 0)).length, 4);
  const hasReading = cur !== null;

  return (
    <section className="card meter" aria-label="Meter readout">
      {hasReading ? (
        <div className="meter-window" role="img" aria-label={`Meter reading ${cur}`}>
          {meterDigits(cur, width).map((d, i) => <span key={i} className="digit">{d}</span>)}
        </div>
      ) : (
        <p className="meter-missing">The meter reading is not printed on this bill.</p>
      )}
      <div className="meter-facts">
        <p className="meter-units">{used === null ? "Units not printed" : units(used)}</p>
        <p className="muted">
          billed this month
          {prev !== null && cur !== null && <>, up from {prev.toLocaleString("en-PK")} at the last reading</>}
          {reading_date && <>. Read on {dateLabel(reading_date)}.</>}
        </p>
      </div>
    </section>
  );
}

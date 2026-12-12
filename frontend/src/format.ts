const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
  "September", "October", "November", "December"];

export const PROVIDER_NAMES: Record<string, string> = {
  KE: "K-Electric", LESCO: "LESCO", IESCO: "IESCO",
};

const CHARGE_LABELS: Record<string, string> = {
  energy: "Electricity used", fixed: "Fixed charges", fpa: "Fuel price adjustment",
  quarterly_adjustment: "Quarterly adjustment", surcharge: "Surcharge", meter_rent: "Meter rent",
  subsidy: "Subsidy", other: "Other charge",
  gst: "Sales tax (GST)", electricity_duty: "Electricity duty", income_tax: "Income tax",
  municipal_tax: "Municipal tax", other_tax: "Other tax",
};

export const lineLabel = (type: string) => CHARGE_LABELS[type] ?? type;

export function money(n: number | null | undefined, decimals = 2): string {
  if (n === null || n === undefined) return "Not printed";
  const abs = Math.abs(n).toLocaleString("en-PK", {
    minimumFractionDigits: Number.isInteger(n) ? 0 : decimals, maximumFractionDigits: decimals,
  });
  return `${n < 0 ? "-" : ""}Rs ${abs}`;
}

/** "2026-04" -> "April 2026" */
export function monthLabel(m: string | null | undefined, short = false): string {
  const hit = m && /^(\d{4})-(\d{2})$/.exec(m);
  if (!hit) return m ?? "Unknown month";
  const name = MONTHS[Number(hit[2]) - 1] ?? hit[2];
  return short ? `${name.slice(0, 3)} ${hit[1].slice(2)}` : `${name} ${hit[1]}`;
}

/** "2026-04-21" -> "21 Apr 2026" (parsed by hand so time zones can never shift the day) */
export function dateLabel(d: string | null | undefined): string {
  const hit = d && /^(\d{4})-(\d{2})-(\d{2})$/.exec(d);
  if (!hit) return "Not printed";
  return `${Number(hit[3])} ${MONTHS[Number(hit[2]) - 1].slice(0, 3)} ${hit[1]}`;
}

export const units = (n: number | null | undefined) =>
  n === null || n === undefined ? "Not printed" : `${n.toLocaleString("en-PK")} units`;

/** Digits for the meter display, padded to `width` so both readings line up. */
export function meterDigits(n: number | null | undefined, width: number): string[] {
  if (n === null || n === undefined || n < 0) return Array(width).fill("-");
  return String(Math.round(n)).padStart(width, "0").split("");
}

import { describe, expect, it } from "vitest";
import { computeInsights, costPerUnit, summaryText } from "./insights";
import type { Level1 } from "./types";

const base: Level1 = {
  provider: "IESCO", tariff: "A-1A(01)", sanctioned_load_kw: 3, bill_month: "2026-09", reading_date: "2026-09-25",
  issue_date: "2026-09-26", due_date: "2026-10-08", previous_reading: 9301, current_reading: 9459, units_consumed: 158,
  charges: [{ type: "energy", amount: 6102 }, { type: "subsidy", amount: -3332 }], total_charges: 2770, taxes: [],
  total_taxes: 498, current_bill: 3267, arrears: 0, payable_within_due_date: 3535, payable_after_due_date: 3812,
};

describe("insights", () => {
  it("works out cost per unit and refuses to divide by zero", () => {
    expect(costPerUnit(base)).toBeCloseTo(20.68, 1);
    expect(costPerUnit({ ...base, units_consumed: 0 })).toBeNull();
    expect(costPerUnit({ ...base, current_bill: null })).toBeNull();
  });

  it("flags high usage, late fee, subsidy and labels the forecast as an estimate", () => {
    const got = computeInsights(base, { avg_excluding_current: 118.42, late_payment_extra: 277, tax_pct_of_current_bill: 15.24 });
    const titles = got.map((i) => i.title).join("|");
    expect(titles).toContain("above your usual");
    expect(titles).toContain("Paying late costs Rs 277 more");
    expect(titles).toContain("Rs 3,332 taken off");
    expect(got.find((i) => i.title.startsWith("Estimate"))).toBeTruthy();
  });

  it("does not compare usage on net-metered bills", () => {
    const got = computeInsights(base, { avg_excluding_current: 100, has_negative_values: true });
    expect(got.some((i) => i.title.includes("usual"))).toBe(false);
    expect(got.some((i) => i.title.includes("Net-metered"))).toBe(true);
  });

  it("builds a pasteable summary", () => {
    const t = summaryText("IESCO, September 2026", base, { late_payment_extra: 277 });
    expect(t).toContain("Pay by 8 Oct 2026: Rs 3,535");
    expect(t).toContain("Rs 277 more");
  });
});

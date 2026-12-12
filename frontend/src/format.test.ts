import { describe, expect, it } from "vitest";
import { dateLabel, meterDigits, money, monthLabel } from "./format";

describe("format", () => {
  it("formats money, keeping sign and handling missing values", () => {
    expect(money(3430.24)).toBe("Rs 3,430.24");
    expect(money(3716)).toBe("Rs 3,716");
    expect(money(-0.53)).toBe("-Rs 0.53");
    expect(money(null)).toBe("Not printed");
  });
  it("formats months and dates without time-zone drift", () => {
    expect(monthLabel("2026-04")).toBe("April 2026");
    expect(monthLabel("2026-04", true)).toBe("Apr 26");
    expect(dateLabel("2026-04-21")).toBe("21 Apr 2026");
    expect(dateLabel("2026-01-01")).toBe("1 Jan 2026");
    expect(dateLabel(null)).toBe("Not printed");
  });
  it("pads meter digits", () => {
    expect(meterDigits(8819, 5)).toEqual(["0", "8", "8", "1", "9"]);
    expect(meterDigits(null, 3)).toEqual(["-", "-", "-"]);
  });
});

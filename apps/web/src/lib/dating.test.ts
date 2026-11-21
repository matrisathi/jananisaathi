import { describe, expect, it } from "vitest";
import { addDays, daysBetween, eddFromLmp, gestationalAge, lmpTooOld, trimesterFor } from "./dating";

describe("dating arithmetic (mirrors dating_math.py)", () => {
  it("EDD is LMP + 280 days, across month and leap-year boundaries", () => {
    expect(eddFromLmp("2026-01-01")).toBe("2026-10-08");
    expect(eddFromLmp("2027-06-15")).toBe("2028-03-21"); // 2028 is a leap year
    expect(eddFromLmp("2026-02-30")).toBeNull();
  });

  it("adds and counts whole days in UTC", () => {
    expect(addDays("2026-03-28", 2)).toBe("2026-03-30");
    expect(daysBetween("2026-01-01", "2026-01-15")).toBe(14);
    expect(daysBetween("2026-01-15", "2026-01-01")).toBe(-14);
  });

  it("gives completed weeks and days from the LMP", () => {
    const ga = gestationalAge("2026-11-15", "2026-08-01");
    expect(ga).toEqual({ weeks: 15, days: 1, totalDays: 106, trimester: 2, basis: "LMP" });
  });

  it("uses EDD - 280 days when only an EDD is known", () => {
    const ga = gestationalAge("2026-11-15", null, eddFromLmp("2026-08-01"));
    expect(ga?.weeks).toBe(15);
    expect(ga?.days).toBe(1);
    expect(ga?.basis).toBe("EDD");
  });

  it("prefers the LMP when both are given", () => {
    expect(gestationalAge("2026-11-15", "2026-11-01", "2027-01-01")?.basis).toBe("LMP");
  });

  it("trimester boundaries: 13w6d is 1st, 14w0d is 2nd, 27w6d is 2nd, 28w0d is 3rd", () => {
    expect(trimesterFor(13 * 7 + 6)).toBe(1);
    expect(trimesterFor(14 * 7)).toBe(2);
    expect(trimesterFor(27 * 7 + 6)).toBe(2);
    expect(trimesterFor(28 * 7)).toBe(3);
  });

  it("returns null when unknown or implausible (before the LMP, beyond 44 weeks)", () => {
    expect(gestationalAge("2026-11-15")).toBeNull();
    expect(gestationalAge("2026-11-15", "2026-12-01")).toBeNull();
    expect(gestationalAge("2026-11-15", addDays("2026-11-15", -(44 * 7 + 1)))).toBeNull();
    expect(gestationalAge("2026-11-15", addDays("2026-11-15", -(44 * 7)))?.weeks).toBe(44);
  });

  it("flags an LMP more than 44 weeks ago (a typing check, not a clinical one)", () => {
    expect(lmpTooOld(addDays("2026-11-15", -(44 * 7)) as string, "2026-11-15")).toBe(false);
    expect(lmpTooOld(addDays("2026-11-15", -(44 * 7 + 1)) as string, "2026-11-15")).toBe(true);
  });
});

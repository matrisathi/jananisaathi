import { describe, expect, it } from "vitest";
import { datePrecisionText, humanize } from "./shared";
import { subjectPath } from "../../api/birth";

describe("SG4 display helpers", () => {
  it("never shows a date when the precision is unknown", () => {
    expect(datePrecisionText(null, "UNKNOWN", "Date not known", "around")).toBe("Date not known");
    expect(datePrecisionText("2026-11-20", "UNKNOWN", "Date not known", "around")).toBe("Date not known");
  });

  it("marks approximate dates as approximate", () => {
    expect(datePrecisionText("2026-11-20", "APPROXIMATE", "?", "around")).toMatch(/^around /);
    expect(datePrecisionText("2026-11-20", "EXACT", "?", "around")).not.toMatch(/around/);
  });

  it("humanizes enum codes for display", () => {
    expect(humanize("NEONATAL_DEATH")).toBe("Neonatal death");
  });

  it("sends mother and child actions to separate records", () => {
    expect(subjectPath({ kind: "mother", episodeId: "e1" })).toBe("/pregnancy-episodes/e1");
    expect(subjectPath({ kind: "child", childId: "c1" })).toBe("/children/c1");
  });
});

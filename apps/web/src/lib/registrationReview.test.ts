import { describe, expect, it } from "vitest";
import en from "../locales/en.json";
import { ApiError } from "../api/client";
import { getIn, setIn } from "./formPath";
import * as F from "./registrationForm";
import { buildReview } from "./registrationReview";
import { assessmentFormFromSummary, displayValue, isShownKey, recordRows } from "./registrationSummary";
import { activeEpisodeFromConflict, duplicateQuery } from "./registrationWizard";

const TODAY = "2026-11-21";
const ctx: F.FormContext = { today: TODAY, canAssess: true, canSetRisk: true, canConfirmDating: true };
const coordinator: F.FormContext = { ...ctx, canAssess: false, canSetRisk: false, canConfirmDating: false };

/** A translator that fails loudly on any key missing from en.json. */
function strictT(key: string, params?: Record<string, unknown>): string {
  const value = getIn(en, key);
  if (typeof value !== "string") throw new Error(`missing translation: ${key}`);
  return value.replace(/\{\{(\w+)\}\}/g, (_, p: string) => String(params?.[p] ?? ""));
}
const look = { facilityName: (id: string) => `Facility ${id}`, staffName: (id: string) => `Staff ${id}` };

function filled(): F.RegistrationForm {
  let f = F.emptyForm("fac-1");
  const set = (p: string, v: unknown) => (f = setIn(f, p, v));
  set("identity.full_name", "Synthetic Review Mother");
  set("identity.age_precision", "APPROXIMATE_AGE");
  set("identity.reported_age_years", "26");
  set("identity.preferred_language", "kn");
  set("identity.mcp_card", "NO");
  set("pregnancy.pregnancy_status", "CONFIRMED");
  set("pregnancy.confirmation_source", "ULTRASOUND");
  set("pregnancy.lmp_date", "2026-08-01");
  set("pregnancy.pregnancy_type", "MULTIPLE");
  set("pregnancy.fetus_count", "2");
  set("pregnancy.registration_source", "ASHA_REFERRAL");
  set("obstetric.gravida", "2");
  set("obstetric.complications", ["PREECLAMPSIA", "OTHER"]);
  set("obstetric.complications_other", "Synthetic note");
  set("obstetric.previous_csection", "YES");
  set("obstetric.csection_count", "1");
  set("previous_pregnancies", [{ ...F.emptyPreviousPregnancy(), outcome: "LIVE_BIRTH", delivery_type: "CAESAREAN", pregnancy_year: "2023" }]);
  set("medical.conditions.HYPERTENSION.answer", "UNKNOWN");
  set("medical.known_allergies", "NO");
  set("medical.family_history", "YES");
  set("medical.family.DIABETES.selected", true);
  set("lifestyle.dietary_preference", "VEGETARIAN");
  set("lifestyle.smoking", "NO");
  set("assessment.height_cm", "155");
  set("assessment.weight_kg", "52");
  set("assessment.pallor", "ABSENT");
  set("assessment.labs.HIV.status", "COMPLETED");
  set("assessment.labs.HIV.result_text", "synthetic-sensitive-result");
  set("assessment.labs.HAEMOGLOBIN.status", "COMPLETED");
  set("assessment.labs.HAEMOGLOBIN.result_text", "11");
  set("assessment.labs.HAEMOGLOBIN.unit", "g/dL");
  set("assessment.risk_status", "FURTHER_EVALUATION");
  set("assignment.doctor_staff_user_id", "doc-1");
  return f;
}

describe("review screen", () => {
  it("renders every section with existing translations", () => {
    const sections = buildReview(filled(), ctx, strictT, look);
    expect(sections.map((s) => s.step)).toEqual([1, 2, 3, 4, 5, 6]);
  });

  it("marks empty optional fields as not recorded (null), not as negative", () => {
    const [identity] = buildReview(F.emptyForm("fac-1"), ctx, strictT, look);
    expect(identity.rows.find((r) => r.label === "Primary phone")!.value).toBeNull();
    expect(identity.rows.find((r) => r.label === "Has an MCP card")!.value).toBeNull();
  });

  it("keeps 'No known allergies' distinct from 'Unknown'", () => {
    const row = (f: F.RegistrationForm) => buildReview(f, ctx, strictT, look)[3].rows.find((r) => r.label === "Allergies")!.value;
    expect(row(setIn(F.emptyForm(), "medical.known_allergies", "NO"))).toBe("No known allergies");
    expect(row(setIn(F.emptyForm(), "medical.known_allergies", "UNKNOWN"))).toBe("Unknown");
    expect(row(F.emptyForm())).toBeNull();
  });

  it("labels the calculated EDD as provisional and never shows a sensitive result", () => {
    const sections = buildReview(filled(), ctx, strictT, look);
    const edd = sections[1].rows.find((r) => r.label.startsWith("Expected date"))!;
    expect(edd.value).toContain("calculated from LMP, provisional");
    expect(edd.provenance).toBe("awaiting");
    const labs = sections[4].rows.find((r) => r.label === "Tests")!.value!;
    expect(labs).toContain("11 g/dL");
    expect(labs).not.toContain("synthetic-sensitive-result");
  });

  it("for a coordinator: assessment awaits clinical staff and lifestyle is not shown", () => {
    const sections = buildReview(filled(), coordinator, strictT, look);
    expect(sections[4].rows).toEqual([]);
    expect(sections[4].note).toBe(strictT("reg.assessment.laterNote"));
    expect(sections[3].rows.some((r) => r.label === "Diet")).toBe(false);
  });

  it("an existing mother's identity is noted, not re-entered", () => {
    const f = { ...filled(), existing_person: { id: "p1", full_name: "Synthetic Existing", facility_id: "fac-1" } };
    const [identity] = buildReview(f, ctx, strictT, look);
    expect(identity.rows).toHaveLength(1);
    expect(identity.note).toBe(strictT("reg.existing.reviewNote"));
  });
});

describe("translations for every option and error", () => {
  const lists: [string, readonly string[]][] = [
    ["age", F.AGE_OPTIONS],
    ["language", F.LANGUAGES],
    ["answer", F.ANSWERS],
    ["pregStatus", F.PREGNANCY_STATUSES],
    ["confSource", F.CONFIRMATION_SOURCES],
    ["pregType", F.PREGNANCY_TYPES],
    ["regSource", F.REGISTRATION_SOURCES],
    ["complication", F.COMPLICATIONS],
    ["outcome", F.OUTCOMES],
    ["deliveryType", F.DELIVERY_TYPES],
    ["deliveryPlace", F.DELIVERY_PLACES],
    ["condition", F.CONDITIONS],
    ["treatment", F.TREATMENT_STATUSES],
    ["allergyType", F.ALLERGY_TYPES],
    ["severity", F.ALLERGY_SEVERITIES],
    ["family", F.FAMILY_CONDITIONS],
    ["diet", F.DIETS],
    ["exam", F.EXAM_FINDINGS],
    ["obsSource", F.OBSERVATION_SOURCES],
    ["referral", F.REFERRAL_NEEDS],
    ["risk", F.RISK_STATUSES],
    ["lab", [...F.LAB_TESTS, "OTHER"]],
    ["labStatus", F.LAB_STATUSES],
    ["evidence", [...F.EDD_EVIDENCE_REPORTED, ...F.EDD_EVIDENCE_CLINICAL]],
  ];
  it.each(lists)("reg.enum.%s covers every value", (group, values) => {
    for (const v of values) expect(() => strictT(`reg.enum.${group}.${v}`)).not.toThrow();
  });

  it("every validation error key exists", () => {
    const keys = ["required", "date", "future", "range", "phone", "phoneForeign", "samePhone", "pin", "lmpTooOld", "clinicalEvidence", "bpBoth", "allergyNeeded"];
    for (const k of keys) expect(() => strictT(`reg.err.${k}`)).not.toThrow();
  });
});

describe("registration summary helpers", () => {
  const has = (k: string) => typeof getIn(en, k) === "string";

  it("hides ids, versions and staff ids, but shows RCH and ABHA ids", () => {
    for (const k of ["id", "version", "person_id", "doctor_staff_user_id", "facility_id"]) expect(isShownKey(k)).toBe(false);
    for (const k of ["rch_mcts_id", "abha_id", "full_name"]) expect(isShownKey(k)).toBe(true);
  });

  it("translates stored enum values and skips empty ones", () => {
    const rows = recordRows({ id: "x", pregnancy_status: "CONFIRMED", lmp_date: null, fetus_count: 2, complications: ["ECLAMPSIA"] }, strictT, has);
    expect(rows).toEqual([
      { key: "pregnancy_status", label: "Pregnancy status", value: "Confirmed" },
      { key: "fetus_count", label: "Number of fetuses", value: "2" },
      { key: "complications", label: "Complications", value: "Eclampsia" },
    ]);
    expect(displayValue("condition", "DIABETES", strictT, { condition: "family" })).toBe("Diabetes");
  });

  it("pre-fills the assessment update so saving never erases what is recorded", () => {
    const form = assessmentFormFromSummary({ pallor: "PRESENT", clinical_notes: "Synthetic note", ultrasound_weeks: 12, version: 3 });
    expect(form.pallor).toBe("PRESENT");
    expect(form.clinical_notes).toBe("Synthetic note");
    expect(form.ultrasound_weeks).toBe("12");
    expect(form.height_cm).toBe(""); // vitals are added fresh, never re-sent
    expect(assessmentFormFromSummary(null)).toEqual(F.emptyAssessment());
  });
});

describe("wizard helpers", () => {
  it("searches by a valid phone and/or a name of 2+ letters, never for an existing mother", () => {
    let f = setIn(F.emptyForm(), "identity.full_name", "Sy");
    expect(duplicateQuery(f)).toEqual({ full_name: "Sy" });
    f = setIn(f, "identity.phone", "98450 12345");
    expect(duplicateQuery(f)).toEqual({ phone: "+919845012345", full_name: "Sy" });
    expect(duplicateQuery(setIn(F.emptyForm(), "identity.phone", "bad"))).toBeNull();
    expect(duplicateQuery({ ...f, existing_person: { id: "p", full_name: "x", facility_id: "f" } })).toBeNull();
  });

  it("reads the active-episode id from either 409 shape", () => {
    expect(activeEpisodeFromConflict(new ApiError(409, "x", { episode_id: "e1" }))).toBe("e1");
    expect(activeEpisodeFromConflict(new ApiError(409, "x", { existing_episode_id: "e2" }))).toBe("e2");
    expect(activeEpisodeFromConflict(new ApiError(409, "x", "stale"))).toBeNull();
    expect(activeEpisodeFromConflict(new ApiError(422, "x", { episode_id: "e1" }))).toBeNull();
  });

  it("setIn copies only the path it changes and refuses unknown keys", () => {
    const f = F.emptyForm();
    const g = setIn(f, "medical.conditions.DIABETES.answer", "YES");
    expect(g.medical.conditions.DIABETES.answer).toBe("YES");
    expect(f.medical.conditions.DIABETES.answer).toBe("");
    expect(g.identity).toBe(f.identity);
    expect(() => setIn(f, "medical.nonsense", 1)).toThrow();
  });
});

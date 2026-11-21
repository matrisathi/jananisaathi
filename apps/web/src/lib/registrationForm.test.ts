import { describe, expect, it } from "vitest";
import {
  draftLabel,
  emptyAllergy,
  emptyForm,
  emptyMedication,
  emptyPreviousPregnancy,
  firstInvalidStep,
  formFromDraft,
  toRegistrationPayload,
  validateStep,
  type FormContext,
  type RegistrationForm,
} from "./registrationForm";
import { setIn } from "./formPath";

const TODAY = "2026-11-21";
const coordinator: FormContext = { today: TODAY, canAssess: false, canSetRisk: false, canConfirmDating: false };
const nurse: FormContext = { ...coordinator, canAssess: true };
const doctor: FormContext = { today: TODAY, canAssess: true, canSetRisk: true, canConfirmDating: true };

/** The least that registers a mother: name, age option, status and source. */
function minimal(): RegistrationForm {
  let f = emptyForm("fac-1");
  f = setIn(f, "identity.full_name", "  Synthetic Minimal Mother  ");
  f = setIn(f, "identity.age_precision", "UNKNOWN");
  f = setIn(f, "pregnancy.pregnancy_status", "REPORTED");
  f = setIn(f, "pregnancy.registration_source", "WALK_IN");
  return f;
}

const errorsAt = (step: number, f: RegistrationForm, ctx = coordinator) => validateStep(step, f, ctx);

describe("minimal registration", () => {
  it("validates with only name, age 'unknown', status and source", () => {
    expect(firstInvalidStep(minimal(), coordinator)).toBeNull();
  });

  it("sends no optional sections and no phone", () => {
    const body = toRegistrationPayload(minimal(), coordinator, null);
    expect(body.identity).toEqual({ full_name: "Synthetic Minimal Mother", age_precision: "UNKNOWN" });
    expect(body.pregnancy).toEqual({
      pregnancy_status: "REPORTED",
      edd_evidence: "SELF_REPORTED",
      pregnancy_type: "UNKNOWN",
      registration_source: "WALK_IN",
    });
    for (const k of ["obstetric", "medical", "lifestyle", "assessment", "assignment", "existing_person_id", "draft_id"]) {
      expect(body).not.toHaveProperty(k);
    }
    expect(body.previous_pregnancies).toEqual([]);
  });

  it("requires the name, age option, pregnancy status and source", () => {
    const f = emptyForm("fac-1");
    expect(Object.keys(errorsAt(1, f))).toEqual(["identity.full_name", "identity.age_precision"]);
    expect(Object.keys(errorsAt(2, f))).toEqual(["pregnancy.pregnancy_status", "pregnancy.registration_source"]);
    expect(errorsAt(6, setIn(f, "facility_id", ""))).toHaveProperty("facility_id");
  });
});

describe("age", () => {
  it("approximate age needs a number in range and never invents a date of birth", () => {
    let f = setIn(minimal(), "identity.age_precision", "APPROXIMATE_AGE");
    expect(errorsAt(1, f)["identity.reported_age_years"].key).toBe("reg.err.required");
    f = setIn(f, "identity.reported_age_years", "7");
    expect(errorsAt(1, f)["identity.reported_age_years"]).toEqual({ key: "reg.err.range", params: { min: 8, max: 70 } });
    f = setIn(f, "identity.reported_age_years", "24");
    f = setIn(f, "identity.date_of_birth", "2000-01-01"); // stale value from another option
    expect(errorsAt(1, f)).toEqual({});
    const id = toRegistrationPayload(f, coordinator, null).identity!;
    expect(id.reported_age_years).toBe(24);
    expect(id).not.toHaveProperty("date_of_birth");
  });

  it("exact DOB cannot be in the future", () => {
    const f = setIn(setIn(minimal(), "identity.age_precision", "EXACT_DOB"), "identity.date_of_birth", "2027-01-01");
    expect(errorsAt(1, f)["identity.date_of_birth"].key).toBe("reg.err.future");
  });
});

describe("contact and address", () => {
  it("phone is optional; an invalid Indian number is refused; foreign numbers need 8-15 digits", () => {
    expect(errorsAt(1, minimal())).toEqual({});
    expect(errorsAt(1, setIn(minimal(), "identity.phone", "12345"))["identity.phone"].key).toBe("reg.err.phone");
    expect(errorsAt(1, setIn(minimal(), "identity.phone", "+44 12"))["identity.phone"].key).toBe("reg.err.phoneForeign");
    const f = setIn(minimal(), "identity.phone", "+91 98450 12345");
    expect(toRegistrationPayload(f, coordinator, null).identity!.phone).toBe("+919845012345");
  });

  it("alternate number must differ from the primary", () => {
    let f = setIn(minimal(), "identity.phone", "9845012345");
    f = setIn(f, "identity.alternate_phone", "+91 98450 12345");
    expect(errorsAt(1, f)["identity.alternate_phone"].key).toBe("reg.err.samePhone");
  });

  it("partial address is accepted; a bad PIN is not", () => {
    let f = setIn(minimal(), "identity.district", "Synthetic District");
    expect(errorsAt(1, f)).toEqual({});
    expect(toRegistrationPayload(f, coordinator, null).identity).toMatchObject({ district: "Synthetic District" });
    f = setIn(f, "identity.pin_code", "012345");
    expect(errorsAt(1, f)["identity.pin_code"].key).toBe("reg.err.pin");
  });

  it("optional identifiers and emergency contact are sent only when given", () => {
    let f = setIn(minimal(), "identity.rch_mcts_id", "SYN-RCH-0001");
    f = setIn(f, "identity.mcp_card", "UNKNOWN");
    const id = toRegistrationPayload(f, coordinator, null).identity!;
    expect(id).toMatchObject({ rch_mcts_id: "SYN-RCH-0001", mcp_card: "UNKNOWN" });
    expect(id).not.toHaveProperty("abha_id");
    expect(id).not.toHaveProperty("emergency_contact_name");
  });

  it("'other' language needs a name", () => {
    const f = setIn(minimal(), "identity.preferred_language", "other");
    expect(errorsAt(1, f)["identity.preferred_language_other"].key).toBe("reg.err.required");
  });
});

describe("pregnancy dating and type", () => {
  it("unknown dating is valid and sends no LMP or EDD", () => {
    const p = toRegistrationPayload(minimal(), coordinator, null).pregnancy;
    expect(p).not.toHaveProperty("lmp_date");
    expect(p).not.toHaveProperty("edd");
  });

  it("an LMP over 44 weeks ago is refused as a likely typing mistake", () => {
    const f = setIn(minimal(), "pregnancy.lmp_date", "2025-12-01");
    expect(errorsAt(2, f)["pregnancy.lmp_date"].key).toBe("reg.err.lmpTooOld");
  });

  it("a scan or clinical EDD needs a role that may confirm dating", () => {
    let f = setIn(minimal(), "pregnancy.edd", "2027-05-01");
    f = setIn(f, "pregnancy.edd_evidence", "SCAN_REPORT");
    expect(errorsAt(2, f, coordinator)["pregnancy.edd_evidence"].key).toBe("reg.err.clinicalEvidence");
    expect(errorsAt(2, f, doctor)).toEqual({});
    expect(toRegistrationPayload(f, doctor, null).pregnancy).toMatchObject({ edd: "2027-05-01", edd_evidence: "SCAN_REPORT" });
  });

  it("multiple pregnancy needs the number of fetuses; singleton never sends it", () => {
    let f = setIn(minimal(), "pregnancy.pregnancy_type", "MULTIPLE");
    expect(errorsAt(2, f)["pregnancy.fetus_count"].key).toBe("reg.err.required");
    f = setIn(f, "pregnancy.fetus_count", "2");
    expect(errorsAt(2, f)).toEqual({});
    expect(toRegistrationPayload(f, coordinator, null).pregnancy.fetus_count).toBe(2);
    f = setIn(f, "pregnancy.pregnancy_type", "SINGLETON");
    expect(toRegistrationPayload(f, coordinator, null).pregnancy).not.toHaveProperty("fetus_count");
  });

  it("'other' registration source needs a description", () => {
    const f = setIn(minimal(), "pregnancy.registration_source", "OTHER");
    expect(errorsAt(2, f)["pregnancy.registration_source_other"].key).toBe("reg.err.required");
  });
});

describe("obstetric history", () => {
  it("G/P/L/A unknown sends the flag and no numbers", () => {
    let f = setIn(minimal(), "obstetric.gravida", "3");
    f = setIn(f, "obstetric.gpla_unknown", true);
    const o = toRegistrationPayload(f, coordinator, null).obstetric!;
    expect(o.gpla_unknown).toBe(true);
    expect(o).not.toHaveProperty("gravida");
  });

  it("C-section 'Yes' needs how many; details are dropped for other answers", () => {
    let f = setIn(minimal(), "obstetric.previous_csection", "YES");
    expect(errorsAt(3, f)["obstetric.csection_count"].key).toBe("reg.err.required");
    f = setIn(f, "obstetric.csection_count", "1");
    expect(errorsAt(3, f)).toEqual({});
    f = setIn(f, "obstetric.previous_csection", "NO");
    expect(toRegistrationPayload(f, coordinator, null).obstetric).toEqual({ previous_csection: "NO", gpla_unknown: false, complications: [] });
  });

  it("previous pregnancy entries need an outcome; incomplete ones can be partial", () => {
    let f = setIn(minimal(), "previous_pregnancies", [emptyPreviousPregnancy(), emptyPreviousPregnancy()]);
    expect(errorsAt(3, f)).toHaveProperty("previous.0.outcome");
    f = setIn(f, "previous_pregnancies.0.outcome", "LIVE_BIRTH");
    f = setIn(f, "previous_pregnancies.0.pregnancy_year", "2022");
    f = setIn(f, "previous_pregnancies.1.outcome", "UNKNOWN");
    expect(errorsAt(3, f)).toEqual({});
    expect(toRegistrationPayload(f, coordinator, null).previous_pregnancies).toEqual([
      { pregnancy_year: 2022, outcome: "LIVE_BIRTH" },
      { outcome: "UNKNOWN" },
    ]);
  });
});

describe("medical history", () => {
  it("'No known allergies' and 'Unknown' are different answers, and empty sends nothing", () => {
    expect(toRegistrationPayload(minimal(), coordinator, null)).not.toHaveProperty("medical");
    const nka = toRegistrationPayload(setIn(minimal(), "medical.known_allergies", "NO"), coordinator, null).medical!;
    const unknown = toRegistrationPayload(setIn(minimal(), "medical.known_allergies", "UNKNOWN"), coordinator, null).medical!;
    expect(nka.known_allergies).toBe("NO");
    expect(unknown.known_allergies).toBe("UNKNOWN");
    expect(nka.allergies).toEqual([]);
  });

  it("declared allergies need at least one allergen", () => {
    let f = setIn(minimal(), "medical.known_allergies", "YES");
    expect(errorsAt(4, f)["medical.known_allergies"].key).toBe("reg.err.allergyNeeded");
    f = setIn(f, "medical.allergies", [{ ...emptyAllergy(), allergen: "" }]);
    expect(errorsAt(4, f)["medical.allergies.0.allergen"].key).toBe("reg.err.required");
    f = setIn(f, "medical.allergies.0.allergen", "Synthetic allergen");
    expect(errorsAt(4, f)).toEqual({});
  });

  it("several medicines and conditions are sent; condition details only when 'Yes'", () => {
    let f = setIn(minimal(), "medical.medications", [
      { ...emptyMedication(), medicine_name: "Synthetic medicine A" },
      { ...emptyMedication(), medicine_name: "Synthetic medicine B", dosage: "1 tablet" },
    ]);
    f = setIn(f, "medical.conditions.DIABETES.answer", "YES");
    f = setIn(f, "medical.conditions.DIABETES.year_diagnosed", "2020");
    f = setIn(f, "medical.conditions.THYROID.answer", "NO");
    f = setIn(f, "medical.conditions.THYROID.year_diagnosed", "2019"); // stale, dropped
    const m = toRegistrationPayload(f, coordinator, null).medical!;
    expect(m.medications).toHaveLength(2);
    expect(m.conditions).toEqual([
      { condition: "DIABETES", answer: "YES", year_diagnosed: 2020 },
      { condition: "THYROID", answer: "NO" },
    ]);
  });

  it("an added medicine row needs a name; 'other' condition and family entries need a description", () => {
    let f = setIn(minimal(), "medical.medications", [emptyMedication()]);
    f = setIn(f, "medical.conditions.OTHER.answer", "YES");
    f = setIn(f, "medical.family_history", "YES");
    f = setIn(f, "medical.family.OTHER.selected", true);
    const e = errorsAt(4, f);
    expect(Object.keys(e).sort()).toEqual(["medical.conditions.OTHER.condition_name", "medical.family.OTHER.notes", "medical.medications.0.medicine_name"]);
  });
});

describe("clinical sections and roles", () => {
  function withClinical(): RegistrationForm {
    let f = setIn(minimal(), "lifestyle.smoking", "NO");
    f = setIn(f, "assessment.labs.HAEMOGLOBIN.status", "PENDING");
    f = setIn(f, "assessment.risk_status", "HIGH_RISK");
    return f;
  }

  it("a coordinator never sends lifestyle or assessment, and step 5 never blocks them", () => {
    const body = toRegistrationPayload(withClinical(), coordinator, null);
    expect(body).not.toHaveProperty("lifestyle");
    expect(body).not.toHaveProperty("assessment");
    expect(errorsAt(5, setIn(minimal(), "assessment.systolic", "999"), coordinator)).toEqual({});
  });

  it("a nurse sends them without a risk status; only a doctor records one", () => {
    const n = toRegistrationPayload(withClinical(), nurse, null);
    expect(n.lifestyle).toEqual({ smoking: "NO" });
    expect(n.assessment!.labs).toEqual([{ test: "HAEMOGLOBIN", status: "PENDING" }]);
    expect(n.assessment).not.toHaveProperty("risk_status");
    expect(toRegistrationPayload(withClinical(), doctor, null).assessment).toMatchObject({ risk_status: "HIGH_RISK" });
  });

  it("an untouched assessment is not sent; 'Not assessed' risk records nothing", () => {
    expect(toRegistrationPayload(minimal(), doctor, null)).not.toHaveProperty("assessment");
  });

  it("assessment rules: both BP values, referral reason when referral is Yes", () => {
    let f = setIn(minimal(), "assessment.systolic", "120");
    f = setIn(f, "assessment.referral_required", "YES");
    const e = errorsAt(5, f, nurse);
    expect(e["assessment.diastolic"].key).toBe("reg.err.bpBoth");
    expect(e["assessment.referral_reason"].key).toBe("reg.err.required");
  });

  it("a result is sent only for a completed test", () => {
    let f = setIn(minimal(), "assessment.labs.BLOOD_GROUP.status", "PENDING");
    f = setIn(f, "assessment.labs.BLOOD_GROUP.result_text", "stale");
    expect(toRegistrationPayload(f, nurse, null).assessment!.labs![0]).not.toHaveProperty("result_text");
  });
});

describe("existing mother, assignment and drafts", () => {
  it("an existing mother sends her id and no identity", () => {
    const f = { ...minimal(), existing_person: { id: "person-1", full_name: "Synthetic Existing Mother", facility_id: "fac-1" } };
    const body = toRegistrationPayload(f, coordinator, "draft-9");
    expect(body.existing_person_id).toBe("person-1");
    expect(body).not.toHaveProperty("identity");
    expect(body.draft_id).toBe("draft-9");
    expect(errorsAt(1, { ...f, identity: emptyForm().identity })).toEqual({});
  });

  it("partial assignment sends only the chosen people", () => {
    const f = setIn(minimal(), "assignment.asha_staff_user_id", "staff-asha");
    expect(toRegistrationPayload(f, coordinator, null).assignment).toEqual({ asha_staff_user_id: "staff-asha" });
  });

  it("a draft round-trips, fills fields added later, and rejects foreign data", () => {
    const f = setIn(minimal(), "medical.known_allergies", "UNKNOWN");
    const restored = formFromDraft(JSON.parse(JSON.stringify(f)), "fac-1");
    expect(restored).toEqual(f);
    const partial = { schema: 1, identity: { full_name: "Synthetic Partial" } };
    expect(formFromDraft(partial, "fac-2")!.medical.conditions.DIABETES.answer).toBe("");
    expect(formFromDraft({ schema: 2 }, "fac-1")).toBeNull();
    expect(formFromDraft("nope", "fac-1")).toBeNull();
    expect(draftLabel(f)).toBe("Synthetic Minimal Mother");
  });
});

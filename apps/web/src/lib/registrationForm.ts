// The registration wizard's form model: state shape, enum lists, step
// validation (mirroring apps/api/app/schemas/registration.py) and the
// conversion to the POST /registrations body.
//
// Everything here is pure, so it is unit-tested without a browser. Errors are
// i18n keys (with optional params); the screen translates them.
// Validation only checks registration rules and typing guards: it never
// judges a clinical value.

import type {
  AgePrecision,
  AllergySeverity,
  AllergyType,
  Answer,
  AssessmentIn,
  AssignmentIn,
  ConditionKind,
  ConfirmationSource,
  DatingEvidence,
  DeliveryPlace,
  DeliveryType,
  DietaryPreference,
  ExamFinding,
  FamilyCondition,
  IdentityIn,
  LabTestIn,
  LabTestKind,
  LabTestStatus,
  LifestyleIn,
  MedicalIn,
  ObservationSource,
  ObstetricComplication,
  ObstetricIn,
  PregnancyIn,
  PregnancyOutcome,
  PregnancyStatus,
  PregnancyType,
  PreviousPregnancyIn,
  ReferralNeed,
  RegistrationIn,
  RegistrationSource,
  RiskStatus,
  TreatmentStatus,
} from "../api/client";
import { lmpTooOld } from "./dating";

// --- option lists ------------------------------------------------------------------

export const ANSWERS: Answer[] = ["YES", "NO", "UNKNOWN"];
export const AGE_OPTIONS: AgePrecision[] = ["EXACT_DOB", "YEAR_ONLY", "APPROXIMATE_AGE", "UNKNOWN"];
export const LANGUAGES = ["kn", "hi", "en", "te", "ta", "ur", "other"] as const;
export const PREGNANCY_STATUSES: PregnancyStatus[] = ["REPORTED", "AWAITING_CONFIRMATION", "CONFIRMED"];
export const CONFIRMATION_SOURCES: ConfirmationSource[] = [
  "HOSPITAL",
  "ULTRASOUND",
  "URINE_TEST",
  "BLOOD_TEST",
  "REPORTED_BY_MOTHER",
  "OTHER",
];
export const PREGNANCY_TYPES: PregnancyType[] = ["SINGLETON", "MULTIPLE", "UNKNOWN"];
export const REGISTRATION_SOURCES: RegistrationSource[] = [
  "WALK_IN",
  "ASHA_REFERRAL",
  "HOSPITAL_REFERRAL",
  "HEALTH_CAMP",
  "OTHER",
];
/** EDD sources anyone may record; scan/clinician sources need CONFIRM_DATING. */
export const EDD_EVIDENCE_REPORTED: DatingEvidence[] = ["SELF_REPORTED", "CARD_OR_DOCUMENT"];
export const EDD_EVIDENCE_CLINICAL: DatingEvidence[] = ["SCAN_REPORT", "CLINICIAN_ASSESSMENT"];
export const COMPLICATIONS: ObstetricComplication[] = [
  "GESTATIONAL_DIABETES",
  "PREGNANCY_INDUCED_HYPERTENSION",
  "PREECLAMPSIA",
  "ECLAMPSIA",
  "SEVERE_ANAEMIA",
  "POSTPARTUM_HAEMORRHAGE",
  "PRETERM_DELIVERY",
  "STILLBIRTH",
  "RECURRENT_MISCARRIAGE",
  "ECTOPIC_PREGNANCY",
  "OBSTRUCTED_LABOUR",
  "CONGENITAL_ANOMALY",
  "OTHER",
];
export const OUTCOMES: PregnancyOutcome[] = [
  "LIVE_BIRTH",
  "STILLBIRTH",
  "MISCARRIAGE",
  "ECTOPIC",
  "INDUCED_ABORTION",
  "OTHER",
  "UNKNOWN",
];
export const DELIVERY_TYPES: DeliveryType[] = ["VAGINAL", "ASSISTED_VAGINAL", "CAESAREAN", "NOT_APPLICABLE", "UNKNOWN"];
export const DELIVERY_PLACES: DeliveryPlace[] = [
  "GOVERNMENT_FACILITY",
  "PRIVATE_FACILITY",
  "HOME",
  "IN_TRANSIT",
  "OTHER",
  "UNKNOWN",
];
export const CONDITIONS: ConditionKind[] = [
  "DIABETES",
  "HYPERTENSION",
  "THYROID",
  "HEART_DISEASE",
  "KIDNEY_DISEASE",
  "RESPIRATORY",
  "TUBERCULOSIS",
  "EPILEPSY",
  "BLOOD_DISORDER",
  "OTHER",
];
export const TREATMENT_STATUSES: TreatmentStatus[] = ["ONGOING", "COMPLETED", "NOT_ON_TREATMENT", "UNKNOWN"];
export const ALLERGY_TYPES: AllergyType[] = ["MEDICATION", "FOOD", "OTHER"];
export const ALLERGY_SEVERITIES: AllergySeverity[] = ["MILD", "MODERATE", "SEVERE", "UNKNOWN"];
export const FAMILY_CONDITIONS: FamilyCondition[] = [
  "DIABETES",
  "HYPERTENSION",
  "HEART_DISEASE",
  "GENETIC_DISORDER",
  "CONGENITAL_DISORDER",
  "MULTIPLE_PREGNANCY",
  "OTHER",
];
export const DIETS: DietaryPreference[] = ["VEGETARIAN", "NON_VEGETARIAN", "EGGETARIAN", "VEGAN", "OTHER"];
export const EXAM_FINDINGS: ExamFinding[] = ["PRESENT", "ABSENT", "NOT_EXAMINED"];
export const OBSERVATION_SOURCES: ObservationSource[] = ["MEASURED_HERE", "OUTSIDE_RECORD", "REPORTED_BY_FAMILY"];
export const REFERRAL_NEEDS: ReferralNeed[] = ["YES", "NO", "PENDING"];
export const RISK_STATUSES: RiskStatus[] = ["NOT_ASSESSED", "LOW_RISK", "HIGH_RISK", "FURTHER_EVALUATION"];
export const LAB_TESTS: Exclude<LabTestKind, "OTHER">[] = [
  "HAEMOGLOBIN",
  "BLOOD_GROUP",
  "RH_FACTOR",
  "BLOOD_GLUCOSE",
  "URINE_EXAMINATION",
  "HIV",
  "SYPHILIS",
  "HEPATITIS_B",
  "THYROID_FUNCTION",
];
/** Results of these are restricted to clinical staff (server: SENSITIVE_TESTS). */
export const SENSITIVE_TESTS: ReadonlySet<LabTestKind> = new Set<LabTestKind>(["HIV", "SYPHILIS", "HEPATITIS_B"]);
export const LAB_STATUSES: LabTestStatus[] = ["NOT_DONE", "PENDING", "COMPLETED", "DECLINED", "UNKNOWN"];

// --- form state (strings for inputs; "" = not answered) ---------------------------------

type Opt<T> = T | "";

export interface IdentityForm {
  full_name: string;
  age_precision: Opt<AgePrecision>;
  date_of_birth: string;
  birth_year: string;
  reported_age_years: string;
  phone: string;
  alternate_phone: string;
  preferred_language: string;
  preferred_language_other: string;
  address_line: string;
  state: string;
  district: string;
  block: string;
  village: string;
  pin_code: string;
  emergency_contact_name: string;
  emergency_contact_relationship: string;
  emergency_contact_phone: string;
  rch_mcts_id: string;
  abha_id: string;
  mcp_card: Opt<Answer>;
  hospital_registration_number: string;
}

export interface PregnancyForm {
  pregnancy_status: Opt<PregnancyStatus>;
  confirmation_date: string;
  confirmation_source: Opt<ConfirmationSource>;
  lmp_date: string;
  edd: string;
  edd_evidence: DatingEvidence;
  pregnancy_type: PregnancyType;
  fetus_count: string;
  previously_registered: Opt<Answer>;
  registration_source: Opt<RegistrationSource>;
  registration_source_other: string;
}

export interface PreviousPregnancyForm {
  key: string;
  pregnancy_year: string;
  outcome: Opt<PregnancyOutcome>;
  outcome_other: string;
  delivery_date: string;
  weeks_at_delivery: string;
  delivery_type: Opt<DeliveryType>;
  delivery_place: Opt<DeliveryPlace>;
  complications: string;
  notes: string;
}

export interface ObstetricForm {
  gravida: string;
  para: string;
  living_children: string;
  abortions: string;
  gpla_unknown: boolean;
  complications: ObstetricComplication[];
  complications_other: string;
  previous_csection: Opt<Answer>;
  csection_count: string;
  last_csection_year: string;
  csection_notes: string;
}

export interface ConditionForm {
  answer: Opt<Answer>;
  condition_name: string;
  year_diagnosed: string;
  treatment_status: Opt<TreatmentStatus>;
  treating_provider: string;
  notes: string;
}

export interface SurgeryForm {
  key: string;
  surgery_name: string;
  surgery_year: string;
  details: string;
}

export interface MedicationForm {
  key: string;
  medicine_name: string;
  dosage: string;
  frequency: string;
  start_date: string;
  prescriber: string;
  notes: string;
}

export interface AllergyForm {
  key: string;
  allergy_type: AllergyType;
  allergen: string;
  reaction: string;
  severity: Opt<AllergySeverity>;
}

export interface FamilyForm {
  selected: boolean;
  relationship: string;
  notes: string;
}

export interface MedicalForm {
  conditions: Record<ConditionKind, ConditionForm>;
  previous_surgery: Opt<Answer>;
  surgeries: SurgeryForm[];
  previous_transfusion: Opt<Answer>;
  transfusion_when: string;
  transfusion_reason: string;
  medications: MedicationForm[];
  known_allergies: Opt<Answer>;
  allergies: AllergyForm[];
  family_history: Opt<Answer>;
  family: Record<FamilyCondition, FamilyForm>;
}

export interface LifestyleForm {
  dietary_preference: Opt<DietaryPreference>;
  nutritional_concerns: string;
  tobacco_exposure: Opt<Answer>;
  smoking: Opt<Answer>;
  alcohol: Opt<Answer>;
  occupation: string;
  nature_of_work: string;
  wellbeing_concern: Opt<Answer>;
  wellbeing_note: string;
  household_support: Opt<Answer>;
}

export interface LabForm {
  status: Opt<LabTestStatus>;
  test_date: string;
  result_text: string;
  unit: string;
}

export interface OtherLabForm extends LabForm {
  key: string;
  test_name: string;
}

export interface AssessmentForm {
  assessed_on: string;
  measured_on: string;
  source: ObservationSource;
  height_cm: string;
  weight_kg: string;
  systolic: string;
  diastolic: string;
  pulse: string;
  respiratory_rate: string;
  temperature_c: string;
  pallor: Opt<ExamFinding>;
  pedal_oedema: Opt<ExamFinding>;
  jaundice: Opt<ExamFinding>;
  other_findings: string;
  clinical_notes: string;
  labs: Record<Exclude<LabTestKind, "OTHER">, LabForm>;
  other_labs: OtherLabForm[];
  ultrasound_done: Opt<Answer>;
  ultrasound_date: string;
  ultrasound_weeks: string;
  ultrasound_days: string;
  ultrasound_notes: string;
  risk_factors: string;
  referral_required: Opt<ReferralNeed>;
  referral_reason: string;
  referral_facility: string;
  follow_up_recommendation: string;
  risk_status: RiskStatus;
  risk_note: string;
}

export interface AssignmentForm {
  coordinator_staff_user_id: string;
  doctor_staff_user_id: string;
  nurse_staff_user_id: string;
  asha_staff_user_id: string;
  anganwadi_worker_name: string;
  preferred_delivery_facility: string;
  referral_facility: string;
}

/** A mother already on record (new pregnancy; her identity is not edited). */
export interface ExistingPerson {
  id: string;
  full_name: string;
  facility_id: string;
}

export interface RegistrationForm {
  /** Bumped if the shape changes, so an old draft can be recognised. */
  schema: 1;
  facility_id: string;
  existing_person: ExistingPerson | null;
  identity: IdentityForm;
  pregnancy: PregnancyForm;
  obstetric: ObstetricForm;
  previous_pregnancies: PreviousPregnancyForm[];
  medical: MedicalForm;
  lifestyle: LifestyleForm;
  assessment: AssessmentForm;
  assignment: AssignmentForm;
}

export interface FormContext {
  /** Today as YYYY-MM-DD (injected so tests are deterministic). */
  today: string;
  canAssess: boolean;
  canSetRisk: boolean;
  canConfirmDating: boolean;
}

let keyCounter = 0;
export function newKey(): string {
  keyCounter += 1;
  return `k${Date.now().toString(36)}${keyCounter}`;
}

function record<K extends string, V>(keys: readonly K[], make: () => V): Record<K, V> {
  return Object.fromEntries(keys.map((k) => [k, make()])) as Record<K, V>;
}

export const emptyLab = (): LabForm => ({ status: "", test_date: "", result_text: "", unit: "" });
export const emptyOtherLab = (): OtherLabForm => ({ ...emptyLab(), key: newKey(), test_name: "" });
export const emptyPreviousPregnancy = (): PreviousPregnancyForm => ({
  key: newKey(),
  pregnancy_year: "",
  outcome: "",
  outcome_other: "",
  delivery_date: "",
  weeks_at_delivery: "",
  delivery_type: "",
  delivery_place: "",
  complications: "",
  notes: "",
});
export const emptySurgery = (): SurgeryForm => ({ key: newKey(), surgery_name: "", surgery_year: "", details: "" });
export const emptyMedication = (): MedicationForm => ({
  key: newKey(),
  medicine_name: "",
  dosage: "",
  frequency: "",
  start_date: "",
  prescriber: "",
  notes: "",
});
export const emptyAllergy = (): AllergyForm => ({ key: newKey(), allergy_type: "MEDICATION", allergen: "", reaction: "", severity: "" });

export function emptyAssessment(): AssessmentForm {
  return {
    assessed_on: "",
    measured_on: "",
    source: "MEASURED_HERE",
    height_cm: "",
    weight_kg: "",
    systolic: "",
    diastolic: "",
    pulse: "",
    respiratory_rate: "",
    temperature_c: "",
    pallor: "",
    pedal_oedema: "",
    jaundice: "",
    other_findings: "",
    clinical_notes: "",
    labs: record(LAB_TESTS, emptyLab),
    other_labs: [],
    ultrasound_done: "",
    ultrasound_date: "",
    ultrasound_weeks: "",
    ultrasound_days: "",
    ultrasound_notes: "",
    risk_factors: "",
    referral_required: "",
    referral_reason: "",
    referral_facility: "",
    follow_up_recommendation: "",
    risk_status: "NOT_ASSESSED",
    risk_note: "",
  };
}

export function emptyForm(facilityId = ""): RegistrationForm {
  return {
    schema: 1,
    facility_id: facilityId,
    existing_person: null,
    identity: {
      full_name: "",
      age_precision: "",
      date_of_birth: "",
      birth_year: "",
      reported_age_years: "",
      phone: "",
      alternate_phone: "",
      preferred_language: "",
      preferred_language_other: "",
      address_line: "",
      state: "",
      district: "",
      block: "",
      village: "",
      pin_code: "",
      emergency_contact_name: "",
      emergency_contact_relationship: "",
      emergency_contact_phone: "",
      rch_mcts_id: "",
      abha_id: "",
      mcp_card: "",
      hospital_registration_number: "",
    },
    pregnancy: {
      pregnancy_status: "",
      confirmation_date: "",
      confirmation_source: "",
      lmp_date: "",
      edd: "",
      edd_evidence: "SELF_REPORTED",
      pregnancy_type: "UNKNOWN",
      fetus_count: "",
      previously_registered: "",
      registration_source: "",
      registration_source_other: "",
    },
    obstetric: {
      gravida: "",
      para: "",
      living_children: "",
      abortions: "",
      gpla_unknown: false,
      complications: [],
      complications_other: "",
      previous_csection: "",
      csection_count: "",
      last_csection_year: "",
      csection_notes: "",
    },
    previous_pregnancies: [],
    medical: {
      conditions: record(CONDITIONS, () => ({
        answer: "" as Opt<Answer>,
        condition_name: "",
        year_diagnosed: "",
        treatment_status: "" as Opt<TreatmentStatus>,
        treating_provider: "",
        notes: "",
      })),
      previous_surgery: "",
      surgeries: [],
      previous_transfusion: "",
      transfusion_when: "",
      transfusion_reason: "",
      medications: [],
      known_allergies: "",
      allergies: [],
      family_history: "",
      family: record(FAMILY_CONDITIONS, () => ({ selected: false, relationship: "", notes: "" })),
    },
    lifestyle: {
      dietary_preference: "",
      nutritional_concerns: "",
      tobacco_exposure: "",
      smoking: "",
      alcohol: "",
      occupation: "",
      nature_of_work: "",
      wellbeing_concern: "",
      wellbeing_note: "",
      household_support: "",
    },
    assessment: emptyAssessment(),
    assignment: {
      coordinator_staff_user_id: "",
      doctor_staff_user_id: "",
      nurse_staff_user_id: "",
      asha_staff_user_id: "",
      anganwadi_worker_name: "",
      preferred_delivery_facility: "",
      referral_facility: "",
    },
  };
}

/** A draft's data merged over an empty form, so a field added later never
 * arrives undefined. Returns null for data that is not a registration form. */
export function formFromDraft(data: unknown, facilityId: string): RegistrationForm | null {
  if (!data || typeof data !== "object" || (data as { schema?: unknown }).schema !== 1) return null;
  const d = data as Partial<RegistrationForm>;
  const base = emptyForm(facilityId);
  const a = d.assessment ?? base.assessment;
  return {
    ...base,
    ...d,
    schema: 1,
    facility_id: d.facility_id || facilityId,
    identity: { ...base.identity, ...d.identity },
    pregnancy: { ...base.pregnancy, ...d.pregnancy },
    obstetric: { ...base.obstetric, ...d.obstetric },
    previous_pregnancies: d.previous_pregnancies ?? [],
    medical: {
      ...base.medical,
      ...d.medical,
      conditions: { ...base.medical.conditions, ...d.medical?.conditions },
      family: { ...base.medical.family, ...d.medical?.family },
    },
    lifestyle: { ...base.lifestyle, ...d.lifestyle },
    assessment: { ...base.assessment, ...a, labs: { ...base.assessment.labs, ...a.labs } },
    assignment: { ...base.assignment, ...d.assignment },
  };
}

/** Draft label: the mother's name, or "" for the caller to replace with "Unnamed draft". */
export function draftLabel(form: RegistrationForm): string {
  return (form.existing_person?.full_name ?? form.identity.full_name).trim().slice(0, 200);
}

// --- small helpers -------------------------------------------------------------------

const txt = (v: string): string | null => {
  const s = v.trim();
  return s === "" ? null : s;
};
const opt = <T extends string>(v: T | ""): T | null => (v === "" ? null : v);
const num = (v: string): number | null => {
  const s = v.trim();
  if (s === "") return null;
  const n = Number(s);
  return Number.isFinite(n) ? n : null;
};

/** "+91 98xxx xxxxx" -> "+9198xxxxxxxx"; mirrors normalise_phone on the server.
 * Returns null for empty input and throws on an invalid number. */
export function normalisePhone(value: string): string | null {
  const raw = value.trim();
  if (!raw) return null;
  let digits = raw.replace(/\D/g, "");
  if (raw.startsWith("+") && !raw.startsWith("+91")) {
    if (digits.length < 8 || digits.length > 15) throw new Error("reg.err.phoneForeign");
    return `+${digits}`;
  }
  if (digits.startsWith("91") && digits.length === 12) digits = digits.slice(2);
  else if (digits.startsWith("0") && digits.length === 11) digits = digits.slice(1);
  if (!/^[6-9]\d{9}$/.test(digits)) throw new Error("reg.err.phone");
  return `+91${digits}`;
}

/** BMI as a plain number (kg / m²), one decimal; null when either value is missing.
 * Shown only as a calculated figure: no category, no interpretation. */
export function calculatedBmi(heightCm: string, weightKg: string): number | null {
  const h = num(heightCm);
  const w = num(weightKg);
  if (h === null || w === null || h <= 0 || w <= 0) return null;
  const m = h / 100;
  return Math.round((w / (m * m)) * 10) / 10;
}

// --- validation ----------------------------------------------------------------------

export interface FieldError {
  key: string;
  params?: Record<string, string | number>;
}
export type StepErrors = Record<string, FieldError>;

export const STEP_COUNT = 6;

function isInt(v: string): boolean {
  return /^-?\d+$/.test(v.trim());
}

class Checker {
  errors: StepErrors = {};
  constructor(private ctx: FormContext) {}
  set(path: string, key: string, params?: Record<string, string | number>) {
    if (!this.errors[path]) this.errors[path] = { key, params };
  }
  required(path: string, value: string) {
    if (value.trim() === "") this.set(path, "reg.err.required");
  }
  date(path: string, value: string, notFuture = true) {
    if (!value) return;
    if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) this.set(path, "reg.err.date");
    else if (notFuture && value > this.ctx.today) this.set(path, "reg.err.future");
  }
  intRange(path: string, value: string, min: number, max: number) {
    if (value.trim() === "") return;
    const n = Number(value);
    if (!isInt(value) || n < min || n > max) this.set(path, "reg.err.range", { min, max });
  }
  numRange(path: string, value: string, min: number, max: number) {
    if (value.trim() === "") return;
    const n = Number(value);
    if (!Number.isFinite(n) || n < min || n > max) this.set(path, "reg.err.range", { min, max });
  }
  year(path: string, value: string, min: number) {
    this.intRange(path, value, min, Number(this.ctx.today.slice(0, 4)));
  }
  phone(path: string, value: string) {
    try {
      normalisePhone(value);
    } catch (e) {
      this.set(path, (e as Error).message);
    }
  }
}

function validateIdentity(c: Checker, f: RegistrationForm) {
  if (f.existing_person) return;
  const i = f.identity;
  c.required("identity.full_name", i.full_name);
  c.required("identity.age_precision", i.age_precision);
  if (i.age_precision === "EXACT_DOB") {
    c.required("identity.date_of_birth", i.date_of_birth);
    c.date("identity.date_of_birth", i.date_of_birth);
  }
  if (i.age_precision === "YEAR_ONLY") {
    c.required("identity.birth_year", i.birth_year);
    c.year("identity.birth_year", i.birth_year, 1940);
  }
  if (i.age_precision === "APPROXIMATE_AGE") {
    c.required("identity.reported_age_years", i.reported_age_years);
    c.intRange("identity.reported_age_years", i.reported_age_years, 8, 70);
  }
  c.phone("identity.phone", i.phone);
  c.phone("identity.alternate_phone", i.alternate_phone);
  c.phone("identity.emergency_contact_phone", i.emergency_contact_phone);
  try {
    const a = normalisePhone(i.phone);
    if (a && a === normalisePhone(i.alternate_phone)) c.set("identity.alternate_phone", "reg.err.samePhone");
  } catch {
    /* reported above */
  }
  if (i.pin_code.trim() && !/^[1-9]\d{5}$/.test(i.pin_code.trim())) c.set("identity.pin_code", "reg.err.pin");
  if (i.preferred_language === "other") c.required("identity.preferred_language_other", i.preferred_language_other);
}

function validatePregnancy(c: Checker, f: RegistrationForm, ctx: FormContext) {
  const p = f.pregnancy;
  c.required("pregnancy.pregnancy_status", p.pregnancy_status);
  c.required("pregnancy.registration_source", p.registration_source);
  if (p.registration_source === "OTHER") c.required("pregnancy.registration_source_other", p.registration_source_other);
  c.date("pregnancy.confirmation_date", p.confirmation_date);
  c.date("pregnancy.lmp_date", p.lmp_date);
  if (p.lmp_date && lmpTooOld(p.lmp_date, ctx.today)) c.set("pregnancy.lmp_date", "reg.err.lmpTooOld");
  c.date("pregnancy.edd", p.edd, false);
  if (p.pregnancy_type === "MULTIPLE") {
    c.required("pregnancy.fetus_count", p.fetus_count);
    c.intRange("pregnancy.fetus_count", p.fetus_count, 2, 6);
  }
  if (p.edd && EDD_EVIDENCE_CLINICAL.includes(p.edd_evidence) && !ctx.canConfirmDating) {
    c.set("pregnancy.edd_evidence", "reg.err.clinicalEvidence");
  }
}

function validateObstetric(c: Checker, f: RegistrationForm) {
  const o = f.obstetric;
  if (!o.gpla_unknown) {
    for (const k of ["gravida", "para", "living_children", "abortions"] as const) c.intRange(`obstetric.${k}`, o[k], 0, 20);
  }
  if (o.complications.includes("OTHER")) c.required("obstetric.complications_other", o.complications_other);
  if (o.previous_csection === "YES") {
    c.required("obstetric.csection_count", o.csection_count);
    c.intRange("obstetric.csection_count", o.csection_count, 1, 10);
    c.year("obstetric.last_csection_year", o.last_csection_year, 1960);
  }
  f.previous_pregnancies.forEach((pp, n) => {
    const at = `previous.${n}`;
    c.required(`${at}.outcome`, pp.outcome);
    if (pp.outcome === "OTHER") c.required(`${at}.outcome_other`, pp.outcome_other);
    c.year(`${at}.pregnancy_year`, pp.pregnancy_year, 1960);
    c.date(`${at}.delivery_date`, pp.delivery_date);
    c.intRange(`${at}.weeks_at_delivery`, pp.weeks_at_delivery, 1, 45);
  });
}

function validateMedical(c: Checker, f: RegistrationForm) {
  const m = f.medical;
  for (const kind of CONDITIONS) {
    const cond = m.conditions[kind];
    if (cond.answer !== "YES") continue;
    if (kind === "OTHER") c.required("medical.conditions.OTHER.condition_name", cond.condition_name);
    c.year(`medical.conditions.${kind}.year_diagnosed`, cond.year_diagnosed, 1950);
  }
  if (m.previous_surgery === "YES") {
    m.surgeries.forEach((s, n) => {
      c.required(`medical.surgeries.${n}.surgery_name`, s.surgery_name);
      c.year(`medical.surgeries.${n}.surgery_year`, s.surgery_year, 1950);
    });
  }
  m.medications.forEach((med, n) => {
    c.required(`medical.medications.${n}.medicine_name`, med.medicine_name);
    c.date(`medical.medications.${n}.start_date`, med.start_date);
  });
  if (m.known_allergies === "YES") {
    if (m.allergies.length === 0) c.set("medical.known_allergies", "reg.err.allergyNeeded");
    m.allergies.forEach((a, n) => c.required(`medical.allergies.${n}.allergen`, a.allergen));
  }
  if (m.family_history === "YES" && m.family.OTHER.selected) c.required("medical.family.OTHER.notes", m.family.OTHER.notes);
}

/** Step 5 rules. Exported for the "Complete initial assessment" form. */
export function validateAssessment(a: AssessmentForm, ctx: FormContext): StepErrors {
  const c = new Checker(ctx);
  c.date("assessment.assessed_on", a.assessed_on);
  c.date("assessment.measured_on", a.measured_on);
  c.numRange("assessment.height_cm", a.height_cm, 100, 220);
  c.numRange("assessment.weight_kg", a.weight_kg, 20, 200);
  c.intRange("assessment.systolic", a.systolic, 50, 260);
  c.intRange("assessment.diastolic", a.diastolic, 30, 160);
  if ((a.systolic.trim() === "") !== (a.diastolic.trim() === "")) {
    c.set(a.systolic.trim() === "" ? "assessment.systolic" : "assessment.diastolic", "reg.err.bpBoth");
  }
  c.intRange("assessment.pulse", a.pulse, 30, 220);
  c.intRange("assessment.respiratory_rate", a.respiratory_rate, 5, 60);
  c.numRange("assessment.temperature_c", a.temperature_c, 30, 45);
  for (const test of LAB_TESTS) c.date(`assessment.labs.${test}.test_date`, a.labs[test].test_date);
  a.other_labs.forEach((l, n) => {
    c.required(`assessment.other_labs.${n}.test_name`, l.test_name);
    c.required(`assessment.other_labs.${n}.status`, l.status);
    c.date(`assessment.other_labs.${n}.test_date`, l.test_date);
  });
  if (a.ultrasound_done === "YES") {
    c.date("assessment.ultrasound_date", a.ultrasound_date);
    c.intRange("assessment.ultrasound_weeks", a.ultrasound_weeks, 0, 44);
    c.intRange("assessment.ultrasound_days", a.ultrasound_days, 0, 6);
  }
  if (a.referral_required === "YES") c.required("assessment.referral_reason", a.referral_reason);
  return c.errors;
}

/** Errors for one step (1..6). Continue checks only the current step. */
export function validateStep(step: number, form: RegistrationForm, ctx: FormContext): StepErrors {
  const c = new Checker(ctx);
  switch (step) {
    case 1:
      validateIdentity(c, form);
      break;
    case 2:
      validatePregnancy(c, form, ctx);
      break;
    case 3:
      validateObstetric(c, form);
      break;
    case 4:
      validateMedical(c, form);
      break;
    case 5:
      return ctx.canAssess ? validateAssessment(form.assessment, ctx) : {};
    case 6:
      c.required("facility_id", form.facility_id);
      break;
  }
  return c.errors;
}

/** The first step with an error, or null when the whole form can be sent. */
export function firstInvalidStep(form: RegistrationForm, ctx: FormContext): number | null {
  for (let s = 1; s <= STEP_COUNT; s++) {
    if (Object.keys(validateStep(s, form, ctx)).length > 0) return s;
  }
  return null;
}

// --- payload -------------------------------------------------------------------------

function stripNulls<T extends object>(o: T): T {
  return Object.fromEntries(Object.entries(o).filter(([, v]) => v !== null && v !== undefined)) as T;
}

function identityPayload(i: IdentityForm): IdentityIn {
  const precision = (i.age_precision || "UNKNOWN") as AgePrecision;
  return stripNulls({
    full_name: i.full_name.trim(),
    age_precision: precision,
    date_of_birth: precision === "EXACT_DOB" ? txt(i.date_of_birth) : null,
    birth_year: precision === "YEAR_ONLY" ? num(i.birth_year) : null,
    reported_age_years: precision === "APPROXIMATE_AGE" ? num(i.reported_age_years) : null,
    phone: normalisePhone(i.phone),
    alternate_phone: normalisePhone(i.alternate_phone),
    preferred_language: txt(i.preferred_language),
    preferred_language_other: i.preferred_language === "other" ? txt(i.preferred_language_other) : null,
    address_line: txt(i.address_line),
    state: txt(i.state),
    district: txt(i.district),
    block: txt(i.block),
    village: txt(i.village),
    pin_code: txt(i.pin_code),
    emergency_contact_name: txt(i.emergency_contact_name),
    emergency_contact_relationship: txt(i.emergency_contact_relationship),
    emergency_contact_phone: normalisePhone(i.emergency_contact_phone),
    rch_mcts_id: txt(i.rch_mcts_id),
    abha_id: txt(i.abha_id),
    mcp_card: opt(i.mcp_card),
    hospital_registration_number: txt(i.hospital_registration_number),
  });
}

function pregnancyPayload(p: PregnancyForm): PregnancyIn {
  const edd = txt(p.edd);
  return stripNulls({
    pregnancy_status: p.pregnancy_status as PregnancyStatus,
    confirmation_date: txt(p.confirmation_date),
    confirmation_source: opt(p.confirmation_source),
    lmp_date: txt(p.lmp_date),
    edd,
    edd_evidence: edd ? p.edd_evidence : "SELF_REPORTED",
    pregnancy_type: p.pregnancy_type,
    fetus_count: p.pregnancy_type === "MULTIPLE" ? num(p.fetus_count) : null,
    previously_registered: opt(p.previously_registered),
    registration_source: p.registration_source as RegistrationSource,
    registration_source_other: p.registration_source === "OTHER" ? txt(p.registration_source_other) : null,
  });
}

function obstetricPayload(o: ObstetricForm): ObstetricIn | null {
  const csection = o.previous_csection === "YES";
  const out = stripNulls({
    gravida: o.gpla_unknown ? null : num(o.gravida),
    para: o.gpla_unknown ? null : num(o.para),
    living_children: o.gpla_unknown ? null : num(o.living_children),
    abortions: o.gpla_unknown ? null : num(o.abortions),
    complications_other: o.complications.includes("OTHER") ? txt(o.complications_other) : null,
    previous_csection: opt(o.previous_csection),
    csection_count: csection ? num(o.csection_count) : null,
    last_csection_year: csection ? num(o.last_csection_year) : null,
    csection_notes: csection ? txt(o.csection_notes) : null,
  }) as ObstetricIn;
  const empty = Object.keys(out).length === 0 && !o.gpla_unknown && o.complications.length === 0;
  if (empty) return null;
  return { ...out, gpla_unknown: o.gpla_unknown, complications: o.complications };
}

function previousPayload(pp: PreviousPregnancyForm): PreviousPregnancyIn {
  return stripNulls({
    pregnancy_year: num(pp.pregnancy_year),
    outcome: pp.outcome as PregnancyOutcome,
    outcome_other: pp.outcome === "OTHER" ? txt(pp.outcome_other) : null,
    delivery_date: txt(pp.delivery_date),
    weeks_at_delivery: num(pp.weeks_at_delivery),
    delivery_type: opt(pp.delivery_type),
    delivery_place: opt(pp.delivery_place),
    complications: txt(pp.complications),
    notes: txt(pp.notes),
  });
}

function medicalPayload(m: MedicalForm): MedicalIn | null {
  const conditions = CONDITIONS.filter((k) => m.conditions[k].answer !== "").map((k) => {
    const c = m.conditions[k];
    const yes = c.answer === "YES";
    return stripNulls({
      condition: k,
      answer: c.answer as Answer,
      condition_name: k === "OTHER" ? txt(c.condition_name) : null,
      year_diagnosed: yes ? num(c.year_diagnosed) : null,
      treatment_status: yes ? opt(c.treatment_status) : null,
      treating_provider: yes ? txt(c.treating_provider) : null,
      notes: yes ? txt(c.notes) : null,
    });
  });
  const surgeries =
    m.previous_surgery === "YES"
      ? m.surgeries.map((s) => stripNulls({ surgery_name: s.surgery_name.trim(), surgery_year: num(s.surgery_year), details: txt(s.details) }))
      : [];
  const transfusion = m.previous_transfusion === "YES";
  const medications = m.medications.map((x) =>
    stripNulls({
      medicine_name: x.medicine_name.trim(),
      dosage: txt(x.dosage),
      frequency: txt(x.frequency),
      start_date: txt(x.start_date),
      prescriber: txt(x.prescriber),
      notes: txt(x.notes),
    }),
  );
  const allergies =
    m.known_allergies === "YES"
      ? m.allergies.map((a) =>
          stripNulls({ allergy_type: a.allergy_type, allergen: a.allergen.trim(), reaction: txt(a.reaction), severity: opt(a.severity) }),
        )
      : [];
  const family =
    m.family_history === "YES"
      ? FAMILY_CONDITIONS.filter((k) => m.family[k].selected).map((k) =>
          stripNulls({ condition: k, relationship: txt(m.family[k].relationship), notes: txt(m.family[k].notes) }),
        )
      : [];
  const out: MedicalIn = stripNulls({
    previous_surgery: opt(m.previous_surgery),
    previous_transfusion: opt(m.previous_transfusion),
    transfusion_when: transfusion ? txt(m.transfusion_when) : null,
    transfusion_reason: transfusion ? txt(m.transfusion_reason) : null,
    known_allergies: opt(m.known_allergies),
    family_history: opt(m.family_history),
  });
  const lists = { conditions, surgeries, medications, allergies, family };
  const empty = Object.keys(out).length === 0 && Object.values(lists).every((l) => l.length === 0);
  return empty ? null : { ...out, ...lists };
}

function lifestylePayload(l: LifestyleForm): LifestyleIn | null {
  const out = stripNulls({
    dietary_preference: opt(l.dietary_preference),
    nutritional_concerns: txt(l.nutritional_concerns),
    tobacco_exposure: opt(l.tobacco_exposure),
    smoking: opt(l.smoking),
    alcohol: opt(l.alcohol),
    occupation: txt(l.occupation),
    nature_of_work: txt(l.nature_of_work),
    wellbeing_concern: opt(l.wellbeing_concern),
    wellbeing_note: txt(l.wellbeing_note),
    household_support: opt(l.household_support),
  });
  return Object.keys(out).length === 0 ? null : out;
}

function labPayload(test: LabTestKind, l: LabForm, testName: string | null = null): LabTestIn {
  const completed = l.status === "COMPLETED";
  return stripNulls({
    test,
    test_name: testName,
    status: l.status as LabTestStatus,
    test_date: txt(l.test_date),
    result_text: completed ? txt(l.result_text) : null,
    unit: completed ? txt(l.unit) : null,
  });
}

/** The assessment body, or null when nothing was entered. `skipTests` leaves
 * out tests already on record (they are updated one by one instead). */
export function assessmentPayload(
  a: AssessmentForm,
  opts: { canSetRisk: boolean; skipTests?: ReadonlySet<LabTestKind> },
): AssessmentIn | null {
  const vitals = stripNulls({
    height_cm: num(a.height_cm),
    weight_kg: num(a.weight_kg),
    systolic: num(a.systolic),
    diastolic: num(a.diastolic),
    pulse: num(a.pulse),
    respiratory_rate: num(a.respiratory_rate),
    temperature_c: num(a.temperature_c),
  });
  const hasVitals = Object.keys(vitals).length > 0;
  const labs: LabTestIn[] = [
    ...LAB_TESTS.filter((t) => a.labs[t].status !== "" && !opts.skipTests?.has(t)).map((t) => labPayload(t, a.labs[t])),
    ...a.other_labs.filter((l) => l.status !== "").map((l) => labPayload("OTHER", l, txt(l.test_name))),
  ];
  const scan = a.ultrasound_done === "YES";
  const referral = a.referral_required === "YES" || a.referral_required === "PENDING";
  const body: AssessmentIn = stripNulls({
    assessed_on: txt(a.assessed_on),
    pallor: opt(a.pallor),
    pedal_oedema: opt(a.pedal_oedema),
    jaundice: opt(a.jaundice),
    other_findings: txt(a.other_findings),
    clinical_notes: txt(a.clinical_notes),
    ultrasound_done: opt(a.ultrasound_done),
    ultrasound_date: scan ? txt(a.ultrasound_date) : null,
    ultrasound_weeks: scan ? num(a.ultrasound_weeks) : null,
    ultrasound_days: scan ? num(a.ultrasound_days) : null,
    ultrasound_notes: scan ? txt(a.ultrasound_notes) : null,
    risk_factors: txt(a.risk_factors),
    referral_required: opt(a.referral_required),
    referral_reason: referral ? txt(a.referral_reason) : null,
    referral_facility: referral ? txt(a.referral_facility) : null,
    follow_up_recommendation: txt(a.follow_up_recommendation),
  });
  const risk = opts.canSetRisk && a.risk_status !== "NOT_ASSESSED";
  const hasContent = Object.keys(body).length > 0 || hasVitals || labs.length > 0;
  if (!hasContent && !risk) return null;
  return {
    ...body,
    ...(hasVitals ? { vitals: { ...vitals, source: a.source, ...(txt(a.measured_on) ? { measured_on: a.measured_on } : {}) } } : {}),
    labs,
    ...(risk ? { risk_status: a.risk_status, risk_note: txt(a.risk_note) } : {}),
  };
}

export function assignmentPayload(a: AssignmentForm): AssignmentIn | null {
  const out = stripNulls({
    coordinator_staff_user_id: txt(a.coordinator_staff_user_id),
    doctor_staff_user_id: txt(a.doctor_staff_user_id),
    nurse_staff_user_id: txt(a.nurse_staff_user_id),
    asha_staff_user_id: txt(a.asha_staff_user_id),
    anganwadi_worker_name: txt(a.anganwadi_worker_name),
    preferred_delivery_facility: txt(a.preferred_delivery_facility),
    referral_facility: txt(a.referral_facility),
  });
  return Object.keys(out).length === 0 ? null : out;
}

/** The POST /registrations body. Call only after the form validates.
 * Clinical sections are never sent by a role that may not record them. */
export function toRegistrationPayload(form: RegistrationForm, ctx: FormContext, draftId: string | null): RegistrationIn {
  return stripNulls({
    facility_id: form.facility_id,
    existing_person_id: form.existing_person?.id ?? null,
    draft_id: draftId,
    identity: form.existing_person ? null : identityPayload(form.identity),
    pregnancy: pregnancyPayload(form.pregnancy),
    obstetric: obstetricPayload(form.obstetric),
    previous_pregnancies: form.previous_pregnancies.map(previousPayload),
    medical: medicalPayload(form.medical),
    lifestyle: ctx.canAssess ? lifestylePayload(form.lifestyle) : null,
    assessment: ctx.canAssess ? assessmentPayload(form.assessment, { canSetRisk: ctx.canSetRisk }) : null,
    assignment: assignmentPayload(form.assignment),
  });
}

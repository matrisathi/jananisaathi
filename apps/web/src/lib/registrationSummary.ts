// Turns the server's registration summary (records as plain objects) into
// readable rows for the pregnancy record's Registration tab, and builds the
// "update assessment" form from what is already recorded. Pure, so tested.
import { emptyAssessment, type AssessmentForm } from "./registrationForm";
import { formatDate, formatDateTime } from "./format";

type T = (key: string, params?: Record<string, unknown>) => string;
export type RecordLike = Record<string, unknown>;

/** Which `reg.enum.<group>` translates a field's stored value. */
const ENUM_GROUP: Record<string, string> = {
  age_precision: "age",
  preferred_language: "language",
  mcp_card: "answer",
  pregnancy_status: "pregStatus",
  confirmation_source: "confSource",
  pregnancy_type: "pregType",
  previously_registered: "answer",
  registration_source: "regSource",
  previous_csection: "answer",
  outcome: "outcome",
  delivery_type: "deliveryType",
  delivery_place: "deliveryPlace",
  condition: "condition",
  answer: "answer",
  treatment_status: "treatment",
  allergy_type: "allergyType",
  severity: "severity",
  previous_surgery: "answer",
  previous_transfusion: "answer",
  known_allergies: "answer",
  family_history: "answer",
  dietary_preference: "diet",
  tobacco_exposure: "answer",
  smoking: "answer",
  alcohol: "answer",
  wellbeing_concern: "answer",
  household_support: "answer",
  pallor: "exam",
  pedal_oedema: "exam",
  jaundice: "exam",
  ultrasound_done: "answer",
  referral_required: "referral",
  edd_evidence: "evidence",
  complications: "complication",
};

/** Internal or structural fields that are never shown as rows. */
const HIDDEN = new Set([
  "id",
  "version",
  "created_at",
  "updated_at",
  "person_id",
  "episode_id",
  "facility_id",
  "mother_person_id",
  "registering_facility_id",
  "entered_in_error_at",
  "entered_in_error_reason",
  "phones",
  "status",
  "maternal_record_id",
  "recorded_at",
  "recorded_by_name",
]);
const SHOWN_IDS = new Set(["rch_mcts_id", "abha_id"]);

export function isShownKey(key: string): boolean {
  if (HIDDEN.has(key)) return false;
  if (key.endsWith("_staff_user_id") || key.endsWith("_by_staff_user_id")) return false;
  if (key.endsWith("_id") && !SHOWN_IDS.has(key)) return false;
  return true;
}

const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;
const ISO_DATETIME = /^\d{4}-\d{2}-\d{2}T/;

export function displayValue(key: string, value: unknown, t: T, groupOverride?: Record<string, string>): string | null {
  if (value === null || value === undefined || value === "") return null;
  const group = groupOverride?.[key] ?? ENUM_GROUP[key];
  if (Array.isArray(value)) {
    const parts = value.map((v) => displayValue(key, v, t, groupOverride)).filter((v): v is string => !!v);
    return parts.length ? parts.join(", ") : null;
  }
  if (typeof value === "boolean") return t(`reg.enum.answer.${value ? "YES" : "NO"}`);
  if (typeof value === "string") {
    if (group) return t(`reg.enum.${group}.${value}`);
    if (ISO_DATETIME.test(value)) return formatDateTime(value);
    if (ISO_DATE.test(value)) return formatDate(value);
    return value;
  }
  if (typeof value === "number") return String(value);
  return null;
}

export interface SummaryRow {
  key: string;
  label: string;
  value: string;
}

/** Rows for one record: recorded values only, in the record's own order. */
export function recordRows(
  record: RecordLike | null | undefined,
  t: T,
  hasLabel: (key: string) => boolean,
  opts: { groupOverride?: Record<string, string>; only?: readonly string[] } = {},
): SummaryRow[] {
  if (!record) return [];
  const keys = opts.only ?? Object.keys(record);
  const rows: SummaryRow[] = [];
  for (const key of keys) {
    if (!isShownKey(key)) continue;
    const value = displayValue(key, record[key], t, opts.groupOverride);
    if (value === null) continue;
    const labelKey = `reg.f.${key}`;
    rows.push({ key, label: hasLabel(labelKey) ? t(labelKey) : humanise(key), value });
  }
  return rows;
}

export function humanise(key: string): string {
  const s = key.replace(/_name$/, "").replace(/_/g, " ");
  return s.charAt(0).toUpperCase() + s.slice(1);
}

const str = (v: unknown): string => (v === null || v === undefined ? "" : String(v));

/** The update form, pre-filled with the recorded assessment: the server
 * replaces every assessment field on save, so starting empty would erase
 * what is there. Vitals start empty (each save adds new measurements) and
 * tests already recorded are left out (they are updated one by one). */
export function assessmentFormFromSummary(assessment: RecordLike | null | undefined): AssessmentForm {
  const form = emptyAssessment();
  if (!assessment) return form;
  const copy = [
    "assessed_on",
    "pallor",
    "pedal_oedema",
    "jaundice",
    "other_findings",
    "clinical_notes",
    "ultrasound_done",
    "ultrasound_date",
    "ultrasound_weeks",
    "ultrasound_days",
    "ultrasound_notes",
    "risk_factors",
    "referral_required",
    "referral_reason",
    "referral_facility",
    "follow_up_recommendation",
  ] as const;
  const out: AssessmentForm = { ...form };
  for (const key of copy) (out as unknown as Record<string, string>)[key] = str(assessment[key]);
  return out;
}

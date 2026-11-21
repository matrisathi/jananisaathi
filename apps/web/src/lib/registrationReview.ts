// Builds the wizard's Review screen: the six sections with what was entered,
// "not recorded" (value null) for empty optional fields, and where each part
// came from. Pure (takes `t`), so it is unit-tested.

import { calculatedBmi, CONDITIONS, FAMILY_CONDITIONS, LAB_TESTS, SENSITIVE_TESTS, type FormContext, type RegistrationForm } from "./registrationForm";
import { eddFromLmp, gestationalAge } from "./dating";
import { formatDate } from "./format";

export type Provenance = "reported" | "staff" | "awaiting";

export interface ReviewRow {
  label: string;
  /** null = not recorded. */
  value: string | null;
  provenance?: Provenance;
}

export interface ReviewSection {
  step: number;
  title: string;
  provenance: Provenance[];
  rows: ReviewRow[];
  /** Shown instead of rows (e.g. assessment left for a clinician). */
  note?: string;
}

type T = (key: string, params?: Record<string, unknown>) => string;

export interface ReviewLookups {
  facilityName: (id: string) => string;
  staffName: (id: string) => string;
}

export function buildReview(form: RegistrationForm, ctx: FormContext, t: T, look: ReviewLookups): ReviewSection[] {
  const e = (group: string, v: string) => (v ? t(`reg.enum.${group}.${v}`) : null);
  const s = (v: string) => (v.trim() ? v.trim() : null);
  const d = (v: string) => (v ? formatDate(v) : null);
  const row = (key: string, value: string | null, provenance?: Provenance): ReviewRow => ({
    label: t(`reg.f.${key}`),
    value,
    provenance,
  });
  const join = (parts: (string | null)[]) => {
    const kept = parts.filter((p): p is string => !!p);
    return kept.length ? kept.join(", ") : null;
  };

  // 1. Identity
  const i = form.identity;
  const identity: ReviewSection = { step: 1, title: t("reg.steps.s1Title"), provenance: ["reported"], rows: [] };
  if (form.existing_person) {
    identity.rows = [row("full_name", form.existing_person.full_name)];
    identity.note = t("reg.existing.reviewNote");
  } else {
    const age =
      i.age_precision === "EXACT_DOB"
        ? d(i.date_of_birth)
        : i.age_precision === "YEAR_ONLY"
          ? s(i.birth_year)
          : i.age_precision === "APPROXIMATE_AGE"
            ? i.reported_age_years.trim()
              ? t("reg.review.years", { count: Number(i.reported_age_years) })
              : null
            : null;
    identity.rows = [
      row("full_name", s(i.full_name)),
      row("age_precision", i.age_precision ? join([e("age", i.age_precision), age]) : null),
      row("phone", s(i.phone)),
      row("alternate_phone", s(i.alternate_phone)),
      row(
        "preferred_language",
        i.preferred_language === "other" ? s(i.preferred_language_other) : e("language", i.preferred_language),
      ),
      row("address", join([s(i.address_line), s(i.village), s(i.block), s(i.district), s(i.state), s(i.pin_code)])),
      row(
        "emergency_contact",
        join([s(i.emergency_contact_name), s(i.emergency_contact_relationship), s(i.emergency_contact_phone)]),
      ),
      row("rch_mcts_id", s(i.rch_mcts_id)),
      row("abha_id", s(i.abha_id)),
      row("mcp_card", e("answer", i.mcp_card)),
      row("hospital_registration_number", s(i.hospital_registration_number)),
    ];
  }

  // 2. Pregnancy
  const p = form.pregnancy;
  const ga = gestationalAge(ctx.today, p.lmp_date || null, p.edd || null);
  const eddShown = p.edd ? d(p.edd) : p.lmp_date ? d(eddFromLmp(p.lmp_date) ?? "") : null;
  const pregnancy: ReviewSection = {
    step: 2,
    title: t("reg.steps.s2Title"),
    provenance: ["reported", "awaiting"],
    rows: [
      row("pregnancy_status", e("pregStatus", p.pregnancy_status)),
      row("confirmation_date", d(p.confirmation_date)),
      row("confirmation_source", e("confSource", p.confirmation_source)),
      row("lmp_date", d(p.lmp_date)),
      row(
        "edd",
        eddShown
          ? `${eddShown} · ${p.edd ? t(`care.dating.evidence${p.edd_evidence}`) : t("reg.dating.calculatedLabel")}`
          : null,
        "awaiting",
      ),
      row("gestational_age", ga ? t("reg.dating.gaValue", { weeks: ga.weeks, days: ga.days }) : null, "awaiting"),
      row("trimester", ga ? t(`reg.dating.trimester${ga.trimester}`) : null, "awaiting"),
      row(
        "pregnancy_type",
        p.pregnancy_type === "MULTIPLE"
          ? join([e("pregType", p.pregnancy_type), p.fetus_count ? t("reg.review.fetuses", { count: Number(p.fetus_count) }) : null])
          : e("pregType", p.pregnancy_type),
      ),
      row("previously_registered", e("answer", p.previously_registered)),
      row(
        "registration_source",
        p.registration_source === "OTHER" ? join([e("regSource", "OTHER"), s(p.registration_source_other)]) : e("regSource", p.registration_source),
      ),
    ],
  };

  // 3. Obstetric
  const o = form.obstetric;
  const gpla = o.gpla_unknown
    ? t("reg.enum.answer.UNKNOWN")
    : [o.gravida, o.para, o.living_children, o.abortions].some((v) => v.trim())
      ? `G${o.gravida || "–"} P${o.para || "–"} L${o.living_children || "–"} A${o.abortions || "–"}`
      : null;
  const obstetric: ReviewSection = {
    step: 3,
    title: t("reg.steps.s3Title"),
    provenance: ["reported"],
    rows: [
      row("gpla", gpla),
      row(
        "complications",
        join(o.complications.map((c) => (c === "OTHER" ? join([e("complication", c), s(o.complications_other)]) : e("complication", c)))),
      ),
      row(
        "previous_csection",
        o.previous_csection === "YES"
          ? join([
              e("answer", "YES"),
              o.csection_count ? t("reg.review.times", { count: Number(o.csection_count) }) : null,
              o.last_csection_year ? t("reg.review.lastIn", { year: o.last_csection_year }) : null,
            ])
          : e("answer", o.previous_csection),
      ),
      row(
        "previous_pregnancies",
        form.previous_pregnancies.length
          ? form.previous_pregnancies
              .map((pp) => join([s(pp.pregnancy_year), pp.outcome === "OTHER" ? s(pp.outcome_other) : e("outcome", pp.outcome), e("deliveryType", pp.delivery_type)]))
              .filter(Boolean)
              .join("; ")
          : null,
      ),
    ],
  };

  // 4. Medical & family (+ lifestyle for clinicians)
  const m = form.medical;
  const answered = CONDITIONS.filter((k) => m.conditions[k].answer !== "");
  const medical: ReviewSection = {
    step: 4,
    title: t("reg.steps.s4Title"),
    provenance: ["reported"],
    rows: [
      row(
        "conditions",
        answered.length
          ? answered
              .map((k) => {
                const name = k === "OTHER" && m.conditions.OTHER.condition_name.trim() ? m.conditions.OTHER.condition_name.trim() : t(`reg.enum.condition.${k}`);
                return `${name}: ${t(`reg.enum.answer.${m.conditions[k].answer}`)}`;
              })
              .join("; ")
          : null,
      ),
      row(
        "previous_surgery",
        m.previous_surgery === "YES"
          ? join([e("answer", "YES"), ...m.surgeries.map((x) => s(x.surgery_name))])
          : e("answer", m.previous_surgery),
      ),
      row("previous_transfusion", e("answer", m.previous_transfusion)),
      row("medications", m.medications.length ? join(m.medications.map((x) => join([s(x.medicine_name), s(x.dosage)]))) : null),
      row(
        "known_allergies",
        m.known_allergies === "YES"
          ? join(m.allergies.map((a) => s(a.allergen)))
          : m.known_allergies === "NO"
            ? t("reg.medical.noKnownAllergies")
            : e("answer", m.known_allergies),
      ),
      row(
        "family_history",
        m.family_history === "YES"
          ? join(FAMILY_CONDITIONS.filter((k) => m.family[k].selected).map((k) => t(`reg.enum.family.${k}`))) ?? e("answer", "YES")
          : e("answer", m.family_history),
      ),
    ],
  };
  if (ctx.canAssess) {
    const l = form.lifestyle;
    medical.rows.push(
      row("lifestyle_diet", e("diet", l.dietary_preference)),
      row("lifestyle_tobacco", join([l.tobacco_exposure && `${t("reg.f.tobacco_exposure")}: ${e("answer", l.tobacco_exposure)}`, l.smoking && `${t("reg.f.smoking")}: ${e("answer", l.smoking)}`, l.alcohol && `${t("reg.f.alcohol")}: ${e("answer", l.alcohol)}`])),
      row("occupation", s(l.occupation)),
      row("wellbeing_concern", e("answer", l.wellbeing_concern)),
      row("household_support", e("answer", l.household_support)),
    );
  }

  // 5. Assessment
  const a = form.assessment;
  const assessment: ReviewSection = { step: 5, title: t("reg.steps.s5Title"), provenance: ["staff"], rows: [] };
  if (!ctx.canAssess) {
    assessment.provenance = [];
    assessment.note = t("reg.assessment.laterNote");
  } else {
    const bmi = calculatedBmi(a.height_cm, a.weight_kg);
    const testsEntered = LAB_TESTS.filter((k) => a.labs[k].status !== "");
    assessment.provenance = ["staff", "awaiting"];
    assessment.rows = [
      row("assessed_on", d(a.assessed_on)),
      row("height_cm", a.height_cm.trim() ? `${a.height_cm.trim()} cm` : null),
      row("weight_kg", a.weight_kg.trim() ? `${a.weight_kg.trim()} kg` : null),
      row("bmi", bmi === null ? null : `${bmi} (${t("reg.assessment.bmiCalculated")})`),
      row("bp", a.systolic.trim() && a.diastolic.trim() ? `${a.systolic.trim()}/${a.diastolic.trim()} mmHg` : null),
      row("pulse", a.pulse.trim() ? `${a.pulse.trim()} /min` : null),
      row("respiratory_rate", a.respiratory_rate.trim() ? `${a.respiratory_rate.trim()} /min` : null),
      row("temperature_c", a.temperature_c.trim() ? `${a.temperature_c.trim()} °C` : null),
      row(
        "exam",
        join([
          a.pallor && `${t("reg.f.pallor")}: ${e("exam", a.pallor)}`,
          a.pedal_oedema && `${t("reg.f.pedal_oedema")}: ${e("exam", a.pedal_oedema)}`,
          a.jaundice && `${t("reg.f.jaundice")}: ${e("exam", a.jaundice)}`,
        ]),
      ),
      row(
        "labs",
        testsEntered.length || a.other_labs.length
          ? [
              ...testsEntered.map((k) => {
                const lab = a.labs[k];
                const result = lab.status === "COMPLETED" && lab.result_text.trim() && !SENSITIVE_TESTS.has(k) ? ` ${lab.result_text.trim()} ${lab.unit.trim()}`.trimEnd() : "";
                return `${t(`reg.enum.lab.${k}`)}: ${t(`reg.enum.labStatus.${lab.status}`)}${result ? ` (${result.trim()})` : ""}`;
              }),
              ...a.other_labs.map((l) => `${l.test_name.trim() || t("reg.enum.lab.OTHER")}: ${l.status ? t(`reg.enum.labStatus.${l.status}`) : "–"}`),
            ].join("; ")
          : null,
        "awaiting",
      ),
      row("ultrasound_done", e("answer", a.ultrasound_done)),
      row("referral_required", a.referral_required === "YES" ? join([e("referral", "YES"), s(a.referral_reason)]) : e("referral", a.referral_required)),
      row("follow_up_recommendation", s(a.follow_up_recommendation)),
    ];
    if (ctx.canSetRisk) assessment.rows.push(row("risk_status", t(`reg.enum.risk.${a.risk_status}`)));
  }

  // 6. Assignment
  const g = form.assignment;
  const name = (id: string) => (id ? look.staffName(id) : null);
  const assignment: ReviewSection = {
    step: 6,
    title: t("reg.steps.s6Title"),
    provenance: ["staff"],
    rows: [
      row("facility", form.facility_id ? look.facilityName(form.facility_id) : null),
      row("coordinator", name(g.coordinator_staff_user_id)),
      row("doctor", name(g.doctor_staff_user_id)),
      row("nurse", name(g.nurse_staff_user_id)),
      row("asha", name(g.asha_staff_user_id)),
      row("aww", s(g.anganwadi_worker_name)),
      row("preferred_delivery_facility", s(g.preferred_delivery_facility)),
      row("referral_facility", s(g.referral_facility)),
    ],
  };

  return [identity, pregnancy, obstetric, medical, assessment, assignment];
}

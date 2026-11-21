import { Activity, FlaskConical, Plus, ScanLine, Stethoscope, Trash2 } from "lucide-react";
import {
  ANSWERS,
  calculatedBmi,
  emptyOtherLab,
  EXAM_FINDINGS,
  LAB_STATUSES,
  LAB_TESTS,
  OBSERVATION_SOURCES,
  REFERRAL_NEEDS,
  RISK_STATUSES,
  SENSITIVE_TESTS,
} from "../../lib/registrationForm";
import type { LabTestKind } from "../../api/client";
import { Button } from "../ui/button";
import { Section } from "../ui/card";
import { Hint } from "../ui/field";
import { Alert } from "../ui/status";
import { ChoiceField, Grid, SelectField, SubHeading, TextField, type Kit } from "./controls";

export function StepAssessment({ kit, recordedTests }: { kit: Kit; recordedTests?: ReadonlySet<LabTestKind> }) {
  const { form, t, set, ctx } = kit;
  if (!ctx.canAssess) {
    return <Alert kind="pending">{t("reg.assessment.notYourRole")}</Alert>;
  }
  const a = form.assessment;
  const bmi = calculatedBmi(a.height_cm, a.weight_kg);
  const labStatusOptions = LAB_STATUSES.map((v) => ({ value: v, label: t(`reg.enum.labStatus.${v}`) }));

  return (
    <div className="space-y-8">
      <Hint>{t("reg.hint.assessmentLater")}</Hint>
      <Section icon={Activity} title={t("reg.section.vitals")}>
        <Grid cols={3}>
          <TextField kit={kit} path="assessment.assessed_on" label={t("reg.f.assessed_on")} type="date" max={ctx.today} />
          <TextField kit={kit} path="assessment.measured_on" label={t("reg.f.measured_on")} type="date" max={ctx.today} />
          <SelectField
            kit={kit}
            path="assessment.source"
            label={t("reg.f.source")}
            options={OBSERVATION_SOURCES.map((v) => ({ value: v, label: t(`reg.enum.obsSource.${v}`) }))}
          />
          <TextField kit={kit} path="assessment.height_cm" label={t("reg.f.height_cm")} type="number" inputMode="decimal" />
          <TextField
            kit={kit}
            path="assessment.weight_kg"
            label={t("reg.f.weight_kg")}
            type="number"
            inputMode="decimal"
            hint={bmi === null ? undefined : t("reg.hint.bmi", { value: bmi })}
          />
          <TextField kit={kit} path="assessment.temperature_c" label={t("reg.f.temperature_c")} type="number" inputMode="decimal" />
          <TextField kit={kit} path="assessment.systolic" label={`${t("reg.f.bp")}: ${t("reg.f.systolic")}`} type="number" inputMode="numeric" />
          <TextField kit={kit} path="assessment.diastolic" label={`${t("reg.f.bp")}: ${t("reg.f.diastolic")}`} type="number" inputMode="numeric" />
          <TextField kit={kit} path="assessment.pulse" label={t("reg.f.pulse")} type="number" inputMode="numeric" />
          <TextField kit={kit} path="assessment.respiratory_rate" label={t("reg.f.respiratory_rate")} type="number" inputMode="numeric" />
        </Grid>
      </Section>

      <Section icon={Stethoscope} title={t("reg.section.exam")}>
        <Grid cols={3}>
          {(["pallor", "pedal_oedema", "jaundice"] as const).map((k) => (
            <SelectField
              key={k}
              kit={kit}
              path={`assessment.${k}`}
              label={t(`reg.f.${k}`)}
              blankLabel={t("reg.answerNotAsked")}
              options={EXAM_FINDINGS.map((v) => ({ value: v, label: t(`reg.enum.exam.${v}`) }))}
            />
          ))}
        </Grid>
        <Grid>
          <TextField kit={kit} path="assessment.other_findings" label={t("reg.f.other_findings")} multiline />
          <TextField kit={kit} path="assessment.clinical_notes" label={t("reg.f.clinical_notes")} multiline />
        </Grid>
      </Section>

      <Section icon={FlaskConical} title={t("reg.section.labs")}>
        <div className="divide-y divide-line rounded-lg border border-line">
          {LAB_TESTS.filter((k) => !recordedTests?.has(k)).map((k) => {
            const lab = a.labs[k];
            const at = `assessment.labs.${k}`;
            return (
              <div key={k} className="space-y-3 p-4">
                <SubHeading>{t(`reg.enum.lab.${k}`)}</SubHeading>
                {SENSITIVE_TESTS.has(k) && <Hint>{t("reg.hint.sensitiveTest")}</Hint>}
                <Grid cols={4}>
                  <SelectField kit={kit} path={`${at}.status`} label={t("reg.f.status")} blankLabel={t("reg.answerNotAsked")} options={labStatusOptions} />
                  {lab.status !== "" && lab.status !== "NOT_DONE" && lab.status !== "UNKNOWN" && (
                    <TextField kit={kit} path={`${at}.test_date`} label={t("reg.f.test_date")} type="date" max={ctx.today} />
                  )}
                  {lab.status === "COMPLETED" && (
                    <>
                      <TextField kit={kit} path={`${at}.result_text`} label={t("reg.f.result_text")} />
                      <TextField kit={kit} path={`${at}.unit`} label={t("reg.f.unit")} />
                    </>
                  )}
                </Grid>
              </div>
            );
          })}
        </div>
        {a.other_labs.map((l, n) => {
          const at = `assessment.other_labs.${n}`;
          return (
            <div key={l.key} className="space-y-3 rounded-lg border border-line bg-page/60 p-4">
              <Grid cols={3}>
                <TextField kit={kit} path={`${at}.test_name`} label={t("reg.f.test_name")} required />
                <SelectField kit={kit} path={`${at}.status`} label={t("reg.f.status")} required blankLabel={t("reg.answerNotAsked")} options={labStatusOptions} />
                <TextField kit={kit} path={`${at}.test_date`} label={t("reg.f.test_date")} type="date" max={ctx.today} />
                {l.status === "COMPLETED" && (
                  <>
                    <TextField kit={kit} path={`${at}.result_text`} label={t("reg.f.result_text")} />
                    <TextField kit={kit} path={`${at}.unit`} label={t("reg.f.unit")} />
                  </>
                )}
              </Grid>
              <Button type="button" variant="ghost" size="sm" onClick={() => set("assessment.other_labs", a.other_labs.filter((_, i) => i !== n))}>
                <Trash2 aria-hidden className="size-4" />
                {t("reg.remove")}
              </Button>
            </div>
          );
        })}
        <Button type="button" variant="secondary" onClick={() => set("assessment.other_labs", [...a.other_labs, emptyOtherLab()])}>
          <Plus aria-hidden className="size-4" />
          {t("reg.assessment.otherTest")}
        </Button>
      </Section>

      <Section icon={ScanLine} title={t("reg.section.ultrasound")}>
        <ChoiceField kit={kit} path="assessment.ultrasound_done" label={t("reg.f.ultrasound_done")} values={ANSWERS} enumGroup="answer" />
        {a.ultrasound_done === "YES" && (
          <Grid cols={3}>
            <TextField kit={kit} path="assessment.ultrasound_date" label={t("reg.f.ultrasound_date")} type="date" max={ctx.today} />
            <TextField kit={kit} path="assessment.ultrasound_weeks" label={`${t("reg.f.ultrasound_ga")}: ${t("reg.f.ultrasound_weeks")}`} type="number" inputMode="numeric" />
            <TextField kit={kit} path="assessment.ultrasound_days" label={`${t("reg.f.ultrasound_ga")}: ${t("reg.f.ultrasound_days")}`} type="number" inputMode="numeric" />
            <TextField kit={kit} path="assessment.ultrasound_notes" label={t("reg.f.ultrasound_notes")} multiline className="md:col-span-3" />
          </Grid>
        )}
      </Section>

      <Section icon={Stethoscope} title={t("reg.section.clinical")}>
        <TextField kit={kit} path="assessment.risk_factors" label={t("reg.f.risk_factors")} multiline />
        <ChoiceField kit={kit} path="assessment.referral_required" label={t("reg.f.referral_required")} values={REFERRAL_NEEDS} enumGroup="referral" />
        {(a.referral_required === "YES" || a.referral_required === "PENDING") && (
          <Grid>
            <TextField kit={kit} path="assessment.referral_reason" label={t("reg.f.referral_reason")} required={a.referral_required === "YES"} />
            <TextField kit={kit} path="assessment.referral_facility" label={t("reg.f.referral_facility")} />
          </Grid>
        )}
        <TextField kit={kit} path="assessment.follow_up_recommendation" label={t("reg.f.follow_up_recommendation")} multiline />
        {ctx.canSetRisk && (
          <div className="space-y-3 rounded-lg border border-line bg-page/60 p-4">
            <SelectField
              kit={kit}
              path="assessment.risk_status"
              label={t("reg.f.risk_status")}
              hint={t("reg.assessment.riskDoctorOnly")}
              options={RISK_STATUSES.map((v) => ({ value: v, label: t(`reg.enum.risk.${v}`) }))}
            />
            {a.risk_status !== "NOT_ASSESSED" && <TextField kit={kit} path="assessment.risk_note" label={t("reg.f.risk_note")} multiline />}
          </div>
        )}
      </Section>
    </div>
  );
}

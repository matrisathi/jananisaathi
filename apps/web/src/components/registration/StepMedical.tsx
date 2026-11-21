import { HeartPulse, Pill, Plus, ShieldAlert, Syringe, Trash2, Users } from "lucide-react";
import {
  ALLERGY_SEVERITIES,
  ALLERGY_TYPES,
  ANSWERS,
  CONDITIONS,
  DIETS,
  emptyAllergy,
  emptyMedication,
  emptySurgery,
  FAMILY_CONDITIONS,
  TREATMENT_STATUSES,
} from "../../lib/registrationForm";
import { Button } from "../ui/button";
import { Section } from "../ui/card";
import { Hint } from "../ui/field";
import { CheckField, ChoiceField, Disclosure, Grid, SelectField, TextField, type Kit } from "./controls";

function RemoveButton({ label, onClick }: { label: string; onClick: () => void }) {
  return (
    <Button type="button" variant="ghost" size="sm" onClick={onClick}>
      <Trash2 aria-hidden className="size-4" />
      {label}
    </Button>
  );
}

function AddButton({ label, onClick }: { label: string; onClick: () => void }) {
  return (
    <Button type="button" variant="secondary" onClick={onClick}>
      <Plus aria-hidden className="size-4" />
      {label}
    </Button>
  );
}

export function StepMedical({ kit }: { kit: Kit }) {
  const { form, t, set, ctx } = kit;
  const m = form.medical;
  const l = form.lifestyle;

  return (
    <div className="space-y-8">
      <Section icon={HeartPulse} title={t("reg.section.conditions")}>
        <div className="divide-y divide-line rounded-lg border border-line">
          {CONDITIONS.map((k) => {
            const c = m.conditions[k];
            const at = `medical.conditions.${k}`;
            return (
              <div key={k} className="space-y-4 p-4">
                <ChoiceField kit={kit} path={`${at}.answer`} label={t(`reg.enum.condition.${k}`)} values={ANSWERS} enumGroup="answer" />
                {c.answer === "YES" && (
                  <Grid>
                    {k === "OTHER" && <TextField kit={kit} path={`${at}.condition_name`} label={t("reg.f.condition_name")} required />}
                    <TextField kit={kit} path={`${at}.year_diagnosed`} label={t("reg.f.year_diagnosed")} type="number" inputMode="numeric" />
                    <SelectField
                      kit={kit}
                      path={`${at}.treatment_status`}
                      label={t("reg.f.treatment_status")}
                      blankLabel={t("reg.answerNotAsked")}
                      options={TREATMENT_STATUSES.map((v) => ({ value: v, label: t(`reg.enum.treatment.${v}`) }))}
                    />
                    <TextField kit={kit} path={`${at}.treating_provider`} label={t("reg.f.treating_provider")} />
                    <TextField kit={kit} path={`${at}.notes`} label={t("reg.f.notes")} />
                  </Grid>
                )}
              </div>
            );
          })}
        </div>
      </Section>

      <Section icon={Syringe} title={t("reg.section.surgery")}>
        <ChoiceField kit={kit} path="medical.previous_surgery" label={t("reg.f.previous_surgery")} values={ANSWERS} enumGroup="answer" />
        {m.previous_surgery === "YES" && (
          <div className="space-y-3">
            {m.surgeries.map((s, n) => (
              <div key={s.key} className="rounded-lg border border-line bg-page/60 p-4">
                <Grid cols={3}>
                  <TextField kit={kit} path={`medical.surgeries.${n}.surgery_name`} label={t("reg.f.surgery_name")} required />
                  <TextField kit={kit} path={`medical.surgeries.${n}.surgery_year`} label={t("reg.f.surgery_year")} type="number" inputMode="numeric" />
                  <TextField kit={kit} path={`medical.surgeries.${n}.details`} label={t("reg.f.details")} />
                </Grid>
                <RemoveButton label={t("reg.remove")} onClick={() => set("medical.surgeries", m.surgeries.filter((_, i) => i !== n))} />
              </div>
            ))}
            <AddButton label={m.surgeries.length ? t("reg.addAnother") : t("reg.f.surgery_name")} onClick={() => set("medical.surgeries", [...m.surgeries, emptySurgery()])} />
          </div>
        )}
        <ChoiceField kit={kit} path="medical.previous_transfusion" label={t("reg.f.previous_transfusion")} values={ANSWERS} enumGroup="answer" />
        {m.previous_transfusion === "YES" && (
          <Grid>
            <TextField kit={kit} path="medical.transfusion_when" label={t("reg.f.transfusion_when")} />
            <TextField kit={kit} path="medical.transfusion_reason" label={t("reg.f.transfusion_reason")} />
          </Grid>
        )}
      </Section>

      <Section icon={Pill} title={t("reg.section.medications")}>
        <Hint>{t("reg.hint.medicationsHistory")}</Hint>
        {m.medications.map((x, n) => (
          <div key={x.key} className="rounded-lg border border-line bg-page/60 p-4">
            <Grid cols={3}>
              <TextField kit={kit} path={`medical.medications.${n}.medicine_name`} label={t("reg.f.medicine_name")} required />
              <TextField kit={kit} path={`medical.medications.${n}.dosage`} label={t("reg.f.dosage")} />
              <TextField kit={kit} path={`medical.medications.${n}.frequency`} label={t("reg.f.frequency")} />
              <TextField kit={kit} path={`medical.medications.${n}.start_date`} label={t("reg.f.start_date")} type="date" max={ctx.today} />
              <TextField kit={kit} path={`medical.medications.${n}.prescriber`} label={t("reg.f.prescriber")} />
              <TextField kit={kit} path={`medical.medications.${n}.notes`} label={t("reg.f.notes")} />
            </Grid>
            <RemoveButton label={t("reg.remove")} onClick={() => set("medical.medications", m.medications.filter((_, i) => i !== n))} />
          </div>
        ))}
        <AddButton label={m.medications.length ? t("reg.addAnother") : t("reg.f.medicine_name")} onClick={() => set("medical.medications", [...m.medications, emptyMedication()])} />
      </Section>

      <Section icon={ShieldAlert} title={t("reg.section.allergies")}>
        <ChoiceField
          kit={kit}
          path="medical.known_allergies"
          label={t("reg.f.known_allergies")}
          values={ANSWERS}
          enumGroup="answer"
          labels={{ NO: t("reg.medical.noKnownAllergies") }}
          hint={t("reg.hint.allergiesUnknown")}
        />
        {m.known_allergies === "YES" && (
          <div className="space-y-3">
            {m.allergies.map((a, n) => (
              <div key={a.key} className="rounded-lg border border-line bg-page/60 p-4">
                <Grid cols={4}>
                  <SelectField
                    kit={kit}
                    path={`medical.allergies.${n}.allergy_type`}
                    label={t("reg.f.allergy_type")}
                    options={ALLERGY_TYPES.map((v) => ({ value: v, label: t(`reg.enum.allergyType.${v}`) }))}
                  />
                  <TextField kit={kit} path={`medical.allergies.${n}.allergen`} label={t("reg.f.allergen")} required />
                  <TextField kit={kit} path={`medical.allergies.${n}.reaction`} label={t("reg.f.reaction")} />
                  <SelectField
                    kit={kit}
                    path={`medical.allergies.${n}.severity`}
                    label={t("reg.f.severity")}
                    blankLabel={t("reg.answerNotAsked")}
                    options={ALLERGY_SEVERITIES.map((v) => ({ value: v, label: t(`reg.enum.severity.${v}`) }))}
                  />
                </Grid>
                <RemoveButton label={t("reg.remove")} onClick={() => set("medical.allergies", m.allergies.filter((_, i) => i !== n))} />
              </div>
            ))}
            <AddButton label={m.allergies.length ? t("reg.addAnother") : t("reg.f.allergen")} onClick={() => set("medical.allergies", [...m.allergies, emptyAllergy()])} />
          </div>
        )}
      </Section>

      <Section icon={Users} title={t("reg.section.family")}>
        <ChoiceField kit={kit} path="medical.family_history" label={t("reg.f.family_history")} values={ANSWERS} enumGroup="answer" />
        {m.family_history === "YES" && (
          <div className="space-y-3">
            {FAMILY_CONDITIONS.map((k) => {
              const f = m.family[k];
              return (
                <div key={k} className="space-y-3">
                  <CheckField id={`reg-family-${k}`} label={t(`reg.enum.family.${k}`)} checked={f.selected} onChange={(v) => set(`medical.family.${k}.selected`, v)} />
                  {f.selected && (
                    <Grid>
                      <TextField kit={kit} path={`medical.family.${k}.relationship`} label={t("reg.f.relationship")} />
                      <TextField kit={kit} path={`medical.family.${k}.notes`} label={t("reg.f.notes")} required={k === "OTHER"} />
                    </Grid>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </Section>

      {ctx.canAssess && (
        <Disclosure title={t("reg.section.lifestyle")} summary={t("reg.optional")}>
          <Hint>{t("reg.hint.lifestylePrivate")}</Hint>
          <Grid>
            <SelectField
              kit={kit}
              path="lifestyle.dietary_preference"
              label={t("reg.f.dietary_preference")}
              blankLabel={t("reg.answerNotAsked")}
              options={DIETS.map((v) => ({ value: v, label: t(`reg.enum.diet.${v}`) }))}
            />
            <TextField kit={kit} path="lifestyle.nutritional_concerns" label={t("reg.f.nutritional_concerns")} />
            <TextField kit={kit} path="lifestyle.occupation" label={t("reg.f.occupation")} />
            <TextField kit={kit} path="lifestyle.nature_of_work" label={t("reg.f.nature_of_work")} />
          </Grid>
          <ChoiceField kit={kit} path="lifestyle.tobacco_exposure" label={t("reg.f.tobacco_exposure")} values={ANSWERS} enumGroup="answer" />
          <ChoiceField kit={kit} path="lifestyle.smoking" label={t("reg.f.smoking")} values={ANSWERS} enumGroup="answer" />
          <ChoiceField kit={kit} path="lifestyle.alcohol" label={t("reg.f.alcohol")} values={ANSWERS} enumGroup="answer" />
          <ChoiceField kit={kit} path="lifestyle.household_support" label={t("reg.f.household_support")} values={ANSWERS} enumGroup="answer" />
          <ChoiceField kit={kit} path="lifestyle.wellbeing_concern" label={t("reg.f.wellbeing_concern")} values={ANSWERS} enumGroup="answer" />
          {l.wellbeing_concern === "YES" && <TextField kit={kit} path="lifestyle.wellbeing_note" label={t("reg.f.wellbeing_note")} multiline />}
        </Disclosure>
      )}
    </div>
  );
}

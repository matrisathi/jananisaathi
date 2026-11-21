import { History, ListChecks, Plus, Scissors, Trash2 } from "lucide-react";
import { ANSWERS, COMPLICATIONS, DELIVERY_PLACES, DELIVERY_TYPES, emptyPreviousPregnancy, OUTCOMES } from "../../lib/registrationForm";
import { Button } from "../ui/button";
import { Section } from "../ui/card";
import { Hint } from "../ui/field";
import { CheckField, ChoiceField, Grid, SelectField, TextField, type Kit } from "./controls";

export function StepObstetric({ kit }: { kit: Kit }) {
  const { form, t, set } = kit;
  const o = form.obstetric;
  const toggleComplication = (c: string, on: boolean) =>
    set("obstetric.complications", on ? [...o.complications, c] : o.complications.filter((x) => x !== c));

  return (
    <div className="space-y-8">
      <Section icon={ListChecks} title={t("reg.section.gpla")}>
        <Hint>{t("reg.hint.gpla")}</Hint>
        {!o.gpla_unknown && (
          <Grid cols={4}>
            {(["gravida", "para", "living_children", "abortions"] as const).map((k) => (
              <TextField key={k} kit={kit} path={`obstetric.${k}`} label={t(`reg.f.${k}`)} type="number" inputMode="numeric" />
            ))}
          </Grid>
        )}
        <CheckField
          id="reg-obstetric-gpla_unknown"
          label={t("reg.f.gpla_unknown")}
          checked={o.gpla_unknown}
          onChange={(v) => {
            set("obstetric.gpla_unknown", v);
            if (v) for (const k of ["gravida", "para", "living_children", "abortions"]) set(`obstetric.${k}`, "");
          }}
        />
      </Section>

      <Section icon={History} title={t("reg.section.complications")}>
        <div className="grid grid-cols-1 gap-x-6 sm:grid-cols-2">
          {COMPLICATIONS.map((c) => (
            <CheckField
              key={c}
              id={`reg-complication-${c}`}
              label={t(`reg.enum.complication.${c}`)}
              checked={o.complications.includes(c)}
              onChange={(v) => toggleComplication(c, v)}
            />
          ))}
        </div>
        {o.complications.includes("OTHER") && <TextField kit={kit} path="obstetric.complications_other" label={t("reg.f.complications_other")} required />}
      </Section>

      <Section icon={Scissors} title={t("reg.section.csection")}>
        <ChoiceField kit={kit} path="obstetric.previous_csection" label={t("reg.f.previous_csection")} values={ANSWERS} enumGroup="answer" />
        {o.previous_csection === "YES" && (
          <Grid cols={3}>
            <TextField kit={kit} path="obstetric.csection_count" label={t("reg.f.csection_count")} type="number" inputMode="numeric" required />
            <TextField kit={kit} path="obstetric.last_csection_year" label={t("reg.f.last_csection_year")} type="number" inputMode="numeric" />
            <TextField kit={kit} path="obstetric.csection_notes" label={t("reg.f.csection_notes")} />
          </Grid>
        )}
      </Section>

      <Section icon={History} title={t("reg.section.previous")}>
        {form.previous_pregnancies.map((pp, n) => {
          const at = `previous_pregnancies.${n}`;
          const err = `previous.${n}`;
          return (
            <div key={pp.key} className="space-y-4 rounded-lg border border-line bg-page/60 p-4">
              <div className="flex items-center justify-between gap-3">
                <p className="font-semibold text-ink">
                  {t("reg.f.previous_pregnancies")} {n + 1}
                </p>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={() => set("previous_pregnancies", form.previous_pregnancies.filter((_, i) => i !== n))}
                >
                  <Trash2 aria-hidden className="size-4" />
                  {t("reg.remove")}
                </Button>
              </div>
              <Grid cols={3}>
                <TextField kit={kit} path={`${at}.pregnancy_year`} errorPath={`${err}.pregnancy_year`} label={t("reg.f.pregnancy_year")} type="number" inputMode="numeric" />
                <SelectField
                  kit={{ ...kit, errors: remap(kit, err, at) }}
                  path={`${at}.outcome`}
                  label={t("reg.f.outcome")}
                  required
                  blankLabel={t("reg.answerNotAsked")}
                  options={OUTCOMES.map((v) => ({ value: v, label: t(`reg.enum.outcome.${v}`) }))}
                />
                {pp.outcome === "OTHER" && (
                  <TextField kit={kit} path={`${at}.outcome_other`} errorPath={`${err}.outcome_other`} label={t("reg.f.outcome_other")} required />
                )}
                <TextField kit={kit} path={`${at}.delivery_date`} errorPath={`${err}.delivery_date`} label={t("reg.f.delivery_date")} type="date" max={kit.ctx.today} />
                <TextField kit={kit} path={`${at}.weeks_at_delivery`} errorPath={`${err}.weeks_at_delivery`} label={t("reg.f.weeks_at_delivery")} type="number" inputMode="numeric" />
                <SelectField
                  kit={kit}
                  path={`${at}.delivery_type`}
                  label={t("reg.f.delivery_type")}
                  blankLabel={t("reg.answerNotAsked")}
                  options={DELIVERY_TYPES.map((v) => ({ value: v, label: t(`reg.enum.deliveryType.${v}`) }))}
                />
                <SelectField
                  kit={kit}
                  path={`${at}.delivery_place`}
                  label={t("reg.f.delivery_place")}
                  blankLabel={t("reg.answerNotAsked")}
                  options={DELIVERY_PLACES.map((v) => ({ value: v, label: t(`reg.enum.deliveryPlace.${v}`) }))}
                />
              </Grid>
              <Grid>
                <TextField kit={kit} path={`${at}.complications`} label={t("reg.f.pp_complications")} multiline />
                <TextField kit={kit} path={`${at}.notes`} label={t("reg.f.notes")} multiline />
              </Grid>
            </div>
          );
        })}
        <Button type="button" variant="secondary" onClick={() => set("previous_pregnancies", [...form.previous_pregnancies, emptyPreviousPregnancy()])}>
          <Plus aria-hidden className="size-4" />
          {form.previous_pregnancies.length ? t("reg.addAnother") : t("reg.f.previous_pregnancies")}
        </Button>
      </Section>
    </div>
  );
}

/** Copy errors reported under `from.*` to `to.*`, for controls without errorPath. */
function remap(kit: Kit, from: string, to: string) {
  const out = { ...kit.errors };
  for (const [k, v] of Object.entries(kit.errors)) if (k.startsWith(`${from}.`)) out[`${to}${k.slice(from.length)}`] = v;
  return out;
}

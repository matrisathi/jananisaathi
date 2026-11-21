import { Baby, CalendarDays, ClipboardList, Route } from "lucide-react";
import { eddFromLmp, gestationalAge } from "../../lib/dating";
import { formatDate } from "../../lib/format";
import {
  ANSWERS,
  CONFIRMATION_SOURCES,
  EDD_EVIDENCE_CLINICAL,
  EDD_EVIDENCE_REPORTED,
  PREGNANCY_STATUSES,
  PREGNANCY_TYPES,
  REGISTRATION_SOURCES,
} from "../../lib/registrationForm";
import { Section } from "../ui/card";
import { StatusBadge } from "../ui/status";
import { ChoiceField, Grid, SelectField, TextField, type Kit } from "./controls";

export function StepPregnancy({ kit }: { kit: Kit }) {
  const { form, t, ctx } = kit;
  const p = form.pregnancy;
  const calculated = p.lmp_date ? eddFromLmp(p.lmp_date) : null;
  const ga = gestationalAge(ctx.today, p.lmp_date || null, p.edd || null);
  const evidence = [...EDD_EVIDENCE_REPORTED, ...(ctx.canConfirmDating ? EDD_EVIDENCE_CLINICAL : [])];

  return (
    <div className="space-y-8">
      <Section icon={ClipboardList} title={t("reg.section.status")}>
        <ChoiceField
          kit={kit}
          path="pregnancy.pregnancy_status"
          label={t("reg.f.pregnancy_status")}
          values={PREGNANCY_STATUSES}
          enumGroup="pregStatus"
          required
          allowClear={false}
        />
        {p.pregnancy_status !== "" && p.pregnancy_status !== "REPORTED" && (
          <Grid>
            <TextField kit={kit} path="pregnancy.confirmation_date" label={t("reg.f.confirmation_date")} type="date" max={ctx.today} />
            <SelectField
              kit={kit}
              path="pregnancy.confirmation_source"
              label={t("reg.f.confirmation_source")}
              blankLabel={t("reg.answerNotAsked")}
              options={CONFIRMATION_SOURCES.map((v) => ({ value: v, label: t(`reg.enum.confSource.${v}`) }))}
            />
          </Grid>
        )}
      </Section>

      <Section icon={CalendarDays} title={t("reg.section.dating")}>
        <Grid>
          <TextField
            kit={kit}
            path="pregnancy.lmp_date"
            label={t("reg.f.lmp_date")}
            type="date"
            max={ctx.today}
            hint={calculated ? t("reg.hint.eddCalculated", { date: formatDate(calculated) }) : t("reg.hint.lmpUnknown")}
          />
          <TextField kit={kit} path="pregnancy.edd" label={t("reg.f.edd")} type="date" hint={t("reg.hint.edd")} />
          {p.edd && (
            <SelectField
              kit={kit}
              path="pregnancy.edd_evidence"
              label={t("reg.f.edd_evidence")}
              options={evidence.map((v) => ({ value: v, label: t(`reg.enum.evidence.${v}`) }))}
            />
          )}
        </Grid>
        <dl className="grid grid-cols-1 gap-3 rounded-lg border border-line bg-page/60 p-4 text-sm sm:grid-cols-3">
          <div>
            <dt className="text-muted">{t("reg.f.edd")}</dt>
            <dd className="mt-1 font-semibold text-ink">
              {p.edd ? formatDate(p.edd) : calculated ? formatDate(calculated) : t("reg.dating.notAvailable")}
            </dd>
            {!p.edd && calculated && (
              <dd className="mt-1">
                <StatusBadge kind="pending">{t("reg.dating.calculatedLabel")}</StatusBadge>
              </dd>
            )}
          </div>
          <div>
            <dt className="text-muted">{t("reg.f.gestational_age")}</dt>
            <dd className="mt-1 font-semibold text-ink">
              {ga ? t("reg.dating.gaValue", { weeks: ga.weeks, days: ga.days }) : t("reg.dating.notAvailable")}
            </dd>
            {ga && <dd className="text-muted">{t("reg.dating.gaReference", { date: formatDate(ctx.today) })}</dd>}
          </div>
          <div>
            <dt className="text-muted">{t("reg.f.trimester")}</dt>
            <dd className="mt-1 font-semibold text-ink">{ga ? t(`reg.dating.trimester${ga.trimester}`) : t("reg.dating.notAvailable")}</dd>
            <dd className="text-muted">{t("reg.hint.trimester")}</dd>
          </div>
        </dl>
      </Section>

      <Section icon={Baby} title={t("reg.section.type")}>
        <Grid>
          <ChoiceField kit={kit} path="pregnancy.pregnancy_type" label={t("reg.f.pregnancy_type")} values={PREGNANCY_TYPES} enumGroup="pregType" allowClear={false} />
          {p.pregnancy_type === "MULTIPLE" && (
            <TextField kit={kit} path="pregnancy.fetus_count" label={t("reg.f.fetus_count")} type="number" inputMode="numeric" required className="max-w-xs" />
          )}
        </Grid>
        <ChoiceField kit={kit} path="pregnancy.previously_registered" label={t("reg.f.previously_registered")} values={ANSWERS} enumGroup="answer" />
      </Section>

      <Section icon={Route} title={t("reg.section.source")}>
        <Grid>
          <SelectField
            kit={kit}
            path="pregnancy.registration_source"
            label={t("reg.f.registration_source")}
            required
            blankLabel={t("reg.answerNotAsked")}
            options={REGISTRATION_SOURCES.map((v) => ({ value: v, label: t(`reg.enum.regSource.${v}`) }))}
          />
          {p.registration_source === "OTHER" && (
            <TextField kit={kit} path="pregnancy.registration_source_other" label={t("reg.f.registration_source_other")} required />
          )}
        </Grid>
      </Section>
    </div>
  );
}

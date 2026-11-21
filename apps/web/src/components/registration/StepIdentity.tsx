import { IdCard, MapPin, Phone, UserRound } from "lucide-react";
import { AGE_OPTIONS, ANSWERS, LANGUAGES } from "../../lib/registrationForm";
import { Button } from "../ui/button";
import { Section } from "../ui/card";
import { Alert } from "../ui/status";
import { ChoiceField, Disclosure, Grid, hasErrorUnder, SelectField, TextField, type Kit } from "./controls";

export function StepIdentity({ kit, onClearExisting }: { kit: Kit; onClearExisting: () => void }) {
  const { form, t } = kit;
  const i = form.identity;

  if (form.existing_person) {
    return (
      <div className="space-y-4">
        <Alert kind="info">{t("reg.existing.banner", { name: form.existing_person.full_name })}</Alert>
        <Button type="button" variant="secondary" onClick={onClearExisting}>
          {t("reg.existing.change")}
        </Button>
      </div>
    );
  }

  const filled = (...v: string[]) => v.filter((x) => x.trim()).length;
  return (
    <div className="space-y-8">
      <Section icon={UserRound} title={t("reg.section.basic")}>
        <TextField kit={kit} path="identity.full_name" label={t("reg.f.full_name")} required />
        <div className="space-y-4">
          <ChoiceField
            kit={kit}
            path="identity.age_precision"
            label={t("reg.f.age_precision")}
            values={AGE_OPTIONS}
            enumGroup="age"
            required
            allowClear={false}
            hint={t("reg.hint.age")}
          />
          {i.age_precision === "EXACT_DOB" && (
            <TextField kit={kit} path="identity.date_of_birth" label={t("reg.f.date_of_birth")} type="date" required max={kit.ctx.today} className="max-w-xs" />
          )}
          {i.age_precision === "YEAR_ONLY" && (
            <TextField kit={kit} path="identity.birth_year" label={t("reg.f.birth_year")} type="number" inputMode="numeric" required className="max-w-xs" />
          )}
          {i.age_precision === "APPROXIMATE_AGE" && (
            <TextField kit={kit} path="identity.reported_age_years" label={t("reg.f.reported_age_years")} type="number" inputMode="numeric" required className="max-w-xs" />
          )}
        </div>
      </Section>

      <Section icon={Phone} title={t("reg.section.contact")}>
        <Grid>
          <TextField kit={kit} path="identity.phone" label={t("reg.f.phone")} type="tel" inputMode="tel" hint={`${t("reg.hint.phone")} ${t("reg.hint.noPhone")}`} />
          <TextField kit={kit} path="identity.alternate_phone" label={t("reg.f.alternate_phone")} type="tel" inputMode="tel" />
          <SelectField
            kit={kit}
            path="identity.preferred_language"
            label={t("reg.f.preferred_language")}
            blankLabel={t("reg.answerNotAsked")}
            options={LANGUAGES.map((l) => ({ value: l, label: t(`reg.enum.language.${l}`) }))}
          />
          {i.preferred_language === "other" && (
            <TextField kit={kit} path="identity.preferred_language_other" label={t("reg.f.preferred_language_other")} required />
          )}
        </Grid>
      </Section>

      <Disclosure
        title={t("reg.section.address")}
        summary={`${t("reg.optional")}${filled(i.address_line, i.state, i.district, i.block, i.village, i.pin_code) ? ` · ${filled(i.address_line, i.state, i.district, i.block, i.village, i.pin_code)}/6` : ""}`}
        forceOpen={hasErrorUnder(kit.errors, ["identity.pin_code"])}
      >
        <div className="flex items-center gap-2 text-sm text-muted">
          <MapPin aria-hidden className="size-4" />
          {t("reg.optional")}
        </div>
        <TextField kit={kit} path="identity.address_line" label={t("reg.f.address_line")} />
        <Grid>
          <TextField kit={kit} path="identity.village" label={t("reg.f.village")} />
          <TextField kit={kit} path="identity.block" label={t("reg.f.block")} />
          <TextField kit={kit} path="identity.district" label={t("reg.f.district")} />
          <TextField kit={kit} path="identity.state" label={t("reg.f.state")} />
          <TextField kit={kit} path="identity.pin_code" label={t("reg.f.pin_code")} inputMode="numeric" />
        </Grid>
      </Disclosure>

      <Disclosure
        title={t("reg.section.emergency")}
        summary={t("reg.optional")}
        forceOpen={hasErrorUnder(kit.errors, ["identity.emergency_contact_phone"])}
      >
        <Grid cols={3}>
          <TextField kit={kit} path="identity.emergency_contact_name" label={t("reg.f.emergency_contact_name")} />
          <TextField kit={kit} path="identity.emergency_contact_relationship" label={t("reg.f.emergency_contact_relationship")} />
          <TextField kit={kit} path="identity.emergency_contact_phone" label={t("reg.f.emergency_contact_phone")} type="tel" inputMode="tel" />
        </Grid>
      </Disclosure>

      <Disclosure title={t("reg.section.ids")} summary={t("reg.optional")}>
        <div className="flex items-center gap-2 text-sm text-muted">
          <IdCard aria-hidden className="size-4" />
          {t("reg.optional")}
        </div>
        <Grid>
          <TextField kit={kit} path="identity.rch_mcts_id" label={t("reg.f.rch_mcts_id")} />
          <TextField kit={kit} path="identity.abha_id" label={t("reg.f.abha_id")} />
          <TextField kit={kit} path="identity.hospital_registration_number" label={t("reg.f.hospital_registration_number")} />
          <ChoiceField kit={kit} path="identity.mcp_card" label={t("reg.f.mcp_card")} values={ANSWERS} enumGroup="answer" />
        </Grid>
      </Disclosure>
    </div>
  );
}

import { Building2, Users } from "lucide-react";
import type { Membership, PersonLoad } from "../../api/client";
import { Section } from "../ui/card";
import { Hint } from "../ui/field";
import { Grid, SelectField, TextField, type Kit } from "./controls";

// The backend's ASSIGNABLE_ROLES (routers/registration.py) decides; this only
// narrows the lists to people who can actually be chosen.
const ROLE_FOR: Record<string, string[]> = {
  coordinator_staff_user_id: ["COORDINATOR"],
  doctor_staff_user_id: ["DOCTOR"],
  nurse_staff_user_id: ["NURSE", "ANM"],
  asha_staff_user_id: ["ASHA"],
};
const LABEL_FOR: Record<string, string> = {
  coordinator_staff_user_id: "coordinator",
  doctor_staff_user_id: "doctor",
  nurse_staff_user_id: "nurse",
  asha_staff_user_id: "asha",
};

export function staffFor(field: string, people: readonly PersonLoad[]): PersonLoad[] {
  const roles = ROLE_FOR[field] ?? [];
  return people.filter((p) => p.works_here && p.role !== null && roles.includes(p.role));
}

export function StepAssignment({
  kit,
  facilities,
  people,
  facilityLocked,
}: {
  kit: Kit;
  facilities: readonly Membership[];
  people: readonly PersonLoad[];
  /** An existing mother is registered at her own facility only. */
  facilityLocked: boolean;
}) {
  const { t } = kit;
  return (
    <div className="space-y-8">
      <Section icon={Building2} title={t("reg.section.places")}>
        <Grid>
          {facilityLocked ? (
            <div className="space-y-1.5">
              <p className="text-sm font-semibold text-ink">{t("reg.f.facility")}</p>
              <p className="min-h-10 py-2 text-ink">{facilities.find((f) => f.facility_id === kit.form.facility_id)?.facility_name ?? "–"}</p>
            </div>
          ) : (
            <SelectField
              kit={kit}
              path="facility_id"
              label={t("reg.facilityLabel")}
              required
              blankLabel={t("reg.answerNotAsked")}
              options={facilities.map((m) => ({ value: m.facility_id, label: t("reg.facilityOption", { facility: m.facility_name, role: m.role }) }))}
            />
          )}
          <TextField kit={kit} path="assignment.preferred_delivery_facility" label={t("reg.f.preferred_delivery_facility")} />
          <TextField kit={kit} path="assignment.referral_facility" label={t("reg.f.referral_facility")} />
        </Grid>
      </Section>
      <Section icon={Users} title={t("reg.section.team")}>
        <Hint>{t("reg.hint.teamFromFacility")}</Hint>
        <Grid>
          {Object.keys(ROLE_FOR).map((field) => (
            <SelectField
              key={field}
              kit={kit}
              path={`assignment.${field}`}
              label={t(`reg.f.${LABEL_FOR[field]}`)}
              blankLabel={t("reg.answerNotAsked")}
              options={staffFor(field, people).map((p) => ({ value: p.staff_user_id, label: p.full_name }))}
            />
          ))}
          <TextField kit={kit} path="assignment.anganwadi_worker_name" label={t("reg.f.aww")} />
        </Grid>
      </Section>
    </div>
  );
}

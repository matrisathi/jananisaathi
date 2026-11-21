// The pregnancy record's Registration tab: what was recorded at (and after)
// registration, as the caller's role may see it, plus "complete the initial
// assessment" for doctors, nurses and ANMs.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ClipboardCheck, Lock } from "lucide-react";
import { useMemo, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { ApiError, registrationApi } from "../../api/client";
import { formatDate, formatDateTime, todayIso } from "../../lib/format";
import { setIn } from "../../lib/formPath";
import { assessmentPayload, emptyForm, validateAssessment, type FormContext, type RegistrationForm } from "../../lib/registrationForm";
import { assessmentFormFromSummary, displayValue, recordRows, type RecordLike, type SummaryRow } from "../../lib/registrationSummary";
import { PageState } from "../PageState";
import { Button } from "../ui/button";
import { Card } from "../ui/card";
import { CardSkeleton } from "../ui/kit";
import { Alert, StatusBadge } from "../ui/status";
import type { Kit } from "./controls";
import { StepAssessment } from "./StepAssessment";

const PREGNANCY_KEYS = [
  "pregnancy_status",
  "confirmation_date",
  "confirmation_source",
  "lmp_date",
  "edd",
  "pregnancy_type",
  "fetus_count",
  "previously_registered",
  "registration_source",
  "registration_source_other",
  "registered_at",
  "registered_by_name",
] as const;

function Block({ title, rows, children, empty }: { title: string; rows?: SummaryRow[]; children?: ReactNode; empty?: string }) {
  const nothing = (!rows || rows.length === 0) && !children;
  return (
    <section className="space-y-2 rounded-lg border border-line bg-surface p-4 shadow-card">
      <h3 className="font-semibold text-ink">{title}</h3>
      {nothing && empty && <p className="text-sm italic text-muted">{empty}</p>}
      {rows && rows.length > 0 && (
        <dl className="grid grid-cols-1 gap-x-6 gap-y-1.5 text-sm sm:grid-cols-[minmax(10rem,14rem)_1fr]">
          {rows.map((r) => (
            <div key={r.key} className="contents">
              <dt className="text-muted">{r.label}</dt>
              <dd className="text-ink">{r.value}</dd>
            </div>
          ))}
        </dl>
      )}
      {children}
    </section>
  );
}

function Withheld({ text }: { text: string }) {
  return (
    <p className="flex items-center gap-2 text-sm text-muted">
      <Lock aria-hidden className="size-4" />
      {text}
    </p>
  );
}

export function RegistrationSummaryPanel({ episodeId, facilityId }: { episodeId: string; facilityId: string }) {
  const { t, i18n } = useTranslation();
  const queryClient = useQueryClient();
  const has = (key: string) => i18n.exists(key);
  const query = useQuery({ queryKey: ["registration-summary", episodeId], queryFn: () => registrationApi.summary(episodeId) });
  const [editing, setEditing] = useState<RegistrationForm | null>(null);
  const [showErrors, setShowErrors] = useState(false);

  const s = query.data;
  const ctx: FormContext = useMemo(
    () => ({ today: todayIso(), canAssess: !!s?.can_record_assessment, canSetRisk: !!s?.can_set_risk, canConfirmDating: false }),
    [s],
  );
  const recordedTests = useMemo(() => new Set((s?.labs ?? []).filter((l) => l.test !== "OTHER").map((l) => l.test)), [s]);

  const save = useMutation({
    mutationFn: (form: RegistrationForm) => {
      const body = assessmentPayload(form.assessment, { canSetRisk: ctx.canSetRisk, skipTests: recordedTests });
      if (!body) return Promise.resolve(null);
      const version = (s?.assessment?.version as number | undefined) ?? null;
      return registrationApi.saveAssessment(episodeId, { ...body, expected_version: version });
    },
    onSuccess: (updated) => {
      if (updated) queryClient.setQueryData(["registration-summary", episodeId], updated);
      setEditing(null);
      setShowErrors(false);
    },
  });

  if (query.isPending) return <CardSkeleton lines={6} />;
  if (query.isError || !s) return <PageState kind="error" body={t("reg.summary.loadFailed")} />;

  const rows = (record: RecordLike | null | undefined, opts?: Parameters<typeof recordRows>[3]) => recordRows(record, t, has, opts);
  const ga =
    typeof s.pregnancy.gestational_weeks === "number"
      ? `${t("reg.dating.gaValue", { weeks: s.pregnancy.gestational_weeks, days: s.pregnancy.gestational_days })} · ${t(`reg.dating.trimester${s.pregnancy.trimester}`)}`
      : t("reg.dating.notAvailable");
  const eddBasis = s.pregnancy.edd_basis ? t(`reg.enum.eddBasis.${String(s.pregnancy.edd_basis)}`) : null;

  if (editing) {
    const errors = showErrors ? validateAssessment(editing.assessment, ctx) : {};
    const kit: Kit = { form: editing, set: (path, value) => setEditing((prev) => (prev ? setIn(prev, path, value) : prev)), errors, ctx, t };
    return (
      <Card className="space-y-6">
        <h2 className="text-lg font-semibold">{s.assessment ? t("reg.summary.updateAssessment") : t("reg.summary.completeAssessment")}</h2>
        <StepAssessment kit={kit} recordedTests={recordedTests} />
        {save.error && <Alert kind="problem">{save.error instanceof ApiError ? save.error.message : t("reg.failed")}</Alert>}
        <div className="flex flex-wrap gap-2 border-t border-line pt-4">
          <Button
            type="button"
            disabled={save.isPending}
            onClick={() => {
              if (Object.keys(validateAssessment(editing.assessment, ctx)).length > 0) {
                setShowErrors(true);
                return;
              }
              save.mutate(editing);
            }}
          >
            {t("reg.summary.saveAssessment")}
          </Button>
          <Button type="button" variant="secondary" onClick={() => setEditing(null)}>
            {t("reg.summary.cancel")}
          </Button>
        </div>
      </Card>
    );
  }

  const phones = (s.identity.phones as { value: string; label: string; verified_at: string | null }[] | undefined) ?? [];
  const medical = s.medical;
  return (
    <div className="space-y-4">
      <Card className="space-y-3">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold">{t("reg.summary.title")}</h2>
            <p className="text-sm text-muted">
              {t("reg.success.recordId")}: <span className="font-mono text-ink">{s.maternal_record_id}</span>
            </p>
          </div>
          {s.can_record_assessment && (
            <Button
              type="button"
              variant="secondary"
              onClick={() => setEditing({ ...emptyForm(facilityId), assessment: assessmentFormFromSummary(s.assessment) })}
            >
              <ClipboardCheck aria-hidden className="size-4" />
              {s.assessment ? t("reg.summary.updateAssessment") : t("reg.summary.completeAssessment")}
            </Button>
          )}
        </div>
        {save.isSuccess && <Alert kind="info">{t("reg.summary.assessmentSaved")}</Alert>}
        {s.pending.length > 0 && (
          <div>
            <h3 className="text-sm font-semibold uppercase tracking-wide text-muted">{t("reg.summary.pending")}</h3>
            <ul className="mt-2 flex flex-wrap gap-1.5">
              {s.pending.map((p) => (
                <li key={p.code}>
                  <StatusBadge kind="pending">{p.label}</StatusBadge>
                </li>
              ))}
            </ul>
          </div>
        )}
      </Card>

      <Block title={t("reg.steps.s1Title")} rows={rows(s.identity)}>
        {phones.length > 0 && (
          <ul className="space-y-1 text-sm">
            {phones.map((p) => (
              <li key={`${p.label}-${p.value}`}>
                <span className="text-muted">{p.label === "ALTERNATE" ? t("reg.f.alternate_phone") : t("reg.f.phone")}:</span> {p.value}
              </li>
            ))}
          </ul>
        )}
      </Block>

      <Block
        title={t("reg.steps.s2Title")}
        rows={[
          ...rows(s.pregnancy, { only: PREGNANCY_KEYS }),
          { key: "ga", label: t("reg.f.gestational_age"), value: ga },
          ...(eddBasis ? [{ key: "edd_basis", label: t("reg.f.edd_evidence"), value: eddBasis }] : []),
        ]}
      />

      <Block title={t("reg.steps.s3Title")} rows={rows(s.obstetric)} empty={s.history_withheld ? undefined : t("reg.notRecorded")}>
        {s.history_withheld && <Withheld text={t("reg.summary.historyWithheld")} />}
        {s.previous_pregnancies.map((pp, n) => (
          <div key={String(pp.id ?? n)} className="rounded-md border border-line p-3">
            <p className="text-sm font-semibold">
              {t("reg.f.previous_pregnancies")} {n + 1}
            </p>
            <SummaryList rows={rows(pp)} />
          </div>
        ))}
      </Block>

      <Block title={t("reg.steps.s4Title")} rows={rows(medical?.summary)} empty={s.history_withheld ? undefined : t("reg.notRecorded")}>
        {s.history_withheld && <Withheld text={t("reg.summary.historyWithheld")} />}
        {medical && (
          <>
            <EntryList title={t("reg.f.conditions")} entries={medical.conditions} render={(c) => rows(c)} />
            <EntryList title={t("reg.f.previous_surgery")} entries={medical.surgeries} render={(c) => rows(c)} />
            <EntryList title={t("reg.f.medications")} entries={medical.medications} render={(c) => rows(c)} />
            <EntryList title={t("reg.f.known_allergies")} entries={medical.allergies} render={(c) => rows(c)} />
            <EntryList title={t("reg.f.family_history")} entries={medical.family} render={(c) => rows(c, { groupOverride: { condition: "family" } })} />
            {(medical.legacy_reported_history || medical.legacy_allergies_medicines) && (
              <p className="text-sm text-muted">
                {[medical.legacy_reported_history, medical.legacy_allergies_medicines].filter(Boolean).join(" · ")}
              </p>
            )}
          </>
        )}
        {s.lifestyle_withheld ? (
          <Withheld text={t("reg.summary.withheld")} />
        ) : (
          s.lifestyle && (
            <div className="rounded-md border border-line p-3">
              <p className="text-sm font-semibold">{t("reg.section.lifestyle")}</p>
              <SummaryList rows={rows(s.lifestyle)} />
            </div>
          )
        )}
      </Block>

      <Block title={t("reg.steps.s5Title")} rows={rows(s.assessment)} empty={t("reg.summary.noAssessment")}>
        {s.vitals.length > 0 && (
          <ul className="space-y-1 text-sm">
            {s.vitals.map((v, n) => (
              <li key={n}>
                <span className="text-muted">{v.name}:</span> {v.value} {v.unit ?? ""}
                <span className="text-muted">
                  {" · "}
                  {formatDate(v.observed_on)} · {displayValue("source", v.source, t, { source: "obsSource" })}
                  {v.recorded_by_name ? ` · ${t("reg.summary.enteredBy", { name: v.recorded_by_name })}` : ""}
                </span>
              </li>
            ))}
          </ul>
        )}
        {s.labs.length > 0 && (
          <ul className="divide-y divide-line rounded-md border border-line text-sm">
            {s.labs.map((l) => (
              <li key={l.id} className="flex flex-wrap items-center justify-between gap-2 p-2">
                <span>
                  <span className="font-medium">{l.test === "OTHER" ? l.test_name : t(`reg.enum.lab.${l.test}`)}</span>
                  {" · "}
                  {t(`reg.enum.labStatus.${l.status}`)}
                  {l.withheld ? (
                    <span className="ml-2 text-muted">({t("reg.summary.sensitiveWithheld")})</span>
                  ) : (
                    l.result_text && <span className="ml-2">{`${l.result_text} ${l.unit ?? ""}`.trim()}</span>
                  )}
                </span>
                <span className="text-muted">
                  {l.entered_by_name ? t("reg.summary.enteredBy", { name: l.entered_by_name }) : ""}
                  {l.status === "COMPLETED" &&
                    ` · ${l.verified_by_name ? t("reg.summary.verifiedBy", { name: l.verified_by_name }) : t("reg.summary.unverified")}`}
                </span>
              </li>
            ))}
          </ul>
        )}
        <div className="rounded-md border border-line p-3 text-sm">
          <p className="font-semibold">{t("reg.summary.risk")}</p>
          {s.risk ? (
            <p>
              {t(`reg.enum.risk.${s.risk.status}`)}
              <span className="text-muted">
                {" · "}
                {t("reg.summary.riskBy", { name: s.risk.recorded_by_name ?? "–", date: formatDateTime(s.risk.recorded_at) })}
              </span>
            </p>
          ) : (
            <p className="text-muted">{t("reg.summary.noRisk")}</p>
          )}
        </div>
      </Block>

      <Block
        title={t("reg.steps.s6Title")}
        rows={rows(s.assignment, {
          only: ["coordinator_name", "doctor_name", "nurse_name", "asha_name", "anganwadi_worker_name", "preferred_delivery_facility", "referral_facility"],
        })}
        empty={t("reg.notRecorded")}
      />
      <p className="text-sm text-muted">{t("reg.summary.documentsHint")}</p>
    </div>
  );
}

function SummaryList({ rows }: { rows: SummaryRow[] }) {
  return (
    <dl className="mt-1 grid grid-cols-1 gap-x-6 gap-y-1 text-sm sm:grid-cols-[minmax(10rem,14rem)_1fr]">
      {rows.map((r) => (
        <div key={r.key} className="contents">
          <dt className="text-muted">{r.label}</dt>
          <dd>{r.value}</dd>
        </div>
      ))}
    </dl>
  );
}

function EntryList({ title, entries, render }: { title: string; entries: RecordLike[]; render: (e: RecordLike) => SummaryRow[] }) {
  if (entries.length === 0) return null;
  return (
    <div className="space-y-2">
      <p className="text-sm font-semibold">{title}</p>
      {entries.map((e, n) => (
        <div key={String(e.id ?? n)} className="rounded-md border border-line p-3">
          <SummaryList rows={render(e)} />
        </div>
      ))}
    </div>
  );
}


import { useMutation, useQuery } from "@tanstack/react-query";
import { ClipboardCheck, Footprints, Plus, Ruler, Send, ShieldCheck, Syringe, Trash2 } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import {
  childCareApi,
  MEASUREMENT_UNITS,
  type ChildCare,
  type ChildReferral,
  type Dose,
  type DoseEvidence,
  type DoseOutcome,
  type GuardianEvidence,
  type GuardianLink,
  type GuardianRelationship,
  type GuardianScope,
  type MeasurementKind,
  type MeasurementSource,
  type MilestoneObservation,
} from "../../api/childCare";
import { formatDate, todayIso } from "../../lib/format";
import { ActionError, InlineForm, useActionError } from "../care/shared";
import { newKey, StaffSelect, useEnumLabel } from "../birth/shared";
import { errorStateKind, PageState } from "../PageState";
import { Button } from "../ui/button";
import { Card, CardHeader } from "../ui/card";
import { Field, Input, Select, Textarea } from "../ui/field";
import { CardSkeleton, SampleBadge } from "../ui/kit";
import { Alert, StatusBadge, type StatusKind } from "../ui/status";

const DOSE_KIND: Record<Dose["status"], StatusKind> = { PLANNED: "pending", ADMINISTERED: "confirmed", REPORTED: "neutral", UNKNOWN: "unknown", CANCELLED: "neutral" };
const SOURCES: MeasurementSource[] = ["MEASURED_HERE", "ANGANWADI", "OUTSIDE_RECORD", "FAMILY_REPORT"];

function PlanCard({ childId, care }: { childId: string; care: ChildCare }) {
  const { t } = useTranslation();
  const errors = useActionError([["childCare", childId]]);
  const [open, setOpen] = useState(false);
  const [ref, setRef] = useState(care.plan?.schedule_reference ?? "");
  const [rows, setRows] = useState<{ vaccine: string; dose_label: string; planned_on: string }[]>(
    care.doses.filter((d) => d.status === "PLANNED").map((d) => ({ vaccine: d.vaccine, dose_label: d.dose_label, planned_on: d.planned_on ?? "" })),
  );
  const approve = useMutation({
    mutationFn: () => childCareApi.approvePlan(childId, { schedule_reference: ref, note: null, doses: rows.filter((r) => r.vaccine && r.dose_label).map((r) => ({ ...r, planned_on: r.planned_on || null })) }),
    onSuccess: () => {
      setOpen(false);
      errors.reload();
    },
    onError: errors.onError,
  });
  return (
    <Card>
      <CardHeader
        icon={ClipboardCheck}
        title={t("sg5.plan.title")}
        description={care.plan ? t("sg5.plan.current", { n: care.plan.version_no, name: care.plan.approved_by_name ?? "", ref: care.plan.schedule_reference }) : t("sg5.plan.none")}
        actions={
          <>
            <SampleBadge label={t("sg5.plan.noInvented")} />
            {care.can_approve_plan && !open && <Button size="sm" onClick={() => setOpen(true)}>{care.plan ? t("sg5.plan.change") : t("sg5.plan.approve")}</Button>}
          </>
        }
      />
      <ActionError message={errors.message} />
      {care.plan_history.length > 0 && <p className="text-sm text-muted">{t("sg5.plan.history", { count: care.plan_history.length })}</p>}
      {open && (
        <InlineForm onSubmit={() => approve.mutate()} onCancel={() => setOpen(false)} submitLabel={t("sg5.plan.approveSubmit")} busy={approve.isPending}>
          <Alert kind="info">{t("sg5.plan.explain")}</Alert>
          <Field label={t("sg5.plan.reference")} htmlFor="pl-ref">
            <Input id="pl-ref" required maxLength={200} value={ref} onChange={(e) => setRef(e.target.value)} />
          </Field>
          {rows.map((r, i) => (
            <div key={i} className="grid gap-2 sm:grid-cols-[2fr_1fr_1fr_auto] sm:items-end">
              <Field label={t("sg5.dose.vaccine")} htmlFor={`pl-v-${i}`}>
                <Input id={`pl-v-${i}`} value={r.vaccine} onChange={(e) => setRows(rows.map((x, j) => (j === i ? { ...x, vaccine: e.target.value } : x)))} />
              </Field>
              <Field label={t("sg5.dose.dose")} htmlFor={`pl-d-${i}`}>
                <Input id={`pl-d-${i}`} value={r.dose_label} onChange={(e) => setRows(rows.map((x, j) => (j === i ? { ...x, dose_label: e.target.value } : x)))} />
              </Field>
              <Field label={t("sg5.dose.plannedOn")} htmlFor={`pl-p-${i}`}>
                <Input id={`pl-p-${i}`} type="date" value={r.planned_on} onChange={(e) => setRows(rows.map((x, j) => (j === i ? { ...x, planned_on: e.target.value } : x)))} />
              </Field>
              <Button type="button" size="sm" variant="ghost" aria-label={t("sg5.plan.removeRow")} onClick={() => setRows(rows.filter((_, j) => j !== i))}>
                <Trash2 aria-hidden className="size-4" />
              </Button>
            </div>
          ))}
          <Button type="button" size="sm" variant="secondary" onClick={() => setRows([...rows, { vaccine: "", dose_label: "", planned_on: "" }])}>
            <Plus aria-hidden className="size-4" /> {t("sg5.plan.addRow")}
          </Button>
        </InlineForm>
      )}
    </Card>
  );
}

function DosesCard({ childId, care }: { childId: string; care: ChildCare }) {
  const { t } = useTranslation();
  const label = useEnumLabel();
  const errors = useActionError([["childCare", childId]]);
  const [open, setOpen] = useState(false);
  const [key, setKey] = useState(newKey);
  const [form, setForm] = useState({ vaccine: "", dose_label: "", outcome: "REPORTED" as DoseOutcome, given_on: "", provider: "", evidence: "MCP_CARD" as DoseEvidence });
  const record = useMutation({
    mutationFn: () =>
      childCareApi.recordDose(
        childId,
        {
          vaccine: form.vaccine,
          dose_label: form.dose_label,
          outcome: form.outcome,
          given_on: form.outcome === "UNKNOWN" ? null : form.given_on || null,
          given_on_precision: form.outcome === "UNKNOWN" || !form.given_on ? "UNKNOWN" : "EXACT",
          provider_name: form.provider || null,
          evidence: form.outcome === "UNKNOWN" ? "NONE" : form.evidence,
        },
        key,
      ),
    onSuccess: () => {
      setOpen(false);
      setKey(newKey());
      errors.clear();
      errors.reload();
    },
    onError: errors.onError,
  });
  const verify = useMutation({ mutationFn: (d: Dose) => childCareApi.verifyDose(d.id, d.version, "MCP_CARD"), onSuccess: errors.reload, onError: errors.onError });
  const inError = useMutation({ mutationFn: (d: Dose) => childCareApi.doseInError(d.id, d.version), onSuccess: errors.reload, onError: errors.onError });
  const start = (d?: Dose) => {
    setForm({ ...form, vaccine: d?.vaccine ?? "", dose_label: d?.dose_label ?? "" });
    setOpen(true);
  };
  return (
    <Card>
      <CardHeader icon={Syringe} title={t("sg5.dose.title")} description={t("sg5.dose.description")} actions={!open ? <Button size="sm" variant="secondary" onClick={() => start()}>{t("sg5.dose.record")}</Button> : null} />
      <ActionError message={errors.message} />
      {care.doses.length === 0 && <p className="text-muted">{t("sg5.dose.none")}</p>}
      <ul className="divide-y divide-line/70">
        {care.doses.map((d) => (
          <li key={d.id} className="flex flex-wrap items-start justify-between gap-2 py-3">
            <div>
              <p className="font-semibold">
                {d.vaccine} · {t("sg5.dose.doseN", { n: d.dose_label })}
              </p>
              <p className="text-sm text-muted">
                {d.planned_on ? `${t("sg5.dose.plannedOn")}: ${formatDate(d.planned_on)}` : t("sg5.dose.notOnPlan")}
                {d.given_on ? ` · ${t("sg5.dose.given")}: ${formatDate(d.given_on)}` : ""}
                {d.provider_name ? ` · ${d.provider_name}` : ""}
                {d.evidence !== "NONE" ? ` · ${label(d.evidence)}` : ""}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge kind={DOSE_KIND[d.status]}>{label(d.status)}</StatusBadge>
              {d.verification !== "NOT_APPLICABLE" && <StatusBadge kind={d.verification === "VERIFIED" ? "confirmed" : "pending"}>{label(d.verification)}</StatusBadge>}
              {(d.status === "PLANNED" || d.status === "UNKNOWN") && <Button size="sm" variant="secondary" onClick={() => start(d)}>{t("sg5.dose.recordThis")}</Button>}
              {care.can_verify_doses && d.status === "REPORTED" && d.verification === "UNVERIFIED" && (
                <Button size="sm" onClick={() => verify.mutate(d)}>{t("sg5.dose.verifyCard")}</Button>
              )}
              {care.can_verify_doses && (d.status === "REPORTED" || d.status === "ADMINISTERED" || d.status === "UNKNOWN") && (
                <Button size="sm" variant="ghost" onClick={() => inError.mutate(d)}>{t("sg5.dose.inError")}</Button>
              )}
            </div>
          </li>
        ))}
      </ul>
      {open && (
        <InlineForm onSubmit={() => record.mutate()} onCancel={() => setOpen(false)} submitLabel={t("sg4.save")} busy={record.isPending}>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label={t("sg5.dose.vaccine")} htmlFor="ds-v">
              <Input id="ds-v" required maxLength={60} value={form.vaccine} onChange={(e) => setForm({ ...form, vaccine: e.target.value })} />
            </Field>
            <Field label={t("sg5.dose.dose")} htmlFor="ds-d">
              <Input id="ds-d" required maxLength={30} value={form.dose_label} onChange={(e) => setForm({ ...form, dose_label: e.target.value })} />
            </Field>
          </div>
          <Field label={t("sg5.dose.what")} htmlFor="ds-o">
            <Select id="ds-o" value={form.outcome} onChange={(e) => setForm({ ...form, outcome: e.target.value as DoseOutcome })}>
              {(care.can_verify_doses ? ["ADMINISTERED", "REPORTED", "UNKNOWN"] : ["REPORTED", "UNKNOWN"]).map((o) => (
                <option key={o} value={o}>{t(`sg5.dose.outcome${o}`)}</option>
              ))}
            </Select>
          </Field>
          {form.outcome !== "UNKNOWN" && (
            <>
              <Field label={t("sg5.dose.given")} htmlFor="ds-g" hint={form.outcome === "REPORTED" ? t("sg5.dose.leaveBlank") : undefined}>
                <Input id="ds-g" type="date" max={todayIso()} required={form.outcome === "ADMINISTERED"} value={form.given_on} onChange={(e) => setForm({ ...form, given_on: e.target.value })} />
              </Field>
              <Field label={t("sg5.dose.where")} htmlFor="ds-p">
                <Input id="ds-p" maxLength={200} value={form.provider} onChange={(e) => setForm({ ...form, provider: e.target.value })} />
              </Field>
              <Field label={t("sg5.dose.evidence")} htmlFor="ds-e">
                <Select id="ds-e" value={form.evidence} onChange={(e) => setForm({ ...form, evidence: e.target.value as DoseEvidence })}>
                  {(["MCP_CARD", "OFFICIAL_RECORD", "FAMILY_VERBAL", "NONE"] as const).map((x) => (
                    <option key={x} value={x}>{label(x)}</option>
                  ))}
                </Select>
              </Field>
            </>
          )}
        </InlineForm>
      )}
    </Card>
  );
}

function MeasurementsCard({ childId, care }: { childId: string; care: ChildCare }) {
  const { t } = useTranslation();
  const label = useEnumLabel();
  const errors = useActionError([["childCare", childId]]);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ kind: "WEIGHT" as MeasurementKind, other: "", value: "", unit: "kg", on: todayIso(), source: "MEASURED_HERE" as MeasurementSource });
  const save = useMutation({
    mutationFn: () => childCareApi.recordMeasurement(childId, { kind: form.kind, other_name: form.kind === "OTHER" ? form.other : null, value: form.value, unit: form.unit, measured_on: form.on, source: form.source }),
    onSuccess: () => {
      setOpen(false);
      setForm({ ...form, value: "" });
      errors.reload();
    },
    onError: errors.onError,
  });
  const current = care.measurements.filter((m) => !m.superseded_at);
  return (
    <Card>
      <CardHeader icon={Ruler} title={t("sg5.measure.title")} description={t("sg5.measure.description")} actions={!open ? <Button size="sm" variant="secondary" onClick={() => setOpen(true)}>{t("sg5.measure.add")}</Button> : null} />
      <ActionError message={errors.message} />
      {current.length === 0 ? (
        <p className="text-muted">{t("sg5.measure.none")}</p>
      ) : (
        <table className="w-full text-left text-sm">
          <thead className="text-faint">
            <tr>
              <th className="py-1">{t("sg5.measure.date")}</th>
              <th>{t("sg5.measure.what")}</th>
              <th>{t("sg5.measure.value")}</th>
              <th>{t("sg4.source")}</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line/70">
            {current.map((m) => (
              <tr key={m.id}>
                <td className="py-2">{formatDate(m.measured_on)}</td>
                <td>{m.other_name ?? label(m.kind)}</td>
                <td className="tabular font-semibold">
                  {m.value} {m.unit}
                </td>
                <td>{label(m.source)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {open && (
        <InlineForm onSubmit={() => save.mutate()} onCancel={() => setOpen(false)} submitLabel={t("sg4.save")} busy={save.isPending}>
          <Alert kind="info">{t("sg5.measure.raw")}</Alert>
          <Field label={t("sg5.measure.what")} htmlFor="ms-k">
            <Select id="ms-k" value={form.kind} onChange={(e) => { const k = e.target.value as MeasurementKind; setForm({ ...form, kind: k, unit: MEASUREMENT_UNITS[k][0] }); }}>
              {(Object.keys(MEASUREMENT_UNITS) as MeasurementKind[]).map((k) => (
                <option key={k} value={k}>{label(k)}</option>
              ))}
            </Select>
          </Field>
          {form.kind === "OTHER" && (
            <Field label={t("sg5.measure.otherName")} htmlFor="ms-o">
              <Input id="ms-o" required maxLength={100} value={form.other} onChange={(e) => setForm({ ...form, other: e.target.value })} />
            </Field>
          )}
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label={t("sg5.measure.value")} htmlFor="ms-v">
              <Input id="ms-v" required inputMode="decimal" pattern="[0-9]+([.][0-9]{1,3})?" value={form.value} onChange={(e) => setForm({ ...form, value: e.target.value })} />
            </Field>
            <Field label={t("sg5.measure.unit")} htmlFor="ms-u">
              <Select id="ms-u" value={form.unit} onChange={(e) => setForm({ ...form, unit: e.target.value })}>
                {MEASUREMENT_UNITS[form.kind].map((u) => (
                  <option key={u} value={u}>{u}</option>
                ))}
              </Select>
            </Field>
          </div>
          <Field label={t("sg5.measure.date")} htmlFor="ms-d">
            <Input id="ms-d" type="date" required max={todayIso()} value={form.on} onChange={(e) => setForm({ ...form, on: e.target.value })} />
          </Field>
          <Field label={t("sg4.source")} htmlFor="ms-s">
            <Select id="ms-s" value={form.source} onChange={(e) => setForm({ ...form, source: e.target.value as MeasurementSource })}>
              {SOURCES.map((s) => (
                <option key={s} value={s}>{label(s)}</option>
              ))}
            </Select>
          </Field>
        </InlineForm>
      )}
    </Card>
  );
}

function MilestonesCard({ childId, care }: { childId: string; care: ChildCare }) {
  const { t } = useTranslation();
  const label = useEnumLabel();
  const errors = useActionError([["childCare", childId]]);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ milestone: "", observation: "REPORTED_SEEN" as MilestoneObservation, on: todayIso(), source: "FAMILY_REPORT" as MeasurementSource });
  const save = useMutation({
    mutationFn: () => childCareApi.recordMilestone(childId, { milestone: form.milestone, observation: form.observation, reported_on: form.on, source: form.source, note: null }),
    onSuccess: () => {
      setOpen(false);
      errors.reload();
    },
    onError: errors.onError,
  });
  return (
    <Card>
      <CardHeader icon={Footprints} title={t("sg5.milestone.title")} description={t("sg5.milestone.description")} actions={!open ? <Button size="sm" variant="secondary" onClick={() => setOpen(true)}>{t("sg5.milestone.add")}</Button> : null} />
      <ActionError message={errors.message} />
      <ul className="space-y-2">
        {care.milestones.map((m) => (
          <li key={m.id} className="text-sm">
            <span className="font-semibold">{m.milestone}</span> · {label(m.observation)} · {formatDate(m.reported_on)} · {label(m.source)}
          </li>
        ))}
      </ul>
      {open && (
        <InlineForm onSubmit={() => save.mutate()} onCancel={() => setOpen(false)} submitLabel={t("sg4.save")} busy={save.isPending}>
          <Field label={t("sg5.milestone.name")} htmlFor="mi-n" hint={t("sg5.milestone.hint")}>
            <Input id="mi-n" required maxLength={120} value={form.milestone} onChange={(e) => setForm({ ...form, milestone: e.target.value })} />
          </Field>
          <Field label={t("sg5.milestone.observed")} htmlFor="mi-o">
            <Select id="mi-o" value={form.observation} onChange={(e) => setForm({ ...form, observation: e.target.value as MilestoneObservation })}>
              {(["REPORTED_SEEN", "REPORTED_NOT_YET", "UNKNOWN"] as const).map((o) => (
                <option key={o} value={o}>{label(o)}</option>
              ))}
            </Select>
          </Field>
          <Field label={t("sg5.measure.date")} htmlFor="mi-d">
            <Input id="mi-d" type="date" max={todayIso()} value={form.on} onChange={(e) => setForm({ ...form, on: e.target.value })} />
          </Field>
        </InlineForm>
      )}
    </Card>
  );
}

const NEXT: Record<ChildReferral["status"], string[]> = { SENT: ["CONTACTED", "ATTENDED"], CONTACTED: ["ATTENDED"], ATTENDED: ["ADVICE_RECEIVED"], ADVICE_RECEIVED: [], CLOSED: [] };

function ReferralsCard({ childId, facilityId, care }: { childId: string; facilityId: string; care: ChildCare }) {
  const { t } = useTranslation();
  const label = useEnumLabel();
  const errors = useActionError([["childCare", childId]]);
  const [open, setOpen] = useState(false);
  const [key, setKey] = useState(newKey);
  const [form, setForm] = useState({ destination: "", instruction: "", owner: "" });
  const create = useMutation({
    mutationFn: () => childCareApi.refer(childId, { destination_name: form.destination, clinician_instruction: form.instruction || null, owner_staff_user_id: form.owner }, key),
    onSuccess: () => {
      setOpen(false);
      setKey(newKey());
      errors.reload();
    },
    onError: errors.onError,
  });
  const step = useMutation({ mutationFn: ({ r, to, reason }: { r: ChildReferral; to: string; reason: string | null }) => childCareApi.referralStep(r.id, r.version, to, reason), onSuccess: errors.reload, onError: errors.onError });
  return (
    <Card>
      <CardHeader icon={Send} title={t("sg5.referral.title")} description={t("sg5.referral.description")} actions={care.can_refer && !open ? <Button size="sm" variant="secondary" onClick={() => setOpen(true)}>{t("sg5.referral.add")}</Button> : null} />
      <ActionError message={errors.message} />
      <ul className="space-y-2">
        {care.referrals.map((r) => (
          <li key={r.id} className="rounded-lg border border-line p-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="font-semibold">{r.destination_name}</p>
              <StatusBadge kind={r.status === "CLOSED" ? "neutral" : "pending"}>{label(r.status)}</StatusBadge>
            </div>
            {r.clinician_instruction && <p className="text-sm whitespace-pre-wrap">{r.clinician_instruction}</p>}
            <p className="text-sm text-muted">{t("sg5.referral.owner", { name: r.owner_name ?? "" })}</p>
            {r.status !== "CLOSED" && (
              <div className="mt-2 flex flex-wrap gap-2">
                {NEXT[r.status].map((to) => (
                  <Button key={to} size="sm" variant="secondary" onClick={() => step.mutate({ r, to, reason: null })}>{label(to)}</Button>
                ))}
                <Button size="sm" variant="ghost" onClick={() => step.mutate({ r, to: "CLOSED", reason: "FOLLOW_UP_COMPLETED" })}>{t("sg5.referral.closeDone")}</Button>
              </div>
            )}
          </li>
        ))}
      </ul>
      {open && (
        <InlineForm onSubmit={() => create.mutate()} onCancel={() => setOpen(false)} submitLabel={t("sg4.save")} busy={create.isPending}>
          <Field label={t("sg5.referral.destination")} htmlFor="rf-d">
            <Input id="rf-d" required maxLength={200} value={form.destination} onChange={(e) => setForm({ ...form, destination: e.target.value })} />
          </Field>
          <Field label={t("sg5.referral.instruction")} htmlFor="rf-i">
            <Textarea id="rf-i" maxLength={2000} value={form.instruction} onChange={(e) => setForm({ ...form, instruction: e.target.value })} />
          </Field>
          <StaffSelect id="rf-o" label={t("sg5.referral.ownerLabel")} facilityId={facilityId} value={form.owner} onChange={(v) => setForm({ ...form, owner: v })} />
        </InlineForm>
      )}
    </Card>
  );
}

function GuardiansCard({ childId }: { childId: string }) {
  const { t } = useTranslation();
  const label = useEnumLabel();
  const errors = useActionError([["guardians", childId]]);
  const list = useQuery({ queryKey: ["guardians", childId], queryFn: () => childCareApi.guardians(childId) });
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ name: "", relationship: "GRANDPARENT" as GuardianRelationship, scopes: ["REMINDERS"] as GuardianScope[] });
  const [evidence, setEvidence] = useState<GuardianEvidence>("ID_DOCUMENT");
  const [checked, setChecked] = useState<Record<string, string>>({});
  const add = useMutation({
    mutationFn: () => childCareApi.addGuardian(childId, { full_name: form.name, relationship: form.relationship, scopes: form.scopes }),
    onSuccess: () => {
      setOpen(false);
      errors.reload();
    },
    onError: errors.onError,
  });
  const verify = useMutation({ mutationFn: (g: GuardianLink) => childCareApi.verifyGuardian(g.id, g.version, evidence), onSuccess: errors.reload, onError: errors.onError });
  const revoke = useMutation({ mutationFn: (g: GuardianLink) => childCareApi.revokeGuardian(g.id, g.version, "RELATIONSHIP_CHANGED"), onSuccess: errors.reload, onError: errors.onError });
  const check = async (g: GuardianLink) => {
    const r = await childCareApi.checkGuardian(g.id, "CHILD_RECORD").catch(() => null);
    setChecked({ ...checked, [g.id]: r ? (r.allowed ? t("sg5.guardian.allowed") : t("sg5.guardian.notAllowed", { reason: label(r.reason) })) : t("states.errorBody") });
  };
  return (
    <Card>
      <CardHeader icon={ShieldCheck} title={t("sg5.guardian.title")} description={t("sg5.guardian.description")} actions={!open ? <Button size="sm" variant="secondary" onClick={() => setOpen(true)}>{t("sg5.guardian.add")}</Button> : null} />
      <ActionError message={errors.message} />
      {list.isPending ? <CardSkeleton lines={2} /> : (list.data ?? []).length === 0 && <p className="text-muted">{t("sg5.guardian.none")}</p>}
      <ul className="space-y-2">
        {(list.data ?? []).map((g) => (
          <li key={g.id} className="rounded-lg border border-line p-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="font-semibold">
                {g.guardian_name} · {label(g.relationship)}
              </p>
              <StatusBadge kind={g.status === "VERIFIED" ? "confirmed" : g.status === "REVOKED" ? "neutral" : "pending"}>{label(g.status)}</StatusBadge>
            </div>
            <p className="text-sm text-muted">{g.scopes.map((s) => label(s)).join(", ")}</p>
            <div className="mt-2 flex flex-wrap items-center gap-2">
              {g.status === "UNVERIFIED" && (
                <>
                  <Select aria-label={t("sg5.guardian.evidence")} value={evidence} onChange={(e) => setEvidence(e.target.value as GuardianEvidence)} className="w-auto">
                    {(["KNOWN_IN_PERSON", "ID_DOCUMENT", "MCP_CARD", "OFFICIAL_ORDER", "OTHER"] as const).map((x) => (
                      <option key={x} value={x}>{label(x)}</option>
                    ))}
                  </Select>
                  <Button size="sm" onClick={() => verify.mutate(g)}>{t("sg5.guardian.verify")}</Button>
                </>
              )}
              {g.status !== "REVOKED" && <Button size="sm" variant="ghost" onClick={() => revoke.mutate(g)}>{t("sg5.guardian.revoke")}</Button>}
              <Button size="sm" variant="secondary" onClick={() => void check(g)}>{t("sg5.guardian.check")}</Button>
              {checked[g.id] && <span className="text-sm">{checked[g.id]}</span>}
            </div>
          </li>
        ))}
      </ul>
      {open && (
        <InlineForm onSubmit={() => add.mutate()} onCancel={() => setOpen(false)} submitLabel={t("sg4.save")} busy={add.isPending}>
          <Alert kind="info">{t("sg5.guardian.grantsNothing")}</Alert>
          <Field label={t("sg5.guardian.name")} htmlFor="gd-n">
            <Input id="gd-n" required maxLength={200} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          </Field>
          <Field label={t("sg5.guardian.relationship")} htmlFor="gd-r">
            <Select id="gd-r" value={form.relationship} onChange={(e) => setForm({ ...form, relationship: e.target.value as GuardianRelationship })}>
              {(["MOTHER", "FATHER", "GRANDPARENT", "OTHER_RELATIVE", "LEGAL_GUARDIAN", "OTHER"] as const).map((x) => (
                <option key={x} value={x}>{label(x)}</option>
              ))}
            </Select>
          </Field>
          <fieldset>
            <legend className="text-sm font-semibold">{t("sg5.guardian.scopes")}</legend>
            {(["NEXT_STEP", "REMINDERS", "CHILD_RECORD"] as const).map((s) => (
              <label key={s} className="mr-4 inline-flex min-h-10 items-center gap-2">
                <input type="checkbox" checked={form.scopes.includes(s)} onChange={(e) => setForm({ ...form, scopes: e.target.checked ? [...form.scopes, s] : form.scopes.filter((x) => x !== s) })} />
                {label(s)}
              </label>
            ))}
          </fieldset>
        </InlineForm>
      )}
    </Card>
  );
}

/** The child's own care: never depends on the mother's pregnancy record. */
export function ChildCarePanel({ childId, facilityId }: { childId: string; facilityId: string }) {
  const q = useQuery({ queryKey: ["childCare", childId], queryFn: () => childCareApi.care(childId) });
  if (q.isPending) return <CardSkeleton lines={4} />;
  if (q.isError) return <PageState kind={errorStateKind(q.error)} />;
  return (
    <div className="space-y-6">
      <PlanCard key={q.data.plan?.id ?? "none"} childId={childId} care={q.data} />
      <DosesCard childId={childId} care={q.data} />
      <MeasurementsCard childId={childId} care={q.data} />
      <MilestonesCard childId={childId} care={q.data} />
      <ReferralsCard childId={childId} facilityId={facilityId} care={q.data} />
      <GuardiansCard childId={childId} />
    </div>
  );
}

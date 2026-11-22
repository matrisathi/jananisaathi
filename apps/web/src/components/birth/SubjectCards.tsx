import { useMutation, useQuery } from "@tanstack/react-query";
import { ArrowRightLeft, BedDouble, CalendarCheck, DoorOpen, PauseCircle } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import {
  birthApi,
  COMPLETION_SOURCES,
  CONTACT_TYPES,
  INFO_SOURCES,
  LOSS_KINDS,
  LOSS_SOURCES,
  type CompletionSource,
  type DatePrecision,
  type DischargeRecord,
  type FollowUpContact,
  type FollowUpContactType,
  type InfoSource,
  type LossKind,
  type LossReport,
  type LossReportSource,
  type MessagePause,
  type ReadmissionRecord,
  type SubjectRef,
  type Transfer,
} from "../../api/birth";
import { formatDate, formatDateTime, todayIso } from "../../lib/format";
import { ActionError, InlineForm, useActionError } from "../care/shared";
import { Button } from "../ui/button";
import { Card, CardHeader } from "../ui/card";
import { Field, Input, Select, Textarea } from "../ui/field";
import { SampleBadge } from "../ui/kit";
import { Alert, StatusBadge } from "../ui/status";
import { DateWithPrecision, datePrecisionText, newKey, StaffSelect, useEnumLabel } from "./shared";

/** Query keys that hold this subject's records. */
export function subjectKeys(s: SubjectRef) {
  return s.kind === "mother" ? [["postpartum", s.episodeId], ["birth", s.episodeId]] : [["child", s.childId]];
}

// --- discharge -------------------------------------------------------------------------------

export function DischargeCard({ subject, facilityId, discharges, canRecord }: { subject: SubjectRef; facilityId: string; discharges: DischargeRecord[]; canRecord: boolean }) {
  const { t } = useTranslation();
  const label = useEnumLabel();
  const errors = useActionError(subjectKeys(subject));
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ discharged_on: todayIso(), instructions: "", instructions_version: "", summary: "", outstanding_results: "", follow_up_note: "", teaching: "UNKNOWN" as "YES" | "NO" | "UNKNOWN", clinician: "" });
  const save = useMutation({
    mutationFn: () =>
      birthApi.discharge(subject, {
        discharged_on: form.discharged_on,
        instructions: form.instructions || null,
        instructions_version: form.instructions_version || null,
        summary: form.summary || null,
        outstanding_results: form.outstanding_results || null,
        follow_up_note: form.follow_up_note || null,
        teaching_acknowledged: form.teaching,
        responsible_clinician_staff_user_id: form.clinician || null,
      }),
    onSuccess: () => {
      setOpen(false);
      errors.clear();
      errors.reload();
    },
    onError: errors.onError,
  });
  const current = discharges.filter((d) => !d.superseded_at);
  const set = (k: keyof typeof form) => (v: string) => setForm((f) => ({ ...f, [k]: v }));
  return (
    <Card>
      <CardHeader
        icon={DoorOpen}
        title={t("sg4.discharge.title")}
        description={t(subject.kind === "mother" ? "sg4.discharge.mother" : "sg4.discharge.child")}
        actions={canRecord && !open ? <Button size="sm" onClick={() => setOpen(true)}>{t("sg4.discharge.record")}</Button> : null}
      />
      <ActionError message={errors.message} />
      {current.length === 0 && <p className="text-muted">{t("sg4.discharge.none")}</p>}
      <ul className="space-y-3">
        {discharges.map((d) => (
          <li key={d.id} className={d.superseded_at ? "rounded-lg border border-line p-3 opacity-60" : "rounded-lg border border-line p-3"}>
            <p className="font-semibold">
              {t("sg4.discharge.on", { date: formatDate(d.discharged_on) })}
              {d.superseded_at && <span className="ml-2 text-sm font-normal">({t("sg4.corrected")})</span>}
            </p>
            <p className="text-sm text-muted">{t("sg4.discharge.approvedBy", { name: d.approved_by_name ?? "" })}</p>
            {d.instructions && <p className="mt-2 whitespace-pre-wrap">{d.instructions}</p>}
            {d.follow_up_note && <p className="mt-1 text-sm">{t("sg4.discharge.followUp")}: {d.follow_up_note}</p>}
            {d.outstanding_results && <p className="mt-1 text-sm">{t("sg4.discharge.outstanding")}: {d.outstanding_results}</p>}
            <p className="mt-1 text-sm text-muted">{t("sg4.discharge.teaching")}: {label(d.teaching_acknowledged)}</p>
          </li>
        ))}
      </ul>
      {!canRecord && <p className="mt-3 text-sm text-muted">{t("sg4.discharge.clinicianOnly")}</p>}
      {open && (
        <InlineForm onSubmit={() => save.mutate()} onCancel={() => setOpen(false)} submitLabel={t("sg4.save")} busy={save.isPending}>
          <Alert kind="info">{t("sg4.discharge.noMetric")}</Alert>
          <Field label={t("sg4.discharge.date")} htmlFor="dc-date">
            <Input id="dc-date" type="date" required max={todayIso()} value={form.discharged_on} onChange={(e) => set("discharged_on")(e.target.value)} />
          </Field>
          <StaffSelect id="dc-clin" label={t("sg4.discharge.responsible")} facilityId={facilityId} value={form.clinician} onChange={set("clinician")} roles={["DOCTOR", "NURSE", "ANM"]} optional />
          <Field label={t("sg4.discharge.instructions")} htmlFor="dc-instr" hint={t("sg4.placeholderWording")}>
            <Textarea id="dc-instr" value={form.instructions} onChange={(e) => set("instructions")(e.target.value)} />
          </Field>
          <Field label={t("sg4.discharge.version")} htmlFor="dc-ver">
            <Input id="dc-ver" value={form.instructions_version} onChange={(e) => set("instructions_version")(e.target.value)} />
          </Field>
          <Field label={t("sg4.discharge.outstanding")} htmlFor="dc-out">
            <Input id="dc-out" value={form.outstanding_results} onChange={(e) => set("outstanding_results")(e.target.value)} />
          </Field>
          <Field label={t("sg4.discharge.followUp")} htmlFor="dc-fu">
            <Input id="dc-fu" value={form.follow_up_note} onChange={(e) => set("follow_up_note")(e.target.value)} />
          </Field>
          <Field label={t("sg4.discharge.teaching")} htmlFor="dc-teach">
            <Select id="dc-teach" value={form.teaching} onChange={(e) => set("teaching")(e.target.value)}>
              {(["YES", "NO", "UNKNOWN"] as const).map((v) => (
                <option key={v} value={v}>{label(v)}</option>
              ))}
            </Select>
          </Field>
        </InlineForm>
      )}
    </Card>
  );
}

// --- readmission -----------------------------------------------------------------------------

export function ReadmissionCard({ subject, readmissions, canRecord }: { subject: SubjectRef; readmissions: ReadmissionRecord[]; canRecord: boolean }) {
  const { t } = useTranslation();
  const label = useEnumLabel();
  const errors = useActionError(subjectKeys(subject));
  const [open, setOpen] = useState(false);
  const [kind, setKind] = useState<"READMISSION" | "SPECIAL_CARE">("READMISSION");
  const [date, setDate] = useState("");
  const [precision, setPrecision] = useState<DatePrecision>("EXACT");
  const [place, setPlace] = useState("");
  const [source, setSource] = useState<InfoSource>("FACILITY_RECORD");
  const [summary, setSummary] = useState("");
  const save = useMutation({
    mutationFn: () =>
      birthApi.readmit(subject, { kind, admitted_on: precision === "UNKNOWN" ? null : date, date_precision: precision, care_facility_name: place || null, source, summary: summary || null }),
    onSuccess: () => {
      setOpen(false);
      errors.clear();
      errors.reload();
    },
    onError: errors.onError,
  });
  return (
    <Card>
      <CardHeader
        icon={BedDouble}
        title={t("sg4.readmit.title")}
        description={t("sg4.readmit.description")}
        actions={canRecord && !open ? <Button size="sm" variant="secondary" onClick={() => setOpen(true)}>{t("sg4.readmit.record")}</Button> : null}
      />
      <ActionError message={errors.message} />
      {readmissions.length === 0 ? (
        <p className="text-muted">{t("sg4.readmit.none")}</p>
      ) : (
        <ul className="space-y-2">
          {readmissions.map((r) => (
            <li key={r.id} className="rounded-lg border border-line p-3">
              <p className="font-semibold">
                {label(r.kind)} · {datePrecisionText(r.admitted_on, r.date_precision, t("sg4.dateUnknown"), t("sg4.around"))}
              </p>
              <p className="text-sm text-muted">
                {r.care_facility_name ?? ""} · {t("sg4.source")}: {label(r.source)} · {r.recorded_by_name}
              </p>
              {r.summary && <p className="mt-1 whitespace-pre-wrap">{r.summary}</p>}
            </li>
          ))}
        </ul>
      )}
      {open && (
        <InlineForm onSubmit={() => save.mutate()} onCancel={() => setOpen(false)} submitLabel={t("sg4.save")} busy={save.isPending}>
          <Field label={t("sg4.readmit.kind")} htmlFor="ra-kind">
            <Select id="ra-kind" value={kind} onChange={(e) => setKind(e.target.value as "READMISSION" | "SPECIAL_CARE")}>
              <option value="READMISSION">{label("READMISSION")}</option>
              <option value="SPECIAL_CARE">{label("SPECIAL_CARE")}</option>
            </Select>
          </Field>
          <DateWithPrecision id="ra" label={t("sg4.readmit.date")} date={date} precision={precision} onDate={setDate} onPrecision={setPrecision} />
          <Field label={t("sg4.readmit.where")} htmlFor="ra-place">
            <Input id="ra-place" value={place} onChange={(e) => setPlace(e.target.value)} />
          </Field>
          <SourceSelect id="ra-src" value={source} onChange={setSource} />
          <Field label={t("sg4.readmit.summary")} htmlFor="ra-sum">
            <Textarea id="ra-sum" value={summary} onChange={(e) => setSummary(e.target.value)} />
          </Field>
        </InlineForm>
      )}
    </Card>
  );
}

export function SourceSelect({ id, value, onChange }: { id: string; value: InfoSource; onChange: (v: InfoSource) => void }) {
  const { t } = useTranslation();
  const label = useEnumLabel();
  return (
    <Field label={t("sg4.source")} htmlFor={id}>
      <Select id={id} value={value} onChange={(e) => onChange(e.target.value as InfoSource)}>
        {INFO_SOURCES.map((s) => (
          <option key={s} value={s}>{label(s)}</option>
        ))}
      </Select>
    </Field>
  );
}

// --- loss and message pause ------------------------------------------------------------------

function PauseStatus({ pause, canLift, subject }: { pause: MessagePause; canLift: boolean; subject: SubjectRef }) {
  const { t } = useTranslation();
  const errors = useActionError(subjectKeys(subject));
  const [reason, setReason] = useState("CLINICIAN_DECISION");
  const [open, setOpen] = useState(false);
  const lift = useMutation({
    mutationFn: () => birthApi.liftPause(pause.id, pause.version, reason),
    onSuccess: () => {
      setOpen(false);
      errors.reload();
    },
    onError: errors.onError,
  });
  return (
    <Alert kind={pause.active ? "pending" : "info"} title={pause.active ? t("sg4.pause.active") : t("sg4.pause.lifted")}>
      <p>{t("sg4.pause.counts", { paused: pause.paused_count })}</p>
      {pause.in_flight_count > 0 && <p>{t("sg4.pause.inFlight", { count: pause.in_flight_count })}</p>}
      <ActionError message={errors.message} />
      {pause.active && canLift && !open && (
        <Button size="sm" variant="secondary" className="mt-2" onClick={() => setOpen(true)}>
          {t("sg4.pause.lift")}
        </Button>
      )}
      {open && (
        <InlineForm onSubmit={() => lift.mutate()} onCancel={() => setOpen(false)} submitLabel={t("sg4.pause.lift")} busy={lift.isPending}>
          <p className="text-sm">{t("sg4.pause.liftNote")}</p>
          <Field label={t("sg4.reason")} htmlFor="lift-reason">
            <Select id="lift-reason" value={reason} onChange={(e) => setReason(e.target.value)}>
              {["REPORT_NOT_CONFIRMED", "FAMILY_ASKED_TO_RESUME", "CLINICIAN_DECISION", "RECORDED_IN_ERROR"].map((r) => (
                <option key={r} value={r}>{t(`sg4.enum.${r}`, { defaultValue: r.replace(/_/g, " ").toLowerCase() })}</option>
              ))}
            </Select>
          </Field>
        </InlineForm>
      )}
    </Alert>
  );
}

export function LossCard({
  subject,
  losses,
  activePause,
  canConfirm,
}: {
  subject: SubjectRef;
  losses: LossReport[];
  activePause: MessagePause | null;
  canConfirm: boolean;
}) {
  const { t } = useTranslation();
  const label = useEnumLabel();
  const errors = useActionError(subjectKeys(subject));
  const [open, setOpen] = useState(false);
  const [kind, setKind] = useState<LossKind>(subject.kind === "child" ? "NEONATAL_DEATH" : "UNKNOWN");
  const [source, setSource] = useState<LossReportSource>("FAMILY");
  const report = useMutation({
    mutationFn: () => birthApi.reportLoss(subject, { reported_kind: kind, report_source: source }),
    onSuccess: () => {
      setOpen(false);
      errors.clear();
      errors.reload();
    },
    onError: errors.onError,
  });
  const open_ = losses.find((l) => l.status === "REPORTED");
  return (
    <Card>
      <CardHeader
        icon={PauseCircle}
        title={t("sg4.loss.title")}
        description={t("sg4.loss.description")}
        actions={
          <>
            <SampleBadge label={t("sg4.placeholderBadge")} />
            {!open && !open_ && (
              <Button size="sm" variant="secondary" onClick={() => setOpen(true)}>
                {t("sg4.loss.report")}
              </Button>
            )}
          </>
        }
      />
      <ActionError message={errors.message} />
      {activePause && <PauseStatus pause={activePause} canLift={canConfirm} subject={subject} />}
      {open && (
        <InlineForm onSubmit={() => report.mutate()} onCancel={() => setOpen(false)} submitLabel={t("sg4.loss.submit")} busy={report.isPending}>
          <p>{t("sg4.loss.careful")}</p>
          <Field label={t("sg4.loss.kind")} htmlFor="loss-kind">
            <Select id="loss-kind" value={kind} onChange={(e) => setKind(e.target.value as LossKind)}>
              {LOSS_KINDS.map((k) => (
                <option key={k} value={k}>{label(k)}</option>
              ))}
            </Select>
          </Field>
          <Field label={t("sg4.loss.from")} htmlFor="loss-src">
            <Select id="loss-src" value={source} onChange={(e) => setSource(e.target.value as LossReportSource)}>
              {LOSS_SOURCES.map((k) => (
                <option key={k} value={k}>{label(k)}</option>
              ))}
            </Select>
          </Field>
        </InlineForm>
      )}
      <ul className="mt-3 space-y-3">
        {losses.map((l) => (
          <LossRow key={l.id} loss={l} canConfirm={canConfirm} subject={subject} />
        ))}
      </ul>
    </Card>
  );
}

function LossRow({ loss, canConfirm, subject }: { loss: LossReport; canConfirm: boolean; subject: SubjectRef }) {
  const { t } = useTranslation();
  const label = useEnumLabel();
  const errors = useActionError(subjectKeys(subject));
  const [open, setOpen] = useState(false);
  const [confirmed, setConfirmed] = useState(true);
  const [kind, setKind] = useState<LossKind>(loss.reported_kind);
  const [source, setSource] = useState<InfoSource>("FACILITY_RECORD");
  const confirm = useMutation({
    mutationFn: () =>
      birthApi.confirmLoss(loss.id, { expected_version: loss.version, confirmed, confirmed_kind: confirmed ? kind : null, confirmation_source: confirmed ? source : null }),
    onSuccess: () => {
      setOpen(false);
      errors.reload();
    },
    onError: errors.onError,
  });
  return (
    <li className="rounded-lg border border-line p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="font-semibold">{label(loss.reported_kind)}</p>
        <StatusBadge kind={loss.status === "REPORTED" ? "pending" : "neutral"}>{label(loss.status)}</StatusBadge>
      </div>
      <p className="text-sm text-muted">
        {t("sg4.loss.reportedBy", { name: loss.reported_by_name ?? "", when: formatDateTime(loss.reported_at) })} · {label(loss.report_source)}
      </p>
      {loss.confirmed_at && (
        <p className="text-sm">
          {t("sg4.loss.confirmedBy", { name: loss.confirmed_by_name ?? "" })} · {label(loss.confirmed_kind)} · {label(loss.confirmation_source)}
        </p>
      )}
      <ActionError message={errors.message} />
      {loss.status === "REPORTED" && canConfirm && !open && (
        <Button size="sm" className="mt-2" onClick={() => setOpen(true)}>
          {t("sg4.loss.review")}
        </Button>
      )}
      {open && (
        <InlineForm onSubmit={() => confirm.mutate()} onCancel={() => setOpen(false)} submitLabel={t("sg4.save")} busy={confirm.isPending}>
          <Field label={t("sg4.loss.outcome")} htmlFor="lc-yes">
            <Select id="lc-yes" value={confirmed ? "yes" : "no"} onChange={(e) => setConfirmed(e.target.value === "yes")}>
              <option value="yes">{t("sg4.loss.confirm")}</option>
              <option value="no">{t("sg4.loss.notConfirm")}</option>
            </Select>
          </Field>
          {confirmed && (
            <>
              <Field label={t("sg4.loss.kind")} htmlFor="lc-kind">
                <Select id="lc-kind" value={kind} onChange={(e) => setKind(e.target.value as LossKind)}>
                  {LOSS_KINDS.map((k) => (
                    <option key={k} value={k}>{label(k)}</option>
                  ))}
                </Select>
              </Field>
              <SourceSelect id="lc-src" value={source} onChange={setSource} />
            </>
          )}
          <p className="text-sm text-muted">{t("sg4.loss.pauseStays")}</p>
        </InlineForm>
      )}
    </li>
  );
}

// --- transfer ---------------------------------------------------------------------------------

export function TransferCard({ subject, facilityId, transfers, canTransfer }: { subject: SubjectRef; facilityId: string; transfers: Transfer[]; canTransfer: boolean }) {
  const { t } = useTranslation();
  const label = useEnumLabel();
  const errors = useActionError(subjectKeys(subject));
  const [open, setOpen] = useState(false);
  const [to, setTo] = useState("");
  const [owner, setOwner] = useState("");
  const [movedOn, setMovedOn] = useState("");
  const [note, setNote] = useState("");
  const destinations = useQuery({ queryKey: ["destinations", facilityId], queryFn: () => birthApi.destinations(facilityId), enabled: open && canTransfer });
  const request = useMutation({
    mutationFn: () =>
      birthApi.requestTransfer(subject, { to_facility_id: to, receiving_owner_staff_user_id: owner, moved_on: movedOn || null, moved_on_source: movedOn ? "STAFF_OBSERVED" : "UNKNOWN", handover_note: note || null }),
    onSuccess: () => {
      setOpen(false);
      errors.clear();
      errors.reload();
    },
    onError: errors.onError,
  });
  const cancel = useMutation({ mutationFn: (tr: Transfer) => birthApi.respondTransfer(tr.id, "cancel", tr.version), onSuccess: errors.reload, onError: errors.onError });
  const pending = transfers.find((x) => x.status === "REQUESTED");
  const staff = destinations.data?.find((d) => d.facility_id === to)?.staff ?? [];
  return (
    <Card>
      <CardHeader
        icon={ArrowRightLeft}
        title={t("sg4.transfer.title")}
        description={t("sg4.transfer.description")}
        actions={canTransfer && !pending && !open ? <Button size="sm" variant="secondary" onClick={() => setOpen(true)}>{t("sg4.transfer.start")}</Button> : null}
      />
      <ActionError message={errors.message} />
      {pending && <Alert kind="pending" title={t("sg4.transfer.waiting", { facility: pending.to_facility_name, name: pending.receiving_owner_name ?? "" })}>{t("sg4.transfer.waitingBody")}</Alert>}
      <ul className="mt-3 space-y-2">
        {transfers.map((x) => (
          <li key={x.id} className="rounded-lg border border-line p-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="font-semibold">{t("sg4.transfer.route", { from: x.from_facility_name, to: x.to_facility_name })}</p>
              <StatusBadge kind={x.status === "REQUESTED" ? "pending" : x.status === "ACCEPTED" ? "confirmed" : "neutral"}>{label(x.status)}</StatusBadge>
            </div>
            <p className="text-sm text-muted">
              {t("sg4.transfer.owner", { name: x.receiving_owner_name ?? "" })} · {t("sg4.transfer.openTasks", { count: x.open_task_count })}
              {x.moved_task_count !== null && ` · ${t("sg4.transfer.moved", { tasks: x.moved_task_count, contacts: x.moved_contact_count ?? 0 })}`}
            </p>
            {x.decline_reason && <p className="text-sm">{t("sg4.reason")}: {label(x.decline_reason)}</p>}
            {x.status === "REQUESTED" && canTransfer && (
              <Button size="sm" variant="secondary" className="mt-2" onClick={() => cancel.mutate(x)}>
                {t("sg4.transfer.cancel")}
              </Button>
            )}
          </li>
        ))}
      </ul>
      {open && (
        <InlineForm onSubmit={() => request.mutate()} onCancel={() => setOpen(false)} submitLabel={t("sg4.transfer.send")} busy={request.isPending}>
          <p className="text-sm text-muted">{t("sg4.transfer.sameOrg")}</p>
          <Field label={t("sg4.transfer.to")} htmlFor="tr-to">
            <Select id="tr-to" required value={to} onChange={(e) => { setTo(e.target.value); setOwner(""); }}>
              <option value="">{t("sg4.choose")}</option>
              {(destinations.data ?? []).map((d) => (
                <option key={d.facility_id} value={d.facility_id}>{d.facility_name}</option>
              ))}
            </Select>
          </Field>
          <Field label={t("sg4.transfer.receivingOwner")} htmlFor="tr-owner">
            <Select id="tr-owner" required value={owner} onChange={(e) => setOwner(e.target.value)}>
              <option value="">{t("sg4.choose")}</option>
              {staff.map((p) => (
                <option key={p.staff_user_id} value={p.staff_user_id}>{p.full_name} ({p.role})</option>
              ))}
            </Select>
          </Field>
          <Field label={t("sg4.transfer.movedOn")} htmlFor="tr-date">
            <Input id="tr-date" type="date" max={todayIso()} value={movedOn} onChange={(e) => setMovedOn(e.target.value)} />
          </Field>
          <Field label={t("sg4.transfer.note")} htmlFor="tr-note">
            <Input id="tr-note" maxLength={300} value={note} onChange={(e) => setNote(e.target.value)} />
          </Field>
        </InlineForm>
      )}
    </Card>
  );
}

// --- follow-up contacts -------------------------------------------------------------------------

export function ContactsCard({ subject, facilityId, contacts, title }: { subject: SubjectRef; facilityId: string; contacts: FollowUpContact[]; title: string }) {
  const { t } = useTranslation();
  const label = useEnumLabel();
  const errors = useActionError([...subjectKeys(subject), ["tasks"]]);
  const [open, setOpen] = useState(false);
  const [key, setKey] = useState(newKey);
  const [form, setForm] = useState({ label: "", contact_type: "HOME_VISIT" as FollowUpContactType, planned_on: todayIso(), owner: "", backup: "" });
  const create = useMutation({
    mutationFn: () =>
      birthApi.createContact(subject, { label: form.label, contact_type: form.contact_type, planned_on: form.planned_on, owner_staff_user_id: form.owner, backup_staff_user_id: form.backup || null }, key),
    onSuccess: () => {
      setOpen(false);
      setKey(newKey());
      errors.clear();
      errors.reload();
    },
    onError: errors.onError,
  });
  return (
    <Card>
      <CardHeader
        icon={CalendarCheck}
        title={title}
        description={t("sg4.contacts.description")}
        actions={
          <>
            <SampleBadge label={t("sg4.placeholderSchedule")} />
            {!open && <Button size="sm" variant="secondary" onClick={() => setOpen(true)}>{t("sg4.contacts.add")}</Button>}
          </>
        }
      />
      <ActionError message={errors.message} />
      {contacts.length === 0 && <p className="text-muted">{t("sg4.contacts.none")}</p>}
      <ul className="space-y-3">
        {contacts.map((c) => (
          <ContactRow key={c.id} contact={c} subject={subject} />
        ))}
      </ul>
      {open && (
        <InlineForm onSubmit={() => create.mutate()} onCancel={() => setOpen(false)} submitLabel={t("sg4.save")} busy={create.isPending}>
          <Field label={t("sg4.contacts.label")} htmlFor="ct-label" hint={t("sg4.contacts.labelHint")}>
            <Input id="ct-label" required maxLength={100} value={form.label} onChange={(e) => setForm({ ...form, label: e.target.value })} />
          </Field>
          <Field label={t("sg4.contacts.type")} htmlFor="ct-type">
            <Select id="ct-type" value={form.contact_type} onChange={(e) => setForm({ ...form, contact_type: e.target.value as FollowUpContactType })}>
              {CONTACT_TYPES.map((c) => (
                <option key={c} value={c}>{label(c)}</option>
              ))}
            </Select>
          </Field>
          <Field label={t("sg4.contacts.planned")} htmlFor="ct-date">
            <Input id="ct-date" type="date" required value={form.planned_on} onChange={(e) => setForm({ ...form, planned_on: e.target.value })} />
          </Field>
          <StaffSelect id="ct-owner" label={t("sg4.contacts.owner")} facilityId={facilityId} value={form.owner} onChange={(v) => setForm({ ...form, owner: v })} />
          <StaffSelect id="ct-backup" label={t("sg4.contacts.backup")} facilityId={facilityId} value={form.backup} onChange={(v) => setForm({ ...form, backup: v })} optional />
        </InlineForm>
      )}
    </Card>
  );
}

function ContactRow({ contact: c, subject }: { contact: FollowUpContact; subject: SubjectRef }) {
  const { t } = useTranslation();
  const label = useEnumLabel();
  const errors = useActionError([...subjectKeys(subject), ["tasks"], ["myContacts"]]);
  const [mode, setMode] = useState<"none" | "complete" | "cancel">("none");
  const [done, setDone] = useState({ completed_on: todayIso(), source: "IN_PERSON" as CompletionSource, note: "" });
  const [reason, setReason] = useState("NO_LONGER_NEEDED");
  const ok = () => {
    setMode("none");
    errors.clear();
    errors.reload();
  };
  const complete = useMutation({
    mutationFn: () => birthApi.completeContact(c.id, { expected_version: c.version, completed_on: done.completed_on, completion_source: done.source, outcome_note: done.note || null }),
    onSuccess: ok,
    onError: errors.onError,
  });
  const missed = useMutation({ mutationFn: () => birthApi.missContact(c.id, c.version), onSuccess: ok, onError: errors.onError });
  const cancel = useMutation({ mutationFn: () => birthApi.cancelContact(c.id, c.version, reason), onSuccess: ok, onError: errors.onError });
  const remind = useMutation({ mutationFn: () => birthApi.contactReminder(c.id), onSuccess: ok, onError: errors.onError });
  const kind = c.status === "COMPLETED" ? "confirmed" : c.status === "MISSED" ? "attention" : c.status === "CANCELLED" ? "neutral" : "pending";
  return (
    <li className="space-y-2 rounded-lg border border-line p-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="font-semibold">{c.label}</p>
          <p className="text-sm text-muted">
            {label(c.contact_type)} · {formatDate(c.planned_on)} · {c.owner_name}
            {c.backup_name ? ` (${t("sg4.contacts.backupShort", { name: c.backup_name })})` : ""}
          </p>
        </div>
        <div className="flex gap-2">
          {c.overdue && <StatusBadge kind="attention">{t("sg4.contacts.overdue")}</StatusBadge>}
          <StatusBadge kind={kind}>{label(c.status)}</StatusBadge>
        </div>
      </div>
      {c.completed_on && (
        <p className="text-sm">
          {t("sg4.contacts.doneOn", { date: formatDate(c.completed_on) })} · {label(c.completion_source)}
          {c.outcome_note ? ` · ${c.outcome_note}` : ""}
        </p>
      )}
      {c.follow_up_task_id && <p className="text-sm text-muted">{t("sg4.contacts.taskCreated")}</p>}
      <ActionError message={errors.message} />
      {mode === "none" && (c.status === "PLANNED" || c.status === "MISSED") && (
        <div className="flex flex-wrap gap-2">
          <Button size="sm" onClick={() => setMode("complete")}>{t("sg4.contacts.complete")}</Button>
          {c.status === "PLANNED" && <Button size="sm" variant="secondary" onClick={() => missed.mutate()}>{t("sg4.contacts.missed")}</Button>}
          {c.status === "PLANNED" && <Button size="sm" variant="secondary" onClick={() => remind.mutate()}>{t("sg4.contacts.remind")}</Button>}
          <Button size="sm" variant="secondary" onClick={() => setMode("cancel")}>{t("sg4.contacts.cancel")}</Button>
        </div>
      )}
      {remind.isSuccess && <p className="text-sm text-muted">{t("sg4.contacts.reminderQueued")}</p>}
      {mode === "complete" && (
        <InlineForm onSubmit={() => complete.mutate()} onCancel={() => setMode("none")} submitLabel={t("sg4.save")} busy={complete.isPending}>
          <Field label={t("sg4.contacts.doneDate")} htmlFor={`cc-d-${c.id}`}>
            <Input id={`cc-d-${c.id}`} type="date" max={todayIso()} required value={done.completed_on} onChange={(e) => setDone({ ...done, completed_on: e.target.value })} />
          </Field>
          <Field label={t("sg4.contacts.how")} htmlFor={`cc-s-${c.id}`}>
            <Select id={`cc-s-${c.id}`} value={done.source} onChange={(e) => setDone({ ...done, source: e.target.value as CompletionSource })}>
              {COMPLETION_SOURCES.map((s) => (
                <option key={s} value={s}>{label(s)}</option>
              ))}
            </Select>
          </Field>
          <Field label={t("sg4.contacts.note")} htmlFor={`cc-n-${c.id}`}>
            <Textarea id={`cc-n-${c.id}`} value={done.note} onChange={(e) => setDone({ ...done, note: e.target.value })} />
          </Field>
        </InlineForm>
      )}
      {mode === "cancel" && (
        <InlineForm onSubmit={() => cancel.mutate()} onCancel={() => setMode("none")} submitLabel={t("sg4.contacts.cancel")} busy={cancel.isPending}>
          <Field label={t("sg4.reason")} htmlFor={`cx-${c.id}`}>
            <Select id={`cx-${c.id}`} value={reason} onChange={(e) => setReason(e.target.value)}>
              {["NO_LONGER_NEEDED", "TRANSFERRED_ELSEWHERE", "FAMILY_DECLINED", "RECORDED_IN_ERROR"].map((r) => (
                <option key={r} value={r}>{label(r)}</option>
              ))}
            </Select>
          </Field>
        </InlineForm>
      )}
    </li>
  );
}

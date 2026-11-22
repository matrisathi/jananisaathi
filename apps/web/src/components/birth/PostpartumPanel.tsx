import { useMutation, useQuery } from "@tanstack/react-query";
import { Baby, HeartHandshake, Lock, NotebookPen, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router";
import {
  BIRTH_PLACES,
  birthApi,
  CONCERN_CATEGORIES,
  SAFE_CONTACTS,
  type BabyOutcome,
  type Birth,
  type BirthPlace,
  type ConcernCategory,
  type DatePrecision,
  type InfoSource,
  type SafeContact,
  type SubjectRef,
} from "../../api/birth";
import { childCareApi } from "../../api/childCare";
import { formatDate, formatDateTime, todayIso } from "../../lib/format";
import { ActionError, InlineForm, useActionError } from "../care/shared";
import { errorStateKind, PageState } from "../PageState";
import { Button } from "../ui/button";
import { Card, CardHeader } from "../ui/card";
import { Field, Input, Select, Textarea } from "../ui/field";
import { CardSkeleton } from "../ui/kit";
import { Alert, StatusBadge } from "../ui/status";
import { datePrecisionText, DateWithPrecision, newKey, StaffSelect, useEnumLabel } from "./shared";
import { ContactsCard, DischargeCard, LossCard, ReadmissionCard, SourceSelect, TransferCard } from "./SubjectCards";

// --- birth ---------------------------------------------------------------------------------

function BirthForm({ episodeId, motherName, onDone }: { episodeId: string; motherName: string; onDone: () => void }) {
  const { t } = useTranslation();
  const label = useEnumLabel();
  const errors = useActionError([["birth", episodeId], ["postpartum", episodeId]]);
  const [key] = useState(newKey);
  const [date, setDate] = useState(todayIso());
  const [precision, setPrecision] = useState<DatePrecision>("EXACT");
  const [time, setTime] = useState("");
  const [place, setPlace] = useState<BirthPlace>("THIS_FACILITY");
  const [source, setSource] = useState<InfoSource>("FACILITY_RECORD");
  const [summary, setSummary] = useState("");
  const [babies, setBabies] = useState<{ outcome: BabyOutcome; full_name: string }[]>([
    { outcome: "LIVE_BIRTH", full_name: t("sg4.birth.placeholderName", { letter: "A", mother: motherName }) },
  ]);
  const save = useMutation({
    mutationFn: () =>
      birthApi.recordBirth(
        episodeId,
        {
          occurred_on: precision === "UNKNOWN" ? null : date,
          date_precision: precision,
          occurred_time: precision === "EXACT" && time ? `${time}:00` : null,
          place,
          source,
          facility_summary: summary || null,
          babies: babies.map((b) => ({ outcome: b.outcome, full_name: b.outcome === "LIVE_BIRTH" ? b.full_name : null })),
        },
        key,
      ),
    onSuccess: () => {
      errors.reload();
      onDone();
    },
    onError: errors.onError,
  });
  const letter = (i: number) => String.fromCharCode(65 + i);
  return (
    <InlineForm onSubmit={() => save.mutate()} onCancel={onDone} submitLabel={t("sg4.birth.save")} busy={save.isPending}>
      <ActionError message={errors.message} />
      <DateWithPrecision id="birth" label={t("sg4.birth.date")} date={date} precision={precision} onDate={setDate} onPrecision={setPrecision} />
      {precision === "EXACT" && (
        <Field label={t("sg4.birth.time")} htmlFor="birth-time" hint={t("sg4.optional")}>
          <Input id="birth-time" type="time" value={time} onChange={(e) => setTime(e.target.value)} />
        </Field>
      )}
      <Field label={t("sg4.birth.place")} htmlFor="birth-place">
        <Select id="birth-place" value={place} onChange={(e) => setPlace(e.target.value as BirthPlace)}>
          {BIRTH_PLACES.map((p) => (
            <option key={p} value={p}>{label(p)}</option>
          ))}
        </Select>
      </Field>
      <SourceSelect id="birth-src" value={source} onChange={setSource} />
      <Field label={t("sg4.birth.summary")} htmlFor="birth-sum" hint={t("sg4.optional")}>
        <Textarea id="birth-sum" maxLength={2000} value={summary} onChange={(e) => setSummary(e.target.value)} />
      </Field>
      <fieldset className="space-y-3">
        <legend className="font-semibold">{t("sg4.birth.babies")}</legend>
        <p className="text-sm text-muted">{t("sg4.birth.babiesHint")}</p>
        {babies.map((b, i) => (
          <div key={i} className="grid gap-3 rounded-lg border border-line p-3 sm:grid-cols-[1fr_2fr_auto] sm:items-end">
            <Field label={t("sg4.birth.babyOutcome", { n: i + 1 })} htmlFor={`baby-o-${i}`}>
              <Select
                id={`baby-o-${i}`}
                value={b.outcome}
                onChange={(e) => setBabies(babies.map((x, j) => (j === i ? { ...x, outcome: e.target.value as BabyOutcome } : x)))}
              >
                {(["LIVE_BIRTH", "STILLBIRTH", "UNKNOWN"] as const).map((o) => (
                  <option key={o} value={o}>{label(o)}</option>
                ))}
              </Select>
            </Field>
            {b.outcome === "LIVE_BIRTH" ? (
              <Field label={t("sg4.birth.babyName")} htmlFor={`baby-n-${i}`}>
                <Input id={`baby-n-${i}`} required maxLength={200} value={b.full_name} onChange={(e) => setBabies(babies.map((x, j) => (j === i ? { ...x, full_name: e.target.value } : x)))} />
              </Field>
            ) : (
              <p className="text-sm text-muted">{t("sg4.birth.noChildRecord")}</p>
            )}
            {babies.length > 1 && (
              <Button type="button" size="sm" variant="ghost" aria-label={t("sg4.birth.removeBaby")} onClick={() => setBabies(babies.filter((_, j) => j !== i))}>
                <Trash2 aria-hidden className="size-4" />
              </Button>
            )}
          </div>
        ))}
        {babies.length < 6 && (
          <Button
            type="button"
            size="sm"
            variant="secondary"
            onClick={() => setBabies([...babies, { outcome: "LIVE_BIRTH", full_name: t("sg4.birth.placeholderName", { letter: letter(babies.length), mother: motherName }) }])}
          >
            <Plus aria-hidden className="size-4" />
            {t("sg4.birth.addBaby")}
          </Button>
        )}
      </fieldset>
    </InlineForm>
  );
}

function BirthCard({ episodeId, birth, canRecord, motherName }: { episodeId: string; birth: Birth | undefined; canRecord: boolean; motherName: string }) {
  const { t } = useTranslation();
  const label = useEnumLabel();
  const [open, setOpen] = useState(false);
  const current = birth?.current;
  return (
    <Card>
      <CardHeader
        icon={Baby}
        title={t("sg4.birth.title")}
        description={t("sg4.birth.description")}
        actions={!current && canRecord && !open ? <Button size="sm" onClick={() => setOpen(true)}>{t("sg4.birth.record")}</Button> : null}
      />
      {!current && !open && <p className="text-muted">{t("sg4.birth.none")}</p>}
      {open && <BirthForm episodeId={episodeId} motherName={motherName} onDone={() => setOpen(false)} />}
      {current && (
        <div className="space-y-3">
          <p className="font-semibold">
            {datePrecisionText(current.occurred_on, current.date_precision, t("sg4.dateUnknown"), t("sg4.around"))}
            {current.occurred_time ? ` · ${current.occurred_time.slice(0, 5)}` : ""} · {label(current.place)}
          </p>
          <p className="text-sm text-muted">
            {t("sg4.source")}: {label(current.source)} · {t("sg4.recordedBy", { name: current.recorded_by_name ?? "", when: formatDateTime(current.recorded_at) })}
          </p>
          {current.facility_summary && <p className="whitespace-pre-wrap">{current.facility_summary}</p>}
          <ul className="grid gap-2 sm:grid-cols-2">
            {birth.babies.map((b) => (
              <li key={b.baby_order} className="rounded-lg border border-line p-3">
                <p className="text-sm text-muted">{t("sg4.birth.babyN", { n: b.baby_order })} · {label(b.outcome)}</p>
                {b.child ? (
                  <Link to={`/children/${b.child.id}`} className="inline-flex min-h-10 items-center font-semibold text-brand">
                    {b.child.full_name}
                  </Link>
                ) : (
                  <p className="text-sm">{t("sg4.birth.noChildRecord")}</p>
                )}
              </li>
            ))}
          </ul>
          {birth.history.length > 0 && <p className="text-sm text-muted">{t("sg4.birth.corrections", { count: birth.history.length })}</p>}
        </div>
      )}
    </Card>
  );
}

// --- private concerns -------------------------------------------------------------------------

function ConcernsCard({ episodeId, facilityId }: { episodeId: string; facilityId: string }) {
  const { t } = useTranslation();
  const label = useEnumLabel();
  const errors = useActionError([["concerns", episodeId]]);
  const list = useQuery({ queryKey: ["concerns", episodeId], queryFn: () => birthApi.concerns(episodeId) });
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ category: "WELLBEING" as ConcernCategory, text: "", safe: "IN_PERSON_ONLY" as SafeContact, owner: "" });
  const save = useMutation({
    mutationFn: () => birthApi.recordConcern(episodeId, { category: form.category, text: form.text || null, safe_contact: form.safe, owner_staff_user_id: form.owner }),
    onSuccess: () => {
      setOpen(false);
      setForm({ ...form, text: "" });
      errors.clear();
      errors.reload();
    },
    onError: errors.onError,
  });
  const close = useMutation({ mutationFn: (c: { id: string; version: number }) => birthApi.closeConcern(c.id, c.version, "CALLED_BACK"), onSuccess: errors.reload, onError: errors.onError });
  return (
    <Card>
      <CardHeader
        icon={Lock}
        title={t("sg4.concern.title")}
        description={t("sg4.concern.description")}
        actions={!open ? <Button size="sm" variant="secondary" onClick={() => setOpen(true)}>{t("sg4.concern.add")}</Button> : null}
      />
      <ActionError message={errors.message} />
      {list.data && list.data.hidden_count > 0 && <Alert kind="info">{t("sg4.concern.hidden", { count: list.data.hidden_count })}</Alert>}
      <ul className="mt-3 space-y-2">
        {(list.data?.concerns ?? []).map((c) => (
          <li key={c.id} className="rounded-lg border border-line p-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="font-semibold">{label(c.category)}</p>
              <StatusBadge kind={c.status === "OPEN" ? "pending" : "neutral"}>{label(c.status)}</StatusBadge>
            </div>
            {c.text && <p className="whitespace-pre-wrap">{c.text}</p>}
            <p className="text-sm text-muted">
              {t("sg4.concern.routedTo", { name: c.owner_name ?? "" })} · {label(c.safe_contact)} · {formatDate(c.recorded_at)}
            </p>
            {c.status === "OPEN" && (
              <Button size="sm" variant="secondary" className="mt-2" onClick={() => close.mutate(c)}>
                {t("sg4.concern.closeCalled")}
              </Button>
            )}
          </li>
        ))}
      </ul>
      {open && (
        <InlineForm onSubmit={() => save.mutate()} onCancel={() => setOpen(false)} submitLabel={t("sg4.concern.route")} busy={save.isPending}>
          <Alert kind="info">{t("sg4.concern.noScore")}</Alert>
          <Field label={t("sg4.concern.category")} htmlFor="cn-cat">
            <Select id="cn-cat" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value as ConcernCategory })}>
              {CONCERN_CATEGORIES.map((c) => (
                <option key={c} value={c}>{label(c)}</option>
              ))}
            </Select>
          </Field>
          <Field label={t("sg4.concern.text")} htmlFor="cn-text" hint={t("sg4.optional")}>
            <Textarea id="cn-text" maxLength={2000} value={form.text} onChange={(e) => setForm({ ...form, text: e.target.value })} />
          </Field>
          <Field label={t("sg4.concern.safe")} htmlFor="cn-safe">
            <Select id="cn-safe" value={form.safe} onChange={(e) => setForm({ ...form, safe: e.target.value as SafeContact })}>
              {SAFE_CONTACTS.map((c) => (
                <option key={c} value={c}>{label(c)}</option>
              ))}
            </Select>
          </Field>
          <StaffSelect id="cn-owner" label={t("sg4.concern.owner")} facilityId={facilityId} value={form.owner} onChange={(v) => setForm({ ...form, owner: v })} roles={["COORDINATOR", "DOCTOR", "NURSE", "ANM"]} />
        </InlineForm>
      )}
    </Card>
  );
}

// --- family-planning notes ---------------------------------------------------------------------

function FamilyPlanningCard({ episodeId }: { episodeId: string }) {
  const { t } = useTranslation();
  const errors = useActionError([["fpNotes", episodeId]]);
  const notes = useQuery({ queryKey: ["fpNotes", episodeId], queryFn: () => birthApi.fpNotes(episodeId) });
  const [note, setNote] = useState("");
  const [on, setOn] = useState(todayIso());
  const [open, setOpen] = useState(false);
  const save = useMutation({
    mutationFn: () => birthApi.recordFpNote(episodeId, { discussed_on: on || null, note }),
    onSuccess: () => {
      setOpen(false);
      setNote("");
      errors.reload();
    },
    onError: errors.onError,
  });
  return (
    <Card>
      <CardHeader icon={NotebookPen} title={t("sg4.fp.title")} description={t("sg4.fp.description")} actions={!open ? <Button size="sm" variant="secondary" onClick={() => setOpen(true)}>{t("sg4.fp.add")}</Button> : null} />
      <ActionError message={errors.message} />
      <ul className="space-y-2">
        {(notes.data ?? []).map((n) => (
          <li key={n.id} className="rounded-lg border border-line p-3">
            <p className="whitespace-pre-wrap">{n.note}</p>
            <p className="text-sm text-muted">{formatDate(n.discussed_on)} · {n.recorded_by_name}</p>
          </li>
        ))}
      </ul>
      {open && (
        <InlineForm onSubmit={() => save.mutate()} onCancel={() => setOpen(false)} submitLabel={t("sg4.save")} busy={save.isPending}>
          <Field label={t("sg4.fp.date")} htmlFor="fp-date">
            <Input id="fp-date" type="date" max={todayIso()} value={on} onChange={(e) => setOn(e.target.value)} />
          </Field>
          <Field label={t("sg4.fp.note")} htmlFor="fp-note" hint={t("sg4.fp.hint")}>
            <Textarea id="fp-note" required maxLength={2000} value={note} onChange={(e) => setNote(e.target.value)} />
          </Field>
        </InlineForm>
      )}
    </Card>
  );
}

// --- closing the pregnancy record (AT19) --------------------------------------------------------

function CloseEpisodeCard({ episodeId }: { episodeId: string }) {
  const { t } = useTranslation();
  const label = useEnumLabel();
  const errors = useActionError([["episode", episodeId], ["postpartum", episodeId]]);
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState("CARE_COMPLETED");
  const close = useMutation({ mutationFn: () => childCareApi.closeEpisode(episodeId, reason), onSuccess: () => { setOpen(false); errors.reload(); }, onError: errors.onError });
  return (
    <Card>
      <CardHeader icon={Lock} title={t("sg5.episode.close")} description={t("sg5.episode.closeBody")} actions={!open && !close.data ? <Button size="sm" variant="secondary" onClick={() => setOpen(true)}>{t("sg5.episode.close")}</Button> : null} />
      <ActionError message={errors.message} />
      {close.data && <Alert kind="info">{t("sg5.episode.closed", { tasks: close.data.open_maternal_tasks, children: close.data.children_unaffected })}</Alert>}
      {open && (
        <InlineForm onSubmit={() => close.mutate()} onCancel={() => setOpen(false)} submitLabel={t("sg5.episode.close")} busy={close.isPending}>
          <Field label={t("sg5.episode.closeReason")} htmlFor="ep-close">
            <Select id="ep-close" value={reason} onChange={(e) => setReason(e.target.value)}>
              {["CARE_COMPLETED", "LOSS_FOLLOW_UP_COMPLETED", "MOVED_AWAY", "RECORDED_IN_ERROR", "OTHER"].map((r) => (
                <option key={r} value={r}>{label(r)}</option>
              ))}
            </Select>
          </Field>
        </InlineForm>
      )}
    </Card>
  );
}

// --- the tab ---------------------------------------------------------------------------------

export function PostpartumPanel({ episodeId, facilityId, motherName }: { episodeId: string; facilityId: string; motherName: string }) {
  const { t } = useTranslation();
  const events = useQuery({ queryKey: ["postpartum", episodeId], queryFn: () => birthApi.mother(episodeId) });
  const birth = useQuery({ queryKey: ["birth", episodeId], queryFn: () => birthApi.birth(episodeId) });
  if (events.isPending) return <CardSkeleton lines={4} />;
  if (events.isError) return <PageState kind={errorStateKind(events.error)} />;
  const e = events.data;
  const subject: SubjectRef = { kind: "mother", episodeId };
  return (
    <div className="space-y-6">
      <BirthCard episodeId={episodeId} birth={birth.data} canRecord={e.can_record_birth} motherName={motherName} />
      {e.children.length > 0 && (
        <Card>
          <CardHeader icon={HeartHandshake} title={t("sg4.children.title")} description={t("sg4.children.separate")} />
          <ul className="flex flex-wrap gap-2">
            {e.children.map((c) => (
              <li key={c.id}>
                <Link to={`/children/${c.id}`} className="inline-flex min-h-10 items-center rounded-md border border-line px-3 font-semibold text-brand">
                  {c.full_name}
                </Link>
              </li>
            ))}
          </ul>
        </Card>
      )}
      <DischargeCard subject={subject} facilityId={facilityId} discharges={e.discharges} canRecord={e.can_record_discharge} />
      <ContactsCard subject={subject} facilityId={facilityId} contacts={e.contacts} title={t("sg4.contacts.motherTitle")} />
      <LossCard subject={subject} losses={e.losses} activePause={e.active_pause} canConfirm={e.can_confirm_outcome} />
      <TransferCard subject={subject} facilityId={facilityId} transfers={e.transfers} canTransfer={e.can_transfer} />
      <ReadmissionCard subject={subject} readmissions={e.readmissions} canRecord={e.can_record_discharge} />
      <ConcernsCard episodeId={episodeId} facilityId={facilityId} />
      {e.can_record_family_planning && <FamilyPlanningCard episodeId={episodeId} />}
      {e.can_record_discharge && <CloseEpisodeCard episodeId={episodeId} />}
    </div>
  );
}

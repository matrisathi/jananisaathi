import { useMutation, useQuery } from "@tanstack/react-query";
import { CloudOff, CloudUpload, GitMerge, RefreshCw, Trash2, Wifi } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { birthApi } from "../api/birth";
import { childCareApi, MEASUREMENT_UNITS, type MeasurementKind } from "../api/childCare";
import { ActionError, InlineForm, useActionError } from "../components/care/shared";
import { useEnumLabel } from "../components/birth/shared";
import { PageHeader } from "../components/PageHeader";
import { Button } from "../components/ui/button";
import { Card, CardHeader } from "../components/ui/card";
import { Field, Input, Select, Textarea } from "../components/ui/field";
import { Alert, StatusBadge, type StatusKind } from "../components/ui/status";
import { formatDate, formatDateTime, todayIso } from "../lib/format";
import { draftStore, newDraft, syncAll, syncOne, type CaseloadItem, type VisitDraft } from "../lib/offline/drafts";
import { canAt } from "../lib/roles";
import { useSession } from "../state/session";

const STATE_KIND: Record<VisitDraft["state"], StatusKind> = {
  pending: "pending",
  sending: "pending",
  failed: "attention",
  synced: "confirmed",
  conflict: "attention",
  rejected: "neutral",
};

function useOnline(): boolean {
  const [online, setOnline] = useState(typeof navigator === "undefined" ? true : navigator.onLine);
  useEffect(() => {
    const on = () => setOnline(true);
    const off = () => setOnline(false);
    window.addEventListener("online", on);
    window.addEventListener("offline", off);
    return () => {
      window.removeEventListener("online", on);
      window.removeEventListener("offline", off);
    };
  }, []);
  return online;
}

function DraftForm({ item, owner, onSaved, onCancel }: { item: CaseloadItem; owner: string; onSaved: () => void; onCancel: () => void }) {
  const { t } = useTranslation();
  const label = useEnumLabel();
  const [form, setForm] = useState({ on: todayIso(), source: "IN_PERSON" as VisitDraft["completion_source"], note: "" });
  const [rows, setRows] = useState<{ kind: MeasurementKind; value: string; unit: string }[]>([]);
  const save = async () => {
    await draftStore().putDraft(
      newDraft(owner, item, { completed_on: form.on, completion_source: form.source, outcome_note: form.note, measurements: rows.filter((r) => r.value) }),
    );
    onSaved();
  };
  return (
    <InlineForm onSubmit={() => void save()} onCancel={onCancel} submitLabel={t("sg5.offline.saveDraft")}>
      <Alert kind="pending">{t("sg5.offline.localOnly")}</Alert>
      <Field label={t("sg4.contacts.doneDate")} htmlFor="dv-on">
        <Input id="dv-on" type="date" max={todayIso()} required value={form.on} onChange={(e) => setForm({ ...form, on: e.target.value })} />
      </Field>
      <Field label={t("sg4.contacts.how")} htmlFor="dv-src">
        <Select id="dv-src" value={form.source} onChange={(e) => setForm({ ...form, source: e.target.value as VisitDraft["completion_source"] })}>
          {(["IN_PERSON", "PHONE", "FAMILY_REPORT", "OTHER"] as const).map((s) => (
            <option key={s} value={s}>{label(s)}</option>
          ))}
        </Select>
      </Field>
      <Field label={t("sg4.contacts.note")} htmlFor="dv-note">
        <Textarea id="dv-note" maxLength={2000} value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })} />
      </Field>
      {item.subject === "CHILD" && (
        <fieldset className="space-y-2">
          <legend className="font-semibold">{t("sg5.offline.rawMeasurements")}</legend>
          {rows.map((r, i) => (
            <div key={i} className="grid grid-cols-[2fr_1fr_1fr] gap-2">
              <Select aria-label={t("sg5.measure.what")} value={r.kind} onChange={(e) => { const k = e.target.value as MeasurementKind; setRows(rows.map((x, j) => (j === i ? { ...x, kind: k, unit: MEASUREMENT_UNITS[k][0] } : x))); }}>
                {(["WEIGHT", "LENGTH_HEIGHT", "HEAD_CIRCUMFERENCE", "MUAC"] as const).map((k) => (
                  <option key={k} value={k}>{label(k)}</option>
                ))}
              </Select>
              <Input aria-label={t("sg5.measure.value")} inputMode="decimal" pattern="[0-9]+([.][0-9]{1,3})?" value={r.value} onChange={(e) => setRows(rows.map((x, j) => (j === i ? { ...x, value: e.target.value } : x)))} />
              <Select aria-label={t("sg5.measure.unit")} value={r.unit} onChange={(e) => setRows(rows.map((x, j) => (j === i ? { ...x, unit: e.target.value } : x)))}>
                {MEASUREMENT_UNITS[r.kind].map((u) => (
                  <option key={u} value={u}>{u}</option>
                ))}
              </Select>
            </div>
          ))}
          <Button type="button" size="sm" variant="secondary" onClick={() => setRows([...rows, { kind: "WEIGHT", value: "", unit: "kg" }])}>
            {t("sg5.offline.addMeasurement")}
          </Button>
        </fieldset>
      )}
    </InlineForm>
  );
}

function ConflictsCard({ facilityId }: { facilityId: string }) {
  const { t } = useTranslation();
  const label = useEnumLabel();
  const errors = useActionError([["conflicts", facilityId]]);
  const q = useQuery({ queryKey: ["conflicts", facilityId], queryFn: () => childCareApi.conflicts(facilityId) });
  const resolve = useMutation({
    mutationFn: ({ id, version, action }: { id: string; version: number; action: "APPLY_TO_CURRENT" | "DISCARD" }) => childCareApi.resolveConflict(id, version, action),
    onSuccess: errors.reload,
    onError: errors.onError,
  });
  return (
    <Card>
      <CardHeader icon={GitMerge} title={t("sg5.offline.conflictsTitle")} description={t("sg5.offline.conflictsBody")} />
      <ActionError message={errors.message} />
      {(q.data ?? []).length === 0 && <p className="text-muted">{t("sg5.offline.noConflicts")}</p>}
      <ul className="space-y-3">
        {(q.data ?? []).map((c) => (
          <li key={c.id} className="space-y-1 rounded-lg border border-line p-3">
            <p className="font-semibold">
              {c.subject_name} · {c.contact_label}
            </p>
            <p className="text-sm text-muted">
              {t("sg5.offline.draftedBy", { name: c.drafted_by_name ?? "" })} · {label(c.reason)} · {t("sg5.offline.versions", { base: c.base_version, now: c.server_version })} · {label(c.current_status)}
            </p>
            <p className="text-sm">
              {formatDate(c.draft.completed_on)} · {label(c.draft.completion_source)}
              {c.draft.outcome_note ? ` · ${c.draft.outcome_note}` : ""}
              {c.draft.measurements.length ? ` · ${c.draft.measurements.map((m) => `${label(m.kind)} ${m.value} ${m.unit}`).join(", ")}` : ""}
            </p>
            <div className="flex flex-wrap gap-2">
              <Button size="sm" onClick={() => resolve.mutate({ id: c.id, version: c.version, action: "APPLY_TO_CURRENT" })}>{t("sg5.offline.apply")}</Button>
              <Button size="sm" variant="secondary" onClick={() => resolve.mutate({ id: c.id, version: c.version, action: "DISCARD" })}>{t("sg5.offline.discardDraft")}</Button>
            </div>
          </li>
        ))}
      </ul>
    </Card>
  );
}

/** Field visits with offline drafts (W5-B2; AT20). */
export function FieldVisits() {
  const { t } = useTranslation();
  const label = useEnumLabel();
  const { staff } = useSession();
  const owner = staff?.id ?? "";
  const online = useOnline();
  const [caseload, setCaseload] = useState<CaseloadItem[] | null>(null);
  const [drafts, setDrafts] = useState<VisitDraft[]>([]);
  const [drafting, setDrafting] = useState<string | null>(null);
  const [syncing, setSyncing] = useState(false);
  const store = draftStore();

  const reloadDrafts = useCallback(async () => setDrafts((await store.listDrafts(owner)).sort((a, b) => b.created_at.localeCompare(a.created_at))), [owner, store]);

  const loadCaseload = useCallback(async () => {
    if (navigator.onLine) {
      try {
        const contacts = await birthApi.myContacts();
        const items: CaseloadItem[] = contacts.map((c) => ({ contact_id: c.id, label: c.label, subject_name: c.subject_name, subject: c.subject, planned_on: c.planned_on, version: c.version }));
        await store.putCaseload(owner, items);
        setCaseload(items);
        return;
      } catch {
        /* fall back to the copy on this device */
      }
    }
    setCaseload(await store.getCaseload(owner));
  }, [owner, store]);

  const syncNow = useCallback(async () => {
    if (!navigator.onLine) return;
    setSyncing(true);
    await syncAll(store, owner, childCareApi.syncDraft);
    setSyncing(false);
    await reloadDrafts();
    await loadCaseload();
  }, [loadCaseload, owner, reloadDrafts, store]);

  useEffect(() => {
    void reloadDrafts();
    void loadCaseload();
  }, [loadCaseload, reloadDrafts]);

  // Reconnecting sends everything waiting (each operation once on the server).
  useEffect(() => {
    if (online) void syncNow();
  }, [online, syncNow]);

  const retry = async (d: VisitDraft) => {
    await syncOne(store, d, childCareApi.syncDraft);
    await reloadDrafts();
  };
  const discard = async (d: VisitDraft) => {
    if (d.state === "pending" || d.state === "failed") {
      if (!window.confirm(t("sg5.offline.discardConfirm"))) return;
    }
    await store.deleteDraft(d.operation_id);
    await reloadDrafts();
  };
  const drafted = new Set(drafts.filter((d) => d.state !== "rejected").map((d) => d.contact.contact_id));
  const resolverAt = (staff?.memberships ?? []).find((m) => canAt(staff?.memberships ?? [], m.facility_id, "RESOLVE_SYNC_CONFLICT"));

  return (
    <div className="space-y-6">
      <PageHeader title={t("sg5.offline.title")} description={t("sg5.offline.description")} showContext={false} />
      <Alert kind={online ? "info" : "pending"} title={online ? t("sg5.offline.online") : t("sg5.offline.offline")}>
        {online ? t("sg5.offline.onlineBody") : t("sg5.offline.offlineBody")}
      </Alert>

      <Card>
        <CardHeader
          icon={online ? Wifi : CloudOff}
          title={t("sg5.offline.caseload")}
          description={t("sg5.offline.caseloadBody")}
          actions={<Button size="sm" variant="secondary" onClick={() => void loadCaseload()}><RefreshCw aria-hidden className="size-4" />{t("sg5.offline.refresh")}</Button>}
        />
        {caseload === null ? (
          <p className="text-muted">{t("sg5.offline.noCaseload")}</p>
        ) : caseload.length === 0 ? (
          <p className="text-muted">{t("sg5.offline.emptyCaseload")}</p>
        ) : (
          <ul className="divide-y divide-line/70">
            {caseload.map((c) => (
              <li key={c.contact_id} className="space-y-2 py-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="font-semibold">{c.subject_name}</p>
                    <p className="text-sm text-muted">
                      {c.label} · {formatDate(c.planned_on)} · {label(c.subject)}
                    </p>
                  </div>
                  {drafted.has(c.contact_id) ? (
                    <StatusBadge kind="pending">{t("sg5.offline.drafted")}</StatusBadge>
                  ) : (
                    drafting !== c.contact_id && <Button size="sm" onClick={() => setDrafting(c.contact_id)}>{t("sg5.offline.draftVisit")}</Button>
                  )}
                </div>
                {drafting === c.contact_id && (
                  <DraftForm item={c} owner={owner} onCancel={() => setDrafting(null)} onSaved={() => { setDrafting(null); void reloadDrafts(); }} />
                )}
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Card>
        <CardHeader
          icon={CloudUpload}
          title={t("sg5.offline.drafts")}
          description={t("sg5.offline.draftsBody")}
          actions={<Button size="sm" disabled={!online || syncing} onClick={() => void syncNow()}>{syncing ? t("sg5.offline.syncing") : t("sg5.offline.syncNow")}</Button>}
        />
        {drafts.length === 0 && <p className="text-muted">{t("sg5.offline.noDrafts")}</p>}
        <ul className="space-y-2">
          {drafts.map((d) => (
            <li key={d.operation_id} className="flex flex-wrap items-start justify-between gap-2 rounded-lg border border-line p-3">
              <div>
                <p className="font-semibold">
                  {d.contact.subject_name} · {d.contact.label}
                </p>
                <p className="text-sm text-muted">
                  {t("sg5.offline.visitOn", { date: formatDate(d.completed_on) })} · {t("sg5.offline.savedAt", { when: formatDateTime(d.updated_at) })}
                  {d.measurements.length ? ` · ${d.measurements.length} ${t("sg5.offline.measurementsShort")}` : ""}
                </p>
                {d.last_error && <p className="text-sm">{t(`sg5.offline.reason.${d.last_error}`, { defaultValue: d.last_error })}</p>}
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <StatusBadge kind={STATE_KIND[d.state]}>{t(`sg5.offline.state.${d.state}`)}</StatusBadge>
                {d.state === "failed" && online && <Button size="sm" variant="secondary" onClick={() => void retry(d)}>{t("sg5.offline.retry")}</Button>}
                <Button size="sm" variant="ghost" aria-label={t("sg5.offline.removeFromDevice")} onClick={() => void discard(d)}>
                  <Trash2 aria-hidden className="size-4" />
                </Button>
              </div>
            </li>
          ))}
        </ul>
      </Card>

      {resolverAt && online && <ConflictsCard facilityId={resolverAt.facility_id} />}
    </div>
  );
}

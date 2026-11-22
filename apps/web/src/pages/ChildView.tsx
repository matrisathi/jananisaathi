import { useMutation, useQuery } from "@tanstack/react-query";
import { Baby, Pencil, Users } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useParams } from "react-router";
import { birthApi, type ChildSummary, type DatePrecision, type InfoSource, type SubjectRef } from "../api/birth";
import { ActionError, InlineForm, useActionError } from "../components/care/shared";
import { ChildCarePanel } from "../components/child/ChildCarePanel";
import { ContactsCard, DischargeCard, LossCard, ReadmissionCard, SourceSelect, TransferCard } from "../components/birth/SubjectCards";
import { datePrecisionText, DateWithPrecision, useEnumLabel } from "../components/birth/shared";
import { PageHeader } from "../components/PageHeader";
import { errorStateKind, PageState } from "../components/PageState";
import { Button } from "../components/ui/button";
import { Card, CardHeader } from "../components/ui/card";
import { Field, Input } from "../components/ui/field";
import { CardSkeleton, Tabs, type TabItem } from "../components/ui/kit";

function EditChild({ child, onDone }: { child: ChildSummary; onDone: () => void }) {
  const { t } = useTranslation();
  const errors = useActionError([["child", child.id]]);
  const [name, setName] = useState(child.full_name);
  const [date, setDate] = useState(child.birth_date ?? "");
  const [precision, setPrecision] = useState<DatePrecision>(child.birth_date_precision);
  const [time, setTime] = useState(child.birth_time?.slice(0, 5) ?? "");
  const [source, setSource] = useState<InfoSource>("FAMILY_REPORT");
  const save = useMutation({
    mutationFn: () =>
      birthApi.updateChild(child.id, {
        expected_version: child.version,
        full_name: name,
        birth_date: precision === "UNKNOWN" ? null : date,
        birth_date_precision: precision,
        birth_time: precision === "EXACT" && time ? `${time}:00` : null,
        source,
      }),
    onSuccess: () => {
      errors.reload();
      onDone();
    },
    onError: errors.onError,
  });
  return (
    <InlineForm onSubmit={() => save.mutate()} onCancel={onDone} submitLabel={t("sg4.save")} busy={save.isPending}>
      <ActionError message={errors.message} />
      <Field label={t("sg4.child.name")} htmlFor="ch-name">
        <Input id="ch-name" required maxLength={200} value={name} onChange={(e) => setName(e.target.value)} />
      </Field>
      <DateWithPrecision id="ch" label={t("sg4.child.birthDate")} date={date} precision={precision} onDate={setDate} onPrecision={setPrecision} />
      {precision === "EXACT" && (
        <Field label={t("sg4.birth.time")} htmlFor="ch-time" hint={t("sg4.optional")}>
          <Input id="ch-time" type="time" value={time} onChange={(e) => setTime(e.target.value)} />
        </Field>
      )}
      <SourceSelect id="ch-src" value={source} onChange={setSource} />
    </InlineForm>
  );
}

type ChildTab = "care" | "events" | "followup";

export function ChildView() {
  const { childId = "" } = useParams();
  const { t } = useTranslation();
  const label = useEnumLabel();
  const [editing, setEditing] = useState(false);
  const [tab, setTab] = useState<ChildTab>("care");
  const q = useQuery({ queryKey: ["child", childId], queryFn: () => birthApi.child(childId) });
  if (q.isPending) return <CardSkeleton lines={5} />;
  if (q.isError) return <PageState kind={errorStateKind(q.error)} />;
  const d = q.data;
  const c = d.child;
  const subject: SubjectRef = { kind: "child", childId: c.id };
  const tabs: TabItem<ChildTab>[] = [
    { value: "care", label: t("sg5.tab.care"), icon: Baby },
    { value: "followup", label: t("sg4.child.tabFollowUp"), icon: Users },
    { value: "events", label: t("sg4.child.tabEvents"), icon: Pencil },
  ];
  return (
    <div className="space-y-6">
      <PageHeader title={c.full_name} description={t("sg4.child.ownRecord")} showContext={false} />
      <Card>
        <CardHeader
          icon={Baby}
          title={t("sg4.child.about")}
          actions={!editing ? <Button size="sm" variant="secondary" onClick={() => setEditing(true)}>{t("sg4.child.edit")}</Button> : null}
        />
        {editing ? (
          <EditChild child={c} onDone={() => setEditing(false)} />
        ) : (
          <dl className="grid gap-3 sm:grid-cols-2">
            <div>
              <dt className="text-sm text-muted">{t("sg4.child.birthDate")}</dt>
              <dd className="font-semibold">
                {datePrecisionText(c.birth_date, c.birth_date_precision, t("sg4.dateUnknown"), t("sg4.around"))}
                {c.birth_time ? ` · ${c.birth_time.slice(0, 5)}` : ""}
              </dd>
            </div>
            <div>
              <dt className="text-sm text-muted">{t("sg4.child.mother")}</dt>
              <dd className="font-semibold">
                {c.episode_id ? <Link className="text-brand" to={`/episodes/${c.episode_id}?tab=postpartum`}>{c.mother_name}</Link> : (c.mother_name ?? t("sg4.child.noMotherLink"))}
              </dd>
            </div>
            <div>
              <dt className="text-sm text-muted">{t("sg4.child.facility")}</dt>
              <dd>{c.facility_name}</dd>
            </div>
            <div>
              <dt className="text-sm text-muted">{t("sg4.child.birthOutcome")}</dt>
              <dd>{d.birth_outcome ? label(d.birth_outcome) : t("sg4.child.noBirthRecord")}</dd>
            </div>
            {d.siblings.length > 0 && (
              <div className="sm:col-span-2">
                <dt className="text-sm text-muted">{t("sg4.child.siblings")}</dt>
                <dd className="flex flex-wrap gap-2">
                  {d.siblings.map((s) => (
                    <Link key={s.id} to={`/children/${s.id}`} className="font-semibold text-brand">
                      {s.full_name}
                    </Link>
                  ))}
                </dd>
              </div>
            )}
          </dl>
        )}
      </Card>
      <Tabs items={tabs} value={tab} onChange={setTab} label={t("sg4.child.tabs")} />
      {tab === "care" && <ChildCarePanel childId={c.id} facilityId={c.facility_id} />}
      {tab === "followup" && <ContactsCard subject={subject} facilityId={c.facility_id} contacts={d.contacts} title={t("sg4.contacts.childTitle")} />}
      {tab === "events" && (
        <div className="space-y-6">
          <DischargeCard subject={subject} facilityId={c.facility_id} discharges={d.discharges} canRecord={d.can_record_discharge} />
          <ReadmissionCard subject={subject} readmissions={d.readmissions} canRecord={d.can_record_discharge} />
          <LossCard subject={subject} losses={d.losses} activePause={d.active_pause} canConfirm={d.can_confirm_outcome} />
          <TransferCard subject={subject} facilityId={c.facility_id} transfers={d.transfers} canTransfer={d.can_transfer} />
        </div>
      )}
    </div>
  );
}

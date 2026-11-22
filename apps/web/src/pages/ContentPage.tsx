import { useMutation, useQuery } from "@tanstack/react-query";
import { BookOpenCheck } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { childCareApi, type ContentVersion } from "../api/childCare";
import { ActionError, InlineForm, useActionError } from "../components/care/shared";
import { useEnumLabel } from "../components/birth/shared";
import { PageHeader } from "../components/PageHeader";
import { errorStateKind, PageState } from "../components/PageState";
import { Button } from "../components/ui/button";
import { Card, CardHeader } from "../components/ui/card";
import { Field, Input, Select, Textarea } from "../components/ui/field";
import { CardSkeleton } from "../components/ui/kit";
import { Alert, StatusBadge, type StatusKind } from "../components/ui/status";
import { formatDateTime } from "../lib/format";
import { canAt } from "../lib/roles";
import { useSession } from "../state/session";

const KIND: Record<ContentVersion["status"], StatusKind> = { DRAFT: "pending", APPROVED: "pending", PUBLISHED: "confirmed", SUPERSEDED: "neutral", WITHDRAWN: "attention" };

function Row({ c, facilityId }: { c: ContentVersion; facilityId: string }) {
  const { t } = useTranslation();
  const label = useEnumLabel();
  const { staff } = useSession();
  const ms = staff?.memberships ?? [];
  const errors = useActionError([["content", facilityId]]);
  const act = useMutation({
    mutationFn: (a: "language-review" | "approve" | "publish" | "withdraw") => childCareApi.contentAction(c.id, a, c.version, a === "withdraw" ? "CLINICAL_RECALL" : undefined),
    onSuccess: errors.reload,
    onError: errors.onError,
  });
  return (
    <li className="space-y-2 rounded-lg border border-line p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="font-semibold">
          {c.topic} · {c.language} · {c.version_label}
        </p>
        <StatusBadge kind={KIND[c.status]}>{label(c.status)}</StatusBadge>
      </div>
      <p className="text-sm whitespace-pre-wrap">{c.body_text}</p>
      <p className="text-sm text-muted">
        {c.audio_reference ? t("sg5.content.audio", { ref: c.audio_reference, lang: c.audio_language ?? "" }) : t("sg5.content.noAudio")} · {t("sg5.content.source", { source: c.source })}
      </p>
      <p className="text-sm text-muted">
        {c.language_reviewed_by_name ? t("sg5.content.reviewedBy", { name: c.language_reviewed_by_name }) : t("sg5.content.notReviewed")}
        {c.approved_by_name ? ` · ${t("sg5.content.approvedBy", { name: c.approved_by_name })}` : ""}
        {c.published_at ? ` · ${t("sg5.content.publishedAt", { when: formatDateTime(c.published_at) })}` : ""}
        {c.withdrawn_at ? ` · ${t("sg5.content.withdrawnAt", { when: formatDateTime(c.withdrawn_at) })}` : ""}
      </p>
      <ActionError message={errors.message} />
      <div className="flex flex-wrap gap-2">
        {c.status === "DRAFT" && !c.language_reviewed_by_name && canAt(ms, facilityId, "EDIT_CONTENT") && (
          <Button size="sm" variant="secondary" onClick={() => act.mutate("language-review")}>{t("sg5.content.recordReview")}</Button>
        )}
        {c.status === "DRAFT" && canAt(ms, facilityId, "APPROVE_CONTENT") && <Button size="sm" onClick={() => act.mutate("approve")}>{t("sg5.content.approve")}</Button>}
        {c.status === "APPROVED" && canAt(ms, facilityId, "APPROVE_CONTENT") && <Button size="sm" onClick={() => act.mutate("publish")}>{t("sg5.content.publish")}</Button>}
        {(c.status === "PUBLISHED" || c.status === "APPROVED" || c.status === "SUPERSEDED") && canAt(ms, facilityId, "WITHDRAW_CONTENT") && (
          <Button size="sm" variant="secondary" onClick={() => act.mutate("withdraw")}>{t("sg5.content.withdraw")}</Button>
        )}
      </div>
    </li>
  );
}

/** Education content versions: prepare, review, approve, publish, withdraw (F034). */
export function ContentPage() {
  const { t } = useTranslation();
  const { staff } = useSession();
  const ms = staff?.memberships ?? [];
  const [facilityId, setFacilityId] = useState(ms[0]?.facility_id ?? "");
  const errors = useActionError([["content", facilityId]]);
  const q = useQuery({ queryKey: ["content", facilityId], queryFn: () => childCareApi.content(facilityId), enabled: !!facilityId });
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ topic: "", stage: "", language: "en", version_label: "v1", body_text: "", audio_reference: "", source: "", expires_on: "" });
  const create = useMutation({
    mutationFn: () =>
      childCareApi.createContent({
        facility_id: facilityId,
        ...form,
        audio_reference: form.audio_reference || null,
        audio_language: form.audio_reference ? form.language : null,
        expires_on: form.expires_on || null,
      }),
    onSuccess: () => {
      setOpen(false);
      errors.reload();
    },
    onError: errors.onError,
  });
  const set = (k: keyof typeof form) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value });
  return (
    <div className="space-y-6">
      <PageHeader title={t("sg5.content.title")} description={t("sg5.content.description")} showContext={false} />
      <Alert kind="info">{t("sg5.content.rules")}</Alert>
      <Card>
        <CardHeader
          icon={BookOpenCheck}
          title={t("sg5.content.versions")}
          actions={canAt(ms, facilityId, "EDIT_CONTENT") && !open ? <Button size="sm" onClick={() => setOpen(true)}>{t("sg5.content.new")}</Button> : null}
        />
        {ms.length > 1 && (
          <Field label={t("sg4.child.facility")} htmlFor="ct-fac">
            <Select id="ct-fac" value={facilityId} onChange={(e) => setFacilityId(e.target.value)}>
              {ms.map((m) => (
                <option key={m.facility_id} value={m.facility_id}>{m.facility_name}</option>
              ))}
            </Select>
          </Field>
        )}
        <ActionError message={errors.message} />
        {open && (
          <InlineForm onSubmit={() => create.mutate()} onCancel={() => setOpen(false)} submitLabel={t("sg4.save")} busy={create.isPending}>
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label={t("sg5.content.topic")} htmlFor="cv-t"><Input id="cv-t" required maxLength={120} value={form.topic} onChange={set("topic")} /></Field>
              <Field label={t("sg5.content.stage")} htmlFor="cv-s"><Input id="cv-s" required maxLength={60} value={form.stage} onChange={set("stage")} /></Field>
              <Field label={t("sg5.content.language")} htmlFor="cv-l"><Input id="cv-l" required maxLength={10} value={form.language} onChange={set("language")} /></Field>
              <Field label={t("sg5.content.version")} htmlFor="cv-v"><Input id="cv-v" required maxLength={30} value={form.version_label} onChange={set("version_label")} /></Field>
            </div>
            <Field label={t("sg5.content.text")} htmlFor="cv-b"><Textarea id="cv-b" required maxLength={8000} value={form.body_text} onChange={set("body_text")} /></Field>
            <Field label={t("sg5.content.audioRef")} htmlFor="cv-a" hint={t("sg5.content.audioHint")}><Input id="cv-a" maxLength={300} value={form.audio_reference} onChange={set("audio_reference")} /></Field>
            <Field label={t("sg5.content.sourceLabel")} htmlFor="cv-src"><Input id="cv-src" required maxLength={300} value={form.source} onChange={set("source")} /></Field>
            <Field label={t("sg5.content.expires")} htmlFor="cv-x"><Input id="cv-x" type="date" value={form.expires_on} onChange={set("expires_on")} /></Field>
          </InlineForm>
        )}
        {q.isPending ? (
          <CardSkeleton lines={3} />
        ) : q.isError ? (
          <PageState kind={errorStateKind(q.error)} />
        ) : q.data.length === 0 ? (
          <p className="text-muted">{t("sg5.content.none")}</p>
        ) : (
          <ul className="space-y-3">
            {q.data.map((c) => (
              <Row key={c.id} c={c} facilityId={facilityId} />
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}

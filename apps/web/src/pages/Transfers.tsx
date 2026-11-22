import { useMutation, useQuery } from "@tanstack/react-query";
import { ArrowRightLeft } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { birthApi, type Transfer } from "../api/birth";
import { ActionError, InlineForm, useActionError } from "../components/care/shared";
import { useEnumLabel } from "../components/birth/shared";
import { PageHeader } from "../components/PageHeader";
import { errorStateKind, PageState } from "../components/PageState";
import { Button } from "../components/ui/button";
import { Card, CardHeader } from "../components/ui/card";
import { Field, Select } from "../components/ui/field";
import { CardSkeleton } from "../components/ui/kit";
import { formatDate, formatDateTime } from "../lib/format";

function IncomingRow({ x }: { x: Transfer }) {
  const { t } = useTranslation();
  const label = useEnumLabel();
  const errors = useActionError([["incoming"], ["tasks"]]);
  const [declining, setDeclining] = useState(false);
  const [reason, setReason] = useState("NOT_OUR_AREA");
  const accept = useMutation({ mutationFn: () => birthApi.respondTransfer(x.id, "accept", x.version), onSuccess: errors.reload, onError: errors.onError });
  const decline = useMutation({ mutationFn: () => birthApi.respondTransfer(x.id, "decline", x.version, reason), onSuccess: errors.reload, onError: errors.onError });
  return (
    <li className="space-y-2 rounded-lg border border-line p-3 md:p-4">
      <p className="font-semibold">
        {x.subject_name} · {label(x.subject)}
      </p>
      <p className="text-sm text-muted">
        {t("sg4.transfer.route", { from: x.from_facility_name, to: x.to_facility_name })} · {t("sg4.transfer.owner", { name: x.receiving_owner_name ?? "" })}
      </p>
      <p className="text-sm text-muted">
        {t("sg4.transfer.requestedBy", { name: x.requested_by_name ?? "", when: formatDateTime(x.requested_at) })}
        {x.moved_on ? ` · ${t("sg4.transfer.movedOn")}: ${formatDate(x.moved_on)}` : ""} · {t("sg4.transfer.openTasks", { count: x.open_task_count })}
      </p>
      {x.handover_note && <p className="text-sm">{x.handover_note}</p>}
      <ActionError message={errors.message} />
      {!declining ? (
        <div className="flex flex-wrap gap-2">
          <Button size="sm" onClick={() => accept.mutate()} disabled={accept.isPending}>
            {t("sg4.transfer.accept")}
          </Button>
          <Button size="sm" variant="secondary" onClick={() => setDeclining(true)}>
            {t("sg4.transfer.decline")}
          </Button>
        </div>
      ) : (
        <InlineForm onSubmit={() => decline.mutate()} onCancel={() => setDeclining(false)} submitLabel={t("sg4.transfer.decline")} busy={decline.isPending}>
          <Field label={t("sg4.reason")} htmlFor={`dec-${x.id}`}>
            <Select id={`dec-${x.id}`} value={reason} onChange={(e) => setReason(e.target.value)}>
              {["NOT_OUR_AREA", "NO_CAPACITY", "WRONG_PERSON", "OTHER"].map((r) => (
                <option key={r} value={r}>{label(r)}</option>
              ))}
            </Select>
          </Field>
        </InlineForm>
      )}
    </li>
  );
}

/** Handovers waiting for this person (or their facility) to accept (F027). */
export function Transfers() {
  const { t } = useTranslation();
  const q = useQuery({ queryKey: ["incoming"], queryFn: birthApi.incoming });
  return (
    <div className="space-y-6">
      <PageHeader title={t("sg4.transfer.incomingTitle")} description={t("sg4.transfer.incomingBody")} showContext={false} />
      <Card>
        <CardHeader icon={ArrowRightLeft} title={t("sg4.transfer.waitingList")} />
        {q.isPending ? (
          <CardSkeleton lines={3} />
        ) : q.isError ? (
          <PageState kind={errorStateKind(q.error)} />
        ) : q.data.length === 0 ? (
          <p className="text-muted">{t("sg4.transfer.noneWaiting")}</p>
        ) : (
          <ul className="space-y-3">
            {q.data.map((x) => (
              <IncomingRow key={x.id} x={x} />
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}

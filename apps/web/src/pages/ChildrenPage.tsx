import { useMutation, useQuery } from "@tanstack/react-query";
import { Baby, Search } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router";
import { birthApi, type DatePrecision, type InfoSource } from "../api/birth";
import { ActionError, InlineForm, useActionError } from "../components/care/shared";
import { SourceSelect } from "../components/birth/SubjectCards";
import { datePrecisionText, DateWithPrecision } from "../components/birth/shared";
import { PageHeader } from "../components/PageHeader";
import { errorStateKind, PageState } from "../components/PageState";
import { Button } from "../components/ui/button";
import { Card, CardHeader } from "../components/ui/card";
import { Field, Input, Select } from "../components/ui/field";
import { CardSkeleton } from "../components/ui/kit";
import { Alert } from "../components/ui/status";
import { useSession } from "../state/session";

/** Children at one of the caller's facilities, and entry of an existing
 * child whose history is incomplete (F022, AT29). */
export function ChildrenPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { staff } = useSession();
  const memberships = staff?.memberships ?? [];
  const [facilityId, setFacilityId] = useState(memberships[0]?.facility_id ?? "");
  const [q, setQ] = useState("");
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [date, setDate] = useState("");
  const [precision, setPrecision] = useState<DatePrecision>("UNKNOWN");
  const [source, setSource] = useState<InfoSource>("FAMILY_REPORT");
  const errors = useActionError([["children", facilityId]]);
  const list = useQuery({ queryKey: ["children", facilityId, q], queryFn: () => birthApi.children(facilityId, q), enabled: !!facilityId });
  const create = useMutation({
    mutationFn: () => birthApi.createChild({ facility_id: facilityId, full_name: name, birth_date: precision === "UNKNOWN" ? null : date, birth_date_precision: precision, source }),
    onSuccess: (child) => navigate(`/children/${child.id}`),
    onError: errors.onError,
  });
  return (
    <div className="space-y-6">
      <PageHeader title={t("sg4.children.pageTitle")} description={t("sg4.children.pageBody")} showContext={false} />
      <Card>
        <CardHeader
          icon={Baby}
          title={t("sg4.children.listTitle")}
          actions={!open ? <Button size="sm" onClick={() => setOpen(true)}>{t("sg4.children.addExisting")}</Button> : null}
        />
        <div className="mb-4 grid gap-3 sm:grid-cols-2">
          {memberships.length > 1 && (
            <Field label={t("sg4.child.facility")} htmlFor="ch-fac">
              <Select id="ch-fac" value={facilityId} onChange={(e) => setFacilityId(e.target.value)}>
                {memberships.map((m) => (
                  <option key={m.facility_id} value={m.facility_id}>{m.facility_name}</option>
                ))}
              </Select>
            </Field>
          )}
          <Field label={t("sg4.children.search")} htmlFor="ch-q">
            <div className="relative">
              <Search aria-hidden className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-faint" />
              <Input id="ch-q" className="pl-9" value={q} onChange={(e) => setQ(e.target.value)} />
            </div>
          </Field>
        </div>
        {open && (
          <InlineForm onSubmit={() => create.mutate()} onCancel={() => setOpen(false)} submitLabel={t("sg4.save")} busy={create.isPending}>
            <Alert kind="info">{t("sg4.children.incompleteOk")}</Alert>
            <ActionError message={errors.message} />
            <Field label={t("sg4.child.name")} htmlFor="nc-name">
              <Input id="nc-name" required maxLength={200} value={name} onChange={(e) => setName(e.target.value)} />
            </Field>
            <DateWithPrecision id="nc" label={t("sg4.child.birthDate")} date={date} precision={precision} onDate={setDate} onPrecision={setPrecision} />
            <SourceSelect id="nc-src" value={source} onChange={setSource} />
          </InlineForm>
        )}
        {list.isPending ? (
          <CardSkeleton lines={3} />
        ) : list.isError ? (
          <PageState kind={errorStateKind(list.error)} />
        ) : list.data.length === 0 ? (
          <p className="text-muted">{t("sg4.children.none")}</p>
        ) : (
          <ul className="divide-y divide-line/70">
            {list.data.map((c) => (
              <li key={c.id} className="flex flex-wrap items-center justify-between gap-2 py-3">
                <Link to={`/children/${c.id}`} className="font-semibold text-brand">
                  {c.full_name}
                </Link>
                <span className="text-sm text-muted">
                  {datePrecisionText(c.birth_date, c.birth_date_precision, t("sg4.dateUnknown"), t("sg4.around"))}
                  {c.mother_name ? ` · ${t("sg4.child.motherIs", { name: c.mother_name })}` : ""}
                </span>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}

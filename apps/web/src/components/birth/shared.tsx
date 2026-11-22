import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { workApi } from "../../api/client";
import type { DatePrecision } from "../../api/birth";
import { DATE_PRECISIONS } from "../../api/birth";
import { formatDate } from "../../lib/format";
import { Field, Input, Select } from "../ui/field";

/** "NEONATAL_DEATH" -> "Neonatal death" (used when no translation exists). */
export function humanize(value: string): string {
  const s = value.replace(/_/g, " ").toLowerCase();
  return s.charAt(0).toUpperCase() + s.slice(1);
}

export function useEnumLabel() {
  const { t } = useTranslation();
  return (value: string | null | undefined) => (value ? t(`sg4.enum.${value}`, { defaultValue: humanize(value) }) : "—");
}

/** A date that may be exact, approximate or unknown. Unknown means no date. */
export function datePrecisionText(date: string | null, precision: DatePrecision, unknown: string, approx: string): string {
  if (precision === "UNKNOWN" || !date) return unknown;
  return precision === "APPROXIMATE" ? `${approx} ${formatDate(date)}` : formatDate(date);
}

export function DateWithPrecision({
  id,
  label,
  date,
  precision,
  onDate,
  onPrecision,
}: {
  id: string;
  label: string;
  date: string;
  precision: DatePrecision;
  onDate: (v: string) => void;
  onPrecision: (v: DatePrecision) => void;
}) {
  const { t } = useTranslation();
  const label_ = useEnumLabel();
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      <Field label={t("sg4.precision")} htmlFor={`${id}-precision`}>
        <Select
          id={`${id}-precision`}
          value={precision}
          onChange={(e) => {
            const v = e.target.value as DatePrecision;
            onPrecision(v);
            if (v === "UNKNOWN") onDate("");
          }}
        >
          {DATE_PRECISIONS.map((p) => (
            <option key={p} value={p}>
              {label_(p)}
            </option>
          ))}
        </Select>
      </Field>
      {precision !== "UNKNOWN" && (
        <Field label={label} htmlFor={`${id}-date`}>
          <Input id={`${id}-date`} type="date" required value={date} onChange={(e) => onDate(e.target.value)} />
        </Field>
      )}
    </div>
  );
}

/** Active staff who work at the facility (the server re-checks on save). */
export function StaffSelect({
  id,
  label,
  facilityId,
  value,
  onChange,
  roles,
  optional,
}: {
  id: string;
  label: string;
  facilityId: string;
  value: string;
  onChange: (v: string) => void;
  roles?: string[];
  optional?: boolean;
}) {
  const { t } = useTranslation();
  const people = useQuery({ queryKey: ["workload", facilityId], queryFn: () => workApi.workload(facilityId) });
  const options = (people.data?.people ?? []).filter((p) => p.works_here && (!roles || (p.role && roles.includes(p.role))));
  return (
    <Field label={label} htmlFor={id}>
      <Select id={id} value={value} required={!optional} onChange={(e) => onChange(e.target.value)}>
        <option value="">{optional ? t("sg4.none") : t("sg4.choose")}</option>
        {options.map((p) => (
          <option key={p.staff_user_id} value={p.staff_user_id}>
            {p.full_name} ({p.role})
          </option>
        ))}
      </Select>
    </Field>
  );
}

export function newKey(): string {
  return typeof crypto !== "undefined" && "randomUUID" in crypto ? crypto.randomUUID() : `${Date.now()}-${Math.random()}`;
}

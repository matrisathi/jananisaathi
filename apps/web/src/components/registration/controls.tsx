// Small controls for the registration wizard, built on the existing UI kit
// (Input/Select/Textarea, colour tokens). Every control is bound to a dotted
// path in the form state, shows a Required/Optional tag, and its inline error.
import { ChevronDown } from "lucide-react";
import type * as React from "react";
import type { TFunction } from "i18next";
import { getIn } from "../../lib/formPath";
import type { FormContext, RegistrationForm, StepErrors } from "../../lib/registrationForm";
import { cn } from "../../lib/utils";
import { Hint, Input, Select, Textarea } from "../ui/field";

export interface Kit {
  form: RegistrationForm;
  set: (path: string, value: unknown) => void;
  errors: StepErrors;
  ctx: FormContext;
  t: TFunction;
}

export const fieldId = (path: string) => `reg-${path.replace(/\./g, "-")}`;

export function errorText(kit: Kit, path: string): string | undefined {
  const e = kit.errors[path];
  return e ? String(kit.t(e.key, e.params)) : undefined;
}

export function FieldShell({
  id,
  label,
  required,
  hint,
  error,
  children,
  className,
}: {
  id: string;
  label: string;
  required?: boolean;
  hint?: string;
  error?: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("space-y-1.5", className)}>
      <label htmlFor={id} className="flex flex-wrap items-baseline gap-2 text-sm font-semibold text-ink">
        {label}
        {required && <span className="text-xs font-medium text-problem">*</span>}
      </label>
      {children}
      {hint && !error && <Hint id={`${id}-hint`}>{hint}</Hint>}
      {error && (
        <p id={`${id}-error`} role="alert" className="mt-1 text-sm font-medium text-problem">
          {error}
        </p>
      )}
    </div>
  );
}

const describedBy = (id: string, hint?: string, error?: string) =>
  error ? `${id}-error` : hint ? `${id}-hint` : undefined;

export function TextField({
  kit,
  path,
  label,
  required,
  hint,
  type = "text",
  inputMode,
  multiline,
  className,
  errorPath,
  max,
}: {
  kit: Kit;
  path: string;
  label: string;
  required?: boolean;
  hint?: string;
  type?: "text" | "date" | "number" | "tel";
  inputMode?: React.HTMLAttributes<HTMLInputElement>["inputMode"];
  multiline?: boolean;
  className?: string;
  /** When the validator reports this field under a different path. */
  errorPath?: string;
  max?: string;
}) {
  const id = fieldId(path);
  const error = errorText(kit, errorPath ?? path);
  const value = (getIn(kit.form, path) as string | undefined) ?? "";
  const common = {
    id,
    value,
    "aria-invalid": error ? true : undefined,
    "aria-describedby": describedBy(id, hint, error),
    className: cn(error && "border-problem-line"),
  };
  return (
    <FieldShell id={id} label={label} required={required} hint={hint} error={error} className={className}>
      {multiline ? (
        <Textarea {...common} rows={2} onChange={(e) => kit.set(path, e.target.value)} />
      ) : (
        <Input
          {...common}
          type={type}
          inputMode={inputMode}
          autoComplete="off"
          max={max}
          onChange={(e) => kit.set(path, e.target.value)}
        />
      )}
    </FieldShell>
  );
}

export function SelectField({
  kit,
  path,
  label,
  options,
  required,
  hint,
  blankLabel,
  className,
}: {
  kit: Kit;
  path: string;
  label: string;
  options: { value: string; label: string }[];
  required?: boolean;
  hint?: string;
  /** Text of the empty choice ("not asked"); omit to have no empty choice. */
  blankLabel?: string;
  className?: string;
}) {
  const id = fieldId(path);
  const error = errorText(kit, path);
  const value = (getIn(kit.form, path) as string | undefined) ?? "";
  return (
    <FieldShell id={id} label={label} required={required} hint={hint} error={error} className={className}>
      <Select
        id={id}
        value={value}
        aria-invalid={error ? true : undefined}
        aria-describedby={describedBy(id, hint, error)}
        className={cn(error && "border-problem-line")}
        onChange={(e) => kit.set(path, e.target.value)}
      >
        {blankLabel !== undefined && <option value="">{blankLabel}</option>}
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </Select>
    </FieldShell>
  );
}

/** Choice between a few values shown as buttons. The first button clears the
 * answer ("Not asked"), so "not asked" stays distinct from "Unknown". */
export function ChoiceField({
  kit,
  path,
  label,
  values,
  enumGroup,
  required,
  hint,
  allowClear = true,
  labels,
}: {
  kit: Kit;
  path: string;
  label: string;
  values: readonly string[];
  enumGroup: string;
  required?: boolean;
  hint?: string;
  allowClear?: boolean;
  /** Override the label of some values (e.g. NO = "No known allergies"). */
  labels?: Partial<Record<string, string>>;
}) {
  const id = fieldId(path);
  const error = errorText(kit, path);
  const value = (getIn(kit.form, path) as string | undefined) ?? "";
  const options = [...(allowClear ? [{ value: "", label: kit.t("reg.answerNotAsked") }] : []), ...values.map((v) => ({ value: v, label: labels?.[v] ?? kit.t(`reg.enum.${enumGroup}.${v}`) }))];
  return (
    <fieldset className="space-y-1.5" aria-describedby={describedBy(id, hint, error)}>
      <legend id={id} className="flex flex-wrap items-baseline gap-2 text-sm font-semibold text-ink">
        {label}
        {required && <span className="text-xs font-medium text-problem">*</span>}
      </legend>
      <div className="flex flex-wrap gap-1.5" role="radiogroup" aria-labelledby={id}>
        {options.map((o) => {
          const selected = value === o.value;
          return (
            <button
              key={o.value || "clear"}
              type="button"
              role="radio"
              aria-checked={selected}
              onClick={() => kit.set(path, o.value)}
              className={cn(
                "min-h-10 rounded-md border px-3 text-sm font-medium transition-colors md:min-h-9",
                selected
                  ? o.value === ""
                    ? "border-line-strong bg-subtle text-ink"
                    : "border-brand bg-brand-soft text-brand-strong"
                  : "border-line bg-surface text-ink-2 hover:bg-subtle",
              )}
            >
              {o.label}
            </button>
          );
        })}
      </div>
      {hint && !error && <Hint id={`${id}-hint`}>{hint}</Hint>}
      {error && (
        <p id={`${id}-error`} role="alert" className="text-sm font-medium text-problem">
          {error}
        </p>
      )}
    </fieldset>
  );
}

export function CheckField({ id, label, checked, onChange }: { id: string; label: string; checked: boolean; onChange: (v: boolean) => void }) {
  return (
    <label htmlFor={id} className="inline-flex min-h-10 cursor-pointer items-center gap-2.5 text-sm text-ink">
      <input id={id} type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} className="size-4 accent-brand" />
      {label}
    </label>
  );
}

/** Progressive disclosure for optional groups. Opens itself when it holds an error. */
export function Disclosure({
  title,
  summary,
  defaultOpen,
  forceOpen,
  children,
}: {
  title: string;
  summary?: string;
  defaultOpen?: boolean;
  forceOpen?: boolean;
  children: React.ReactNode;
}) {
  return (
    <details open={forceOpen || defaultOpen} className="group rounded-lg border border-line bg-page/60">
      <summary className="flex min-h-12 cursor-pointer list-none items-center justify-between gap-3 px-4 py-2 font-semibold text-ink [&::-webkit-details-marker]:hidden">
        <span>
          {title}
          {summary && <span className="ml-2 text-sm font-normal text-muted">{summary}</span>}
        </span>
        <ChevronDown aria-hidden className="size-4 text-muted transition-transform group-open:rotate-180" />
      </summary>
      <div className="space-y-5 border-t border-line px-4 py-4">{children}</div>
    </details>
  );
}

export function Grid({ children, cols = 2 }: { children: React.ReactNode; cols?: 2 | 3 | 4 }) {
  const c = { 2: "md:grid-cols-2", 3: "md:grid-cols-3", 4: "md:grid-cols-2 lg:grid-cols-4" }[cols];
  return <div className={cn("grid grid-cols-1 gap-5", c)}>{children}</div>;
}

export function SubHeading({ children }: { children: React.ReactNode }) {
  return <h4 className="text-sm font-semibold uppercase tracking-wide text-muted">{children}</h4>;
}

export function hasErrorUnder(errors: StepErrors, prefixes: string[]): boolean {
  return Object.keys(errors).some((k) => prefixes.some((p) => k === p || k.startsWith(`${p}.`)));
}

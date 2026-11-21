// Six-step maternal registration (D16 redesign). Creates the mother's profile
// (or uses one already on record), opens her pregnancy record and stores the
// structured baseline through POST /registrations. Drafts live on the server,
// private to their author; nothing is kept in browser storage.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, FileClock, Save, Trash2 } from "lucide-react";
import { useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { ApiError, api, registrationApi, workApi, type DraftListItem, type Person, type RegistrationOut } from "../api/client";
import type { Kit } from "../components/registration/controls";
import { ReviewPanel } from "../components/registration/ReviewPanel";
import { StepAssessment } from "../components/registration/StepAssessment";
import { StepAssignment } from "../components/registration/StepAssignment";
import { StepIdentity } from "../components/registration/StepIdentity";
import { StepMedical } from "../components/registration/StepMedical";
import { StepObstetric } from "../components/registration/StepObstetric";
import { StepPregnancy } from "../components/registration/StepPregnancy";
import { PageState } from "../components/PageState";
import { Button } from "../components/ui/button";
import { Card } from "../components/ui/card";
import { Alert } from "../components/ui/status";
import { attemptKey, createAttemptStore } from "../lib/attempts";
import { formatDateTime, todayIso } from "../lib/format";
import { setIn } from "../lib/formPath";
import {
  draftLabel,
  emptyForm,
  firstInvalidStep,
  formFromDraft,
  STEP_COUNT,
  toRegistrationPayload,
  validateStep,
  type FormContext,
  type RegistrationForm,
} from "../lib/registrationForm";
import { buildReview } from "../lib/registrationReview";
import { activeEpisodeFromConflict, duplicateQuery } from "../lib/registrationWizard";
import { canAt } from "../lib/roles";
import { cn } from "../lib/utils";
import { useSession } from "../state/session";

const REVIEW = STEP_COUNT + 1;

export function RegistrationWizard({ onOpenEpisode }: { onOpenEpisode: (episodeId: string) => void }) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const { staff } = useSession();
  const memberships = useMemo(() => staff?.memberships ?? [], [staff]);
  const facilities = useMemo(
    () => memberships.filter((m) => canAt(memberships, m.facility_id, "REGISTER_MOTHER")),
    [memberships],
  );

  const [form, setForm] = useState<RegistrationForm>(() => emptyForm(facilities[0]?.facility_id ?? ""));
  const [step, setStep] = useState(1);
  const [maxStep, setMaxStep] = useState(1);
  const [showErrors, setShowErrors] = useState(false);
  const [draft, setDraft] = useState<{ id: string; version: number } | null>(null);
  const [notice, setNotice] = useState<{ kind: "info" | "problem"; text: string } | null>(null);
  const [duplicates, setDuplicates] = useState<Person[] | null>(null);
  const [dupCleared, setDupCleared] = useState<string | null>(null);
  const [result, setResult] = useState<RegistrationOut | null>(null);
  const attempts = useRef(createAttemptStore());

  const fid = form.facility_id;
  const ctx: FormContext = useMemo(
    () => ({
      today: todayIso(),
      canAssess: canAt(memberships, fid, "RECORD_INITIAL_ASSESSMENT"),
      canSetRisk: canAt(memberships, fid, "SET_RISK_STATUS"),
      canConfirmDating: canAt(memberships, fid, "CONFIRM_DATING"),
    }),
    [memberships, fid],
  );

  const workload = useQuery({ queryKey: ["workload", fid], queryFn: () => workApi.workload(fid), enabled: !!fid });
  const drafts = useQuery({ queryKey: ["registration-drafts", fid], queryFn: () => registrationApi.listDrafts(fid), enabled: !!fid });

  const errors = showErrors && step <= STEP_COUNT ? validateStep(step, form, ctx) : {};
  const kit: Kit = {
    form,
    set: (path, value) => setForm((prev) => setIn(prev, path, value)),
    errors,
    ctx,
    t,
  };

  const goTo = (s: number) => {
    setStep(s);
    setMaxStep((m) => Math.max(m, s));
    setShowErrors(false);
    setNotice(null);
    window.scrollTo?.({ top: 0, behavior: "smooth" });
  };

  // --- drafts ---------------------------------------------------------------
  const saveDraft = useMutation({
    mutationFn: async () => {
      const body = {
        label: draftLabel(form) || t("reg.unnamedDraft"),
        current_step: Math.min(step, STEP_COUNT),
        data: form as unknown as Record<string, unknown>,
      };
      return draft
        ? registrationApi.updateDraft(draft.id, { ...body, expected_version: draft.version })
        : registrationApi.createDraft({ ...body, facility_id: form.facility_id });
    },
    onSuccess: (d) => {
      setDraft({ id: d.id, version: d.version });
      setNotice({ kind: "info", text: t("reg.draftSaved") });
      void queryClient.invalidateQueries({ queryKey: ["registration-drafts"] });
    },
    onError: (err) => setNotice({ kind: "problem", text: err instanceof ApiError ? err.message : t("reg.draftFailed") }),
  });

  const resume = useMutation({
    mutationFn: (item: DraftListItem) => registrationApi.getDraft(item.id),
    onSuccess: (d) => {
      const restored = formFromDraft(d.data, d.facility_id);
      if (!restored) {
        setNotice({ kind: "problem", text: t("reg.drafts.unreadable") });
        return;
      }
      setForm(restored);
      setDraft({ id: d.id, version: d.version });
      setStep(d.current_step);
      setMaxStep(d.current_step);
      setNotice({ kind: "info", text: t("reg.drafts.resumed") });
    },
  });

  const discard = useMutation({
    mutationFn: (id: string) => registrationApi.discardDraft(id),
    onSuccess: () => {
      setDraft(null);
      setForm(emptyForm(facilities[0]?.facility_id ?? ""));
      goTo(1);
      setMaxStep(1);
      void queryClient.invalidateQueries({ queryKey: ["registration-drafts"] });
    },
  });

  // --- duplicate check (step 1 → 2) -------------------------------------------
  const dupCheck = useMutation({
    mutationFn: async (q: { phone?: string; full_name?: string }) => {
      const found = new Map<string, Person>();
      if (q.phone) for (const p of await api.searchPeople({ phone: q.phone })) found.set(p.id, p);
      if (q.full_name) for (const p of await api.searchPeople({ full_name: q.full_name })) found.set(p.id, p);
      return [...found.values()];
    },
    onSuccess: (people, q) => {
      if (people.length === 0) {
        setDupCleared(JSON.stringify(q));
        goTo(2);
      } else {
        setDuplicates(people);
      }
    },
  });

  const useExisting = (p: Person) => {
    setForm((prev) => ({
      ...prev,
      facility_id: p.registering_facility_id,
      existing_person: { id: p.id, full_name: p.full_name, facility_id: p.registering_facility_id },
    }));
    setDuplicates(null);
    goTo(2);
  };

  // --- navigation -----------------------------------------------------------
  const next = () => {
    const errs = validateStep(step, form, ctx);
    if (Object.keys(errs).length > 0) {
      setShowErrors(true);
      setNotice({ kind: "problem", text: t("reg.fixErrors") });
      return;
    }
    if (step === 1) {
      const q = duplicateQuery(form);
      if (q && dupCleared !== JSON.stringify(q)) {
        dupCheck.mutate(q);
        return;
      }
    }
    goTo(step + 1);
  };

  const openReview = () => {
    const bad = firstInvalidStep(form, ctx);
    if (bad !== null) {
      setStep(bad);
      setShowErrors(true);
      setNotice({ kind: "problem", text: t("reg.fixErrors") });
      return;
    }
    goTo(REVIEW);
  };

  // --- submit ---------------------------------------------------------------
  const submit = useMutation({
    mutationFn: () => {
      const body = toRegistrationPayload(form, ctx, draft?.id ?? null);
      return registrationApi.register(body, attemptKey(attempts.current, "registration", body));
    },
    onSuccess: (out) => {
      setResult(out);
      void queryClient.invalidateQueries({ queryKey: ["registration-drafts"] });
    },
    onError: (err) => {
      const existing = activeEpisodeFromConflict(err);
      if (existing) {
        setNotice({ kind: "info", text: t("reg.existing.activeEpisode") });
        onOpenEpisode(existing);
      }
    },
  });

  if (facilities.length === 0) return <PageState kind="no-access" body={t("reg.noFacilities")} />;

  if (result) {
    const name = form.existing_person?.full_name ?? form.identity.full_name.trim();
    return (
      <Card className="space-y-5">
        <div className="flex items-start gap-3">
          <CheckCircle2 aria-hidden className="mt-0.5 size-6 text-confirmed" />
          <div>
            <h2 className="text-lg font-semibold">{t("reg.success.title", { name })}</h2>
            <p className="text-sm text-muted">
              {t("reg.success.recordId")}: <span className="font-mono text-ink">{result.maternal_record_id}</span>
            </p>
          </div>
        </div>
        <div>
          <h3 className="font-semibold">{t("reg.success.pending")}</h3>
          {result.pending.length === 0 ? (
            <p className="text-sm text-muted">{t("reg.success.nothingPending")}</p>
          ) : (
            <ul className="mt-2 list-disc space-y-1 pl-5 text-sm">
              {result.pending.map((p) => (
                <li key={p.code}>{p.label}</li>
              ))}
            </ul>
          )}
          <p className="mt-3 text-sm text-muted">{t("reg.summary.documentsHint")}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button type="button" onClick={() => onOpenEpisode(result.episode_id)}>
            {t("reg.success.openRecord")}
          </Button>
          <Button
            type="button"
            variant="secondary"
            onClick={() => {
              setResult(null);
              setDraft(null);
              setDupCleared(null);
              setForm(emptyForm(facilities[0]?.facility_id ?? ""));
              setMaxStep(1);
              goTo(1);
            }}
          >
            {t("reg.success.another")}
          </Button>
        </div>
      </Card>
    );
  }

  const facilityName = (id: string) => memberships.find((m) => m.facility_id === id)?.facility_name ?? id;
  const staffName = (id: string) => workload.data?.people.find((p) => p.staff_user_id === id)?.full_name ?? id;
  const stepTitle = step === REVIEW ? t("reg.section.review") : t(`reg.steps.s${step}Title`);
  const stepDesc = step === REVIEW ? t("reg.steps.s6Desc") : t(`reg.steps.s${step}Desc`);
  const submitError = submit.error && !activeEpisodeFromConflict(submit.error) ? (submit.error instanceof ApiError ? submit.error.message : t("reg.failed")) : null;
  const myDrafts = (drafts.data ?? []).filter((d) => d.id !== draft?.id);

  return (
    <div className="space-y-4">
      {step === 1 && !draft && myDrafts.length > 0 && (
        <Card className="space-y-3">
          <h2 className="flex items-center gap-2 font-semibold">
            <FileClock aria-hidden className="size-4 text-brand" />
            {t("reg.drafts.title")}
          </h2>
          <ul className="divide-y divide-line">
            {myDrafts.map((d) => (
              <li key={d.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                <span>
                  <span className="font-medium">{d.label}</span>{" "}
                  <span className="text-sm text-muted">
                    {t("reg.drafts.step", { step: d.current_step })} · {t("reg.drafts.savedAt", { when: formatDateTime(d.updated_at) })}
                  </span>
                </span>
                <Button type="button" size="sm" variant="secondary" disabled={resume.isPending} onClick={() => resume.mutate(d)}>
                  {t("reg.drafts.resume")}
                </Button>
              </li>
            ))}
          </ul>
        </Card>
      )}

      <Card className="space-y-6">
        <nav aria-label={t("reg.title")}>
          <ol className="flex flex-wrap gap-1.5">
            {Array.from({ length: REVIEW }, (_, n) => n + 1).map((s) => {
              const label = s === REVIEW ? t("reg.toReview") : t(`reg.steps.short${s}`);
              const reachable = s <= maxStep;
              return (
                <li key={s}>
                  <button
                    type="button"
                    disabled={!reachable || s === step}
                    aria-current={s === step ? "step" : undefined}
                    onClick={() => (s === REVIEW ? openReview() : goTo(s))}
                    className={cn(
                      "inline-flex min-h-9 items-center gap-1.5 rounded-full border px-3 text-sm font-medium",
                      s === step
                        ? "border-brand bg-brand text-brand-ink"
                        : reachable
                          ? "border-line bg-surface text-ink hover:bg-subtle"
                          : "border-line bg-subtle text-muted",
                    )}
                  >
                    <span aria-hidden className="text-xs opacity-80">
                      {s === REVIEW ? "✓" : s}
                    </span>
                    {label}
                  </button>
                </li>
              );
            })}
          </ol>
        </nav>

        <header className="space-y-1">
          {step <= STEP_COUNT && <p className="text-sm font-medium text-brand">{t("reg.stepOf", { step, count: STEP_COUNT })}</p>}
          <h2 className="text-xl font-semibold text-ink">{stepTitle}</h2>
          <p className="text-muted">{stepDesc}</p>
          {draft && <p className="text-sm text-muted">{t("reg.draftSaved")}</p>}
        </header>

        {notice && <Alert kind={notice.kind}>{notice.text}</Alert>}

        {duplicates && (
          <Alert kind="pending" title={t("reg.dup.title")}>
            <p>{t("reg.dup.body")}</p>
            <ul className="mt-3 space-y-2">
              {duplicates.map((p) => {
                const usable = facilities.some((f) => f.facility_id === p.registering_facility_id);
                return (
                  <li key={p.id} className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-line bg-surface p-2 text-ink">
                    <span>
                      <span className="font-medium">{p.full_name}</span>
                      <span className="text-sm text-muted">
                        {" · "}
                        {facilityName(p.registering_facility_id)}
                        {p.phone ? ` · ${p.phone}` : ""}
                      </span>
                    </span>
                    {usable ? (
                      <Button type="button" size="sm" variant="secondary" onClick={() => useExisting(p)}>
                        {t("reg.dup.useThis")}
                      </Button>
                    ) : (
                      <span className="text-sm text-muted">{t("reg.dup.otherFacility")}</span>
                    )}
                  </li>
                );
              })}
            </ul>
            <Button
              type="button"
              className="mt-3"
              onClick={() => {
                const q = duplicateQuery(form);
                setDupCleared(q ? JSON.stringify(q) : null);
                setDuplicates(null);
                goTo(2);
              }}
            >
              {t("reg.dup.notHer")}
            </Button>
          </Alert>
        )}

        {!duplicates && (
          <form
            noValidate
            onSubmit={(e) => {
              e.preventDefault();
              if (step === REVIEW) submit.mutate();
              else if (step === STEP_COUNT) openReview();
              else next();
            }}
            className="space-y-8"
          >
            {step === 1 && (
              <StepIdentity
                kit={kit}
                onClearExisting={() => {
                  setDupCleared(null);
                  setForm((prev) => ({ ...prev, existing_person: null }));
                }}
              />
            )}
            {step === 2 && <StepPregnancy kit={kit} />}
            {step === 3 && <StepObstetric kit={kit} />}
            {step === 4 && <StepMedical kit={kit} />}
            {step === 5 && <StepAssessment kit={kit} />}
            {step === 6 && (
              <StepAssignment kit={kit} facilities={facilities} people={workload.data?.people ?? []} facilityLocked={!!form.existing_person} />
            )}
            {step === REVIEW && (
              <ReviewPanel sections={buildReview(form, ctx, t, { facilityName, staffName })} t={t} onEdit={(s) => goTo(s)} />
            )}

            {submitError && <Alert kind="problem">{submitError}</Alert>}
            {dupCheck.isPending && <Alert kind="info">{t("reg.dup.checking")}</Alert>}

            <div className="flex flex-col-reverse gap-2 border-t border-line pt-5 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex flex-wrap gap-2">
                {step > 1 && (
                  <Button type="button" variant="secondary" onClick={() => goTo(step === REVIEW ? STEP_COUNT : step - 1)}>
                    {t("reg.previous")}
                  </Button>
                )}
                <Button type="button" variant="ghost" disabled={saveDraft.isPending || !form.facility_id} onClick={() => saveDraft.mutate()}>
                  <Save aria-hidden className="size-4" />
                  {saveDraft.isPending ? t("reg.savingDraft") : t("reg.saveDraft")}
                </Button>
                {draft && (
                  <Button
                    type="button"
                    variant="ghost"
                    disabled={discard.isPending}
                    onClick={() => {
                      if (window.confirm(t("reg.discardConfirm"))) discard.mutate(draft.id);
                    }}
                  >
                    <Trash2 aria-hidden className="size-4" />
                    {t("reg.discardDraft")}
                  </Button>
                )}
              </div>
              <Button type="submit" disabled={submit.isPending || dupCheck.isPending}>
                {step === REVIEW ? (submit.isPending ? t("reg.submitting") : t("reg.submit")) : step === STEP_COUNT ? t("reg.toReview") : t("reg.continue")}
              </Button>
            </div>
          </form>
        )}
      </Card>
    </div>
  );
}


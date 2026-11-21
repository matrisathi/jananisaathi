import { Pencil } from "lucide-react";
import type { ReviewSection } from "../../lib/registrationReview";
import type { TFunction } from "i18next";
import { Button } from "../ui/button";
import { StatusBadge, type StatusKind } from "../ui/status";

const PROVENANCE_KIND: Record<string, StatusKind> = { reported: "neutral", staff: "confirmed", awaiting: "pending" };

export function ReviewPanel({ sections, t, onEdit }: { sections: ReviewSection[]; t: TFunction; onEdit: (step: number) => void }) {
  return (
    <div className="space-y-4">
      {sections.map((s) => (
        <section key={s.step} aria-labelledby={`review-${s.step}`} className="rounded-lg border border-line bg-surface p-4 shadow-card">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="space-y-2">
              <h3 id={`review-${s.step}`} className="font-semibold text-ink">
                {s.step}. {s.title}
              </h3>
              {s.provenance.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {s.provenance.map((p) => (
                    <StatusBadge key={p} kind={PROVENANCE_KIND[p]}>
                      {t(`reg.review.provenance.${p}`)}
                    </StatusBadge>
                  ))}
                </div>
              )}
            </div>
            <Button type="button" variant="secondary" size="sm" onClick={() => onEdit(s.step)}>
              <Pencil aria-hidden className="size-4" />
              {t("reg.edit")}
            </Button>
          </div>
          {s.note && <p className="mt-3 text-sm text-muted">{s.note}</p>}
          {s.rows.length > 0 && (
            <dl className="mt-3 grid grid-cols-1 gap-x-6 gap-y-2 text-sm sm:grid-cols-[minmax(10rem,14rem)_1fr]">
              {s.rows.map((r) => (
                <div key={r.label} className="contents">
                  <dt className="text-muted">{r.label}</dt>
                  <dd className={r.value === null ? "italic text-muted" : "text-ink"}>
                    {r.value ?? t("reg.notRecorded")}
                    {r.value !== null && r.provenance === "awaiting" && (
                      <span className="ml-2 align-middle">
                        <StatusBadge kind="pending">{t("reg.review.provenance.awaiting")}</StatusBadge>
                      </span>
                    )}
                  </dd>
                </div>
              ))}
            </dl>
          )}
        </section>
      ))}
    </div>
  );
}

// Pregnancy-dating arithmetic, mirroring apps/api/app/domain/dating_math.py.
//
// Standard conventions, used only to show a PROVISIONAL estimate until a
// clinician confirms or corrects the dating:
// - EDD = LMP + 280 days.
// - Gestational age on a date = days since the LMP (or 280 days before the
//   EDD), shown as completed weeks + days.
// - Trimester: 1st up to 13w6d, 2nd 14w0d to 27w6d, 3rd from 28w0d.
//
// Nothing here flags, scores or interprets anything. An implausible result
// (before the LMP, or beyond 44 weeks) is returned as null rather than shown.
// Dates are ISO "YYYY-MM-DD" strings and the arithmetic is done in UTC, so a
// time zone can never shift a day.

export const PREGNANCY_DAYS = 280;
export const MAX_PLAUSIBLE_DAYS = 44 * 7;
const DAY_MS = 86_400_000;

function toUtc(iso: string): number | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso);
  if (!m) return null;
  const [y, mo, d] = [Number(m[1]), Number(m[2]), Number(m[3])];
  const ms = Date.UTC(y, mo - 1, d);
  const check = new Date(ms);
  if (check.getUTCFullYear() !== y || check.getUTCMonth() !== mo - 1 || check.getUTCDate() !== d) return null;
  return ms;
}

function fromUtc(ms: number): string {
  return new Date(ms).toISOString().slice(0, 10);
}

/** `iso` plus `days` (may be negative), or null for an invalid date. */
export function addDays(iso: string, days: number): string | null {
  const ms = toUtc(iso);
  return ms === null ? null : fromUtc(ms + days * DAY_MS);
}

/** Whole days from `from` to `to` (negative when `to` is earlier). */
export function daysBetween(from: string, to: string): number | null {
  const a = toUtc(from);
  const b = toUtc(to);
  return a === null || b === null ? null : Math.round((b - a) / DAY_MS);
}

export function eddFromLmp(lmp: string): string | null {
  return addDays(lmp, PREGNANCY_DAYS);
}

export type Trimester = 1 | 2 | 3;

export function trimesterFor(totalDays: number): Trimester {
  if (totalDays < 14 * 7) return 1;
  if (totalDays < 28 * 7) return 2;
  return 3;
}

export interface GestationalAge {
  weeks: number;
  days: number;
  totalDays: number;
  trimester: Trimester;
  basis: "LMP" | "EDD";
}

/** From the LMP if known, else from the EDD. Null when neither is known or
 * the result is outside 0..44 weeks. */
export function gestationalAge(on: string, lmp?: string | null, edd?: string | null): GestationalAge | null {
  let start: string | null = null;
  let basis: GestationalAge["basis"] = "LMP";
  if (lmp) {
    start = lmp;
  } else if (edd) {
    start = addDays(edd, -PREGNANCY_DAYS);
    basis = "EDD";
  }
  if (!start) return null;
  const total = daysBetween(start, on);
  if (total === null || total < 0 || total > MAX_PLAUSIBLE_DAYS) return null;
  return { weeks: Math.floor(total / 7), days: total % 7, totalDays: total, trimester: trimesterFor(total), basis };
}

/** True when an LMP is more than 44 weeks before `today` (the server refuses it). */
export function lmpTooOld(lmp: string, today: string): boolean {
  const d = daysBetween(lmp, today);
  return d !== null && d > MAX_PLAUSIBLE_DAYS;
}

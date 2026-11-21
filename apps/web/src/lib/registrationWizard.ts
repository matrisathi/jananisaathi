// Pure helpers for the registration wizard page (kept here so they are unit-tested).
import { ApiError } from "../api/client";
import { normalisePhone, type RegistrationForm } from "./registrationForm";

/** Episode id from a 409 "she already has an active pregnancy" answer. */
export function activeEpisodeFromConflict(err: unknown): string | null {
  if (!(err instanceof ApiError) || err.status !== 409) return null;
  const d = err.detail as { episode_id?: unknown; existing_episode_id?: unknown } | null;
  const id = d?.episode_id ?? d?.existing_episode_id;
  return typeof id === "string" ? id : null;
}

/** Who to look for before creating a new mother: valid phone and/or name. */
export function duplicateQuery(form: RegistrationForm): { phone?: string; full_name?: string } | null {
  if (form.existing_person) return null;
  let phone: string | null = null;
  try {
    phone = normalisePhone(form.identity.phone);
  } catch {
    phone = null;
  }
  const name = form.identity.full_name.trim();
  if (!phone && name.length < 2) return null;
  return { ...(phone ? { phone } : {}), ...(name.length >= 2 ? { full_name: name } : {}) };
}

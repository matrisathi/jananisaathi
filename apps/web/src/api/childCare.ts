// --- SG5 part 1: child care, guardians, content, offline sync -----------------------------
import { post, request } from "./client";

export type DoseOutcome = "ADMINISTERED" | "REPORTED" | "UNKNOWN";
export type DoseEvidence = "MCP_CARD" | "OFFICIAL_RECORD" | "FAMILY_VERBAL" | "NONE";
export type MeasurementKind = "WEIGHT" | "LENGTH_HEIGHT" | "HEAD_CIRCUMFERENCE" | "MUAC" | "OTHER";
export type MeasurementSource = "MEASURED_HERE" | "ANGANWADI" | "OUTSIDE_RECORD" | "FAMILY_REPORT";
export type MilestoneObservation = "REPORTED_SEEN" | "REPORTED_NOT_YET" | "UNKNOWN";
export type GuardianRelationship = "MOTHER" | "FATHER" | "GRANDPARENT" | "OTHER_RELATIVE" | "LEGAL_GUARDIAN" | "OTHER";
export type GuardianEvidence = "KNOWN_IN_PERSON" | "ID_DOCUMENT" | "MCP_CARD" | "OFFICIAL_ORDER" | "OTHER";
export type GuardianScope = "NEXT_STEP" | "REMINDERS" | "CHILD_RECORD";

export const MEASUREMENT_UNITS: Record<MeasurementKind, string[]> = {
  WEIGHT: ["kg", "g"],
  LENGTH_HEIGHT: ["cm", "mm"],
  HEAD_CIRCUMFERENCE: ["cm", "mm"],
  MUAC: ["cm", "mm"],
  OTHER: ["kg", "g", "cm", "mm", "count"],
};

export interface ChildPlan {
  id: string;
  version_no: number;
  status: string;
  schedule_reference: string;
  note: string | null;
  approved_by_name: string | null;
  approved_at: string;
}

export interface Dose {
  id: string;
  vaccine: string;
  dose_label: string;
  planned_on: string | null;
  status: "PLANNED" | "ADMINISTERED" | "REPORTED" | "UNKNOWN" | "CANCELLED";
  given_on: string | null;
  given_on_precision: string;
  source: string;
  provider_name: string | null;
  evidence: DoseEvidence;
  verification: "UNVERIFIED" | "VERIFIED" | "NOT_APPLICABLE";
  verified_by_name: string | null;
  verified_at: string | null;
  recorded_by_name: string | null;
  plan_version: number | null;
  version: number;
}

export interface Measurement {
  id: string;
  kind: MeasurementKind;
  other_name: string | null;
  value: string;
  unit: string;
  measured_on: string;
  source: MeasurementSource;
  recorded_by_name: string | null;
  recorded_at: string;
  superseded_at: string | null;
  correction_reason: string | null;
  interpretation: "NONE";
}

export interface Milestone {
  id: string;
  milestone: string;
  observation: MilestoneObservation;
  reported_on: string;
  source: MeasurementSource;
  note: string | null;
  recorded_by_name: string | null;
  recorded_at: string;
}

export interface ChildReferral {
  id: string;
  destination_name: string;
  clinician_instruction: string | null;
  referred_by_name: string | null;
  owner_name: string | null;
  status: "SENT" | "CONTACTED" | "ATTENDED" | "ADVICE_RECEIVED" | "CLOSED";
  closure_reason: string | null;
  created_at: string;
  version: number;
}

export interface ChildCare {
  child_id: string;
  plan: ChildPlan | null;
  plan_history: ChildPlan[];
  doses: Dose[];
  measurements: Measurement[];
  milestones: Milestone[];
  referrals: ChildReferral[];
  can_approve_plan: boolean;
  can_verify_doses: boolean;
  can_refer: boolean;
}

export interface GuardianLink {
  id: string;
  guardian_person_id: string;
  guardian_name: string;
  relationship: GuardianRelationship;
  status: "UNVERIFIED" | "VERIFIED" | "REVOKED";
  scopes: GuardianScope[];
  evidence: GuardianEvidence | null;
  verified_by_name: string | null;
  verified_at: string | null;
  expires_at: string | null;
  revoked_at: string | null;
  revoke_reason: string | null;
  version: number;
}

export interface ContentVersion {
  id: string;
  organization_id: string;
  topic: string;
  stage: string;
  language: string;
  version_label: string;
  body_text: string;
  audio_reference: string | null;
  audio_language: string | null;
  source: string;
  status: "DRAFT" | "APPROVED" | "PUBLISHED" | "SUPERSEDED" | "WITHDRAWN";
  created_by_name: string | null;
  language_reviewed_by_name: string | null;
  approved_by_name: string | null;
  approved_at: string | null;
  published_at: string | null;
  withdrawn_at: string | null;
  withdraw_reason: string | null;
  review_due_on: string | null;
  expires_on: string | null;
  version: number;
}

export interface VisitDraftBody {
  operation_id: string;
  contact_id: string;
  base_version: number;
  completed_on: string;
  completion_source: "IN_PERSON" | "PHONE" | "FAMILY_REPORT" | "OTHER";
  outcome_note: string | null;
  measurements: { kind: MeasurementKind; value: string; unit: string; other_name?: string | null }[];
  drafted_at: string;
}

export interface SyncResult {
  operation_id: string;
  result: "APPLIED" | "CONFLICT" | "REJECTED";
  reason: string | null;
  contact_id: string;
  contact_version: number | null;
  conflict_id: string | null;
  replayed: boolean;
}

export interface SyncConflict {
  id: string;
  operation_id: string;
  contact_id: string;
  contact_label: string;
  subject_name: string;
  drafted_by_name: string | null;
  draft: { completed_on: string; completion_source: string; outcome_note: string | null; measurements: { kind: string; value: string; unit: string }[] };
  base_version: number;
  server_version: number;
  current_status: string;
  reason: string;
  status: string;
  created_at: string;
  version: number;
}

export const childCareApi = {
  care: (childId: string) => request<ChildCare>(`/children/${childId}/care`),
  approvePlan: (childId: string, body: { schedule_reference: string; note: string | null; doses: { vaccine: string; dose_label: string; planned_on: string | null }[] }) =>
    post<ChildCare>(`/children/${childId}/plan`, body),
  recordDose: (
    childId: string,
    body: { vaccine: string; dose_label: string; outcome: DoseOutcome; given_on: string | null; given_on_precision: string; provider_name: string | null; evidence: DoseEvidence },
    idempotencyKey: string,
  ) => request<Dose>(`/children/${childId}/doses`, { method: "POST", body: JSON.stringify(body), idempotencyKey }),
  verifyDose: (id: string, expectedVersion: number, evidence: DoseEvidence) => post<Dose>(`/doses/${id}/verify`, { expected_version: expectedVersion, evidence }),
  doseInError: (id: string, expectedVersion: number) => post<Dose>(`/doses/${id}/entered-in-error`, { expected_version: expectedVersion }),
  recordMeasurement: (childId: string, body: { kind: MeasurementKind; other_name: string | null; value: string; unit: string; measured_on: string; source: MeasurementSource }) =>
    post<Measurement>(`/children/${childId}/measurements`, body),
  recordMilestone: (childId: string, body: { milestone: string; observation: MilestoneObservation; reported_on: string; source: MeasurementSource; note: string | null }) =>
    post<Milestone>(`/children/${childId}/milestones`, body),
  refer: (childId: string, body: { destination_name: string; clinician_instruction: string | null; owner_staff_user_id: string }, idempotencyKey: string) =>
    request<ChildReferral>(`/children/${childId}/referrals`, { method: "POST", body: JSON.stringify(body), idempotencyKey }),
  referralStep: (id: string, expectedVersion: number, to: string, closureReason: string | null) =>
    post<ChildReferral>(`/child-referrals/${id}/step`, { expected_version: expectedVersion, to, closure_reason: closureReason }),
  guardians: (childId: string) => request<GuardianLink[]>(`/children/${childId}/guardians`),
  addGuardian: (childId: string, body: { full_name: string; relationship: GuardianRelationship; scopes: GuardianScope[] }) =>
    post<GuardianLink>(`/children/${childId}/guardians`, body),
  verifyGuardian: (id: string, expectedVersion: number, evidence: GuardianEvidence) =>
    post<GuardianLink>(`/guardian-links/${id}/verify`, { expected_version: expectedVersion, evidence, valid_days: 365 }),
  revokeGuardian: (id: string, expectedVersion: number, reason: string) => post<GuardianLink>(`/guardian-links/${id}/revoke`, { expected_version: expectedVersion, reason }),
  checkGuardian: (id: string, scope: GuardianScope) => request<{ allowed: boolean; reason: string }>(`/guardian-links/${id}/check?scope=${scope}`),
  closeEpisode: (episodeId: string, reason: string) =>
    post<{ status: string; open_maternal_tasks: number; children_unaffected: number }>(`/pregnancy-episodes/${episodeId}/close`, { reason }),
  content: (facilityId: string) => request<ContentVersion[]>(`/content-versions?facility_id=${encodeURIComponent(facilityId)}`),
  createContent: (body: {
    facility_id: string;
    topic: string;
    stage: string;
    language: string;
    version_label: string;
    body_text: string;
    audio_reference: string | null;
    audio_language: string | null;
    source: string;
    expires_on: string | null;
  }) => post<ContentVersion>("/content-versions", body),
  contentAction: (id: string, action: "language-review" | "approve" | "publish" | "withdraw", expectedVersion: number, withdrawReason?: string) =>
    post<ContentVersion>(`/content-versions/${id}/${action}`, { expected_version: expectedVersion, withdraw_reason: withdrawReason ?? null }),
  syncDraft: (body: VisitDraftBody) => post<SyncResult>("/sync/visit-drafts", body),
  conflicts: (facilityId: string) => request<SyncConflict[]>(`/sync/conflicts?facility_id=${encodeURIComponent(facilityId)}`),
  resolveConflict: (id: string, expectedVersion: number, action: "APPLY_TO_CURRENT" | "DISCARD") =>
    post<SyncConflict>(`/sync/conflicts/${id}/resolve`, { expected_version: expectedVersion, action }),
};

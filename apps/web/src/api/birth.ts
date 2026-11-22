// --- SG4: birth, children, discharge, loss pause, transfer, follow-up ---------------------
// The server checks facility membership and role on every call; the
// `can_*` flags it returns are for hiding buttons only.

import { post, put, request } from "./client";

export type DatePrecision = "EXACT" | "APPROXIMATE" | "UNKNOWN";
export type InfoSource = "FACILITY_RECORD" | "STAFF_OBSERVED" | "MCP_CARD" | "FAMILY_REPORT" | "OTHER_RECORD" | "UNKNOWN";
export type BirthPlace = "THIS_FACILITY" | "OTHER_FACILITY" | "HOME" | "IN_TRANSIT" | "OTHER" | "UNKNOWN";
export type BabyOutcome = "LIVE_BIRTH" | "STILLBIRTH" | "UNKNOWN";
export type LossKind = "MISCARRIAGE" | "TERMINATION" | "STILLBIRTH" | "NEONATAL_DEATH" | "UNKNOWN";
export type LossReportSource = "FAMILY" | "STAFF" | "FACILITY_RECORD" | "OTHER";
export type FollowUpContactType = "HOME_VISIT" | "CLINIC_VISIT" | "PHONE" | "ASSISTED";
export type CompletionSource = "IN_PERSON" | "PHONE" | "FAMILY_REPORT" | "OTHER";
export type ConcernCategory = "RECOVERY" | "FEEDING" | "WELLBEING" | "SAFETY" | "OTHER";
export type SafeContact = "CALL_THIS_NUMBER" | "IN_PERSON_ONLY" | "NO_PHONE_CONTACT" | "ASK_AT_NEXT_VISIT";

export const DATE_PRECISIONS: DatePrecision[] = ["EXACT", "APPROXIMATE", "UNKNOWN"];
export const INFO_SOURCES: InfoSource[] = ["FACILITY_RECORD", "STAFF_OBSERVED", "MCP_CARD", "FAMILY_REPORT", "OTHER_RECORD", "UNKNOWN"];
export const BIRTH_PLACES: BirthPlace[] = ["THIS_FACILITY", "OTHER_FACILITY", "HOME", "IN_TRANSIT", "OTHER", "UNKNOWN"];
export const LOSS_KINDS: LossKind[] = ["MISCARRIAGE", "TERMINATION", "STILLBIRTH", "NEONATAL_DEATH", "UNKNOWN"];
export const LOSS_SOURCES: LossReportSource[] = ["FAMILY", "STAFF", "FACILITY_RECORD", "OTHER"];
export const CONTACT_TYPES: FollowUpContactType[] = ["HOME_VISIT", "CLINIC_VISIT", "PHONE", "ASSISTED"];
export const COMPLETION_SOURCES: CompletionSource[] = ["IN_PERSON", "PHONE", "FAMILY_REPORT", "OTHER"];
export const CONCERN_CATEGORIES: ConcernCategory[] = ["RECOVERY", "FEEDING", "WELLBEING", "SAFETY", "OTHER"];
export const SAFE_CONTACTS: SafeContact[] = ["CALL_THIS_NUMBER", "IN_PERSON_ONLY", "NO_PHONE_CONTACT", "ASK_AT_NEXT_VISIT"];

export interface ChildSummary {
  id: string;
  person_id: string;
  full_name: string;
  birth_order: number | null;
  birth_date: string | null;
  birth_date_precision: DatePrecision;
  birth_time: string | null;
  facility_id: string;
  facility_name: string;
  episode_id: string | null;
  mother_person_id: string | null;
  mother_name: string | null;
  version: number;
}

export interface BirthEvent {
  id: string;
  occurred_on: string | null;
  date_precision: DatePrecision;
  occurred_time: string | null;
  place: BirthPlace;
  source: InfoSource;
  baby_count: number;
  facility_summary: string | null;
  recorded_by_name: string | null;
  recorded_at: string;
  superseded_at: string | null;
  correction_reason: string | null;
  version: number;
}

export interface Birth {
  episode_id: string;
  current: BirthEvent | null;
  history: BirthEvent[];
  babies: { baby_order: number; outcome: BabyOutcome; child: ChildSummary | null }[];
}

export interface DischargeRecord {
  id: string;
  subject: "MOTHER" | "CHILD";
  discharged_on: string;
  approved_by_name: string | null;
  responsible_clinician_name: string | null;
  instructions: string | null;
  instructions_version: string | null;
  summary: string | null;
  outstanding_results: string | null;
  teaching_acknowledged: "YES" | "NO" | "UNKNOWN";
  follow_up_note: string | null;
  recorded_at: string;
  superseded_at: string | null;
  correction_reason: string | null;
  version: number;
}

export interface ReadmissionRecord {
  id: string;
  kind: "READMISSION" | "SPECIAL_CARE";
  admitted_on: string | null;
  date_precision: DatePrecision;
  care_facility_name: string | null;
  source: InfoSource;
  summary: string | null;
  recorded_by_name: string | null;
  recorded_at: string;
}

export interface MessagePause {
  id: string;
  subject_kind: "PREGNANCY" | "CHILD";
  active: boolean;
  paused_count: number;
  in_flight_count: number;
  created_at: string;
  lifted_at: string | null;
  lift_reason: string | null;
  version: number;
}

export interface LossReport {
  id: string;
  subject: "PREGNANCY" | "CHILD";
  reported_kind: LossKind;
  report_source: LossReportSource;
  reported_by_name: string | null;
  reported_at: string;
  status: "REPORTED" | "CONFIRMED" | "NOT_CONFIRMED";
  confirmed_kind: LossKind | null;
  confirmation_source: InfoSource | null;
  confirmed_by_name: string | null;
  confirmed_at: string | null;
  pause: MessagePause | null;
  version: number;
}

export interface Transfer {
  id: string;
  subject: "MOTHER" | "CHILD";
  episode_id: string | null;
  child_id: string | null;
  subject_name: string;
  from_facility_name: string;
  to_facility_id: string;
  to_facility_name: string;
  receiving_owner_staff_user_id: string;
  receiving_owner_name: string | null;
  status: "REQUESTED" | "ACCEPTED" | "DECLINED" | "CANCELLED";
  requested_by_name: string | null;
  requested_at: string;
  moved_on: string | null;
  moved_on_source: InfoSource;
  handover_note: string | null;
  responded_by_name: string | null;
  responded_at: string | null;
  decline_reason: string | null;
  open_task_count: number;
  moved_task_count: number | null;
  moved_contact_count: number | null;
  version: number;
}

export interface TransferDestination {
  facility_id: string;
  facility_name: string;
  staff: { staff_user_id: string; full_name: string; role: string }[];
}

export interface FollowUpContact {
  id: string;
  subject: "MOTHER" | "CHILD";
  episode_id: string | null;
  child_id: string | null;
  subject_name: string;
  facility_id: string;
  label: string;
  contact_type: FollowUpContactType;
  planned_on: string;
  owner_staff_user_id: string;
  owner_name: string | null;
  backup_staff_user_id: string | null;
  backup_name: string | null;
  status: "PLANNED" | "COMPLETED" | "MISSED" | "CANCELLED";
  overdue: boolean;
  completed_on: string | null;
  completion_source: CompletionSource | null;
  outcome_note: string | null;
  status_reason: string | null;
  follow_up_task_id: string | null;
  version: number;
}

export interface ChildDetail {
  child: ChildSummary;
  birth_outcome: BabyOutcome | null;
  siblings: ChildSummary[];
  discharges: DischargeRecord[];
  readmissions: ReadmissionRecord[];
  losses: LossReport[];
  active_pause: MessagePause | null;
  transfers: Transfer[];
  contacts: FollowUpContact[];
  can_record_discharge: boolean;
  can_confirm_outcome: boolean;
  can_transfer: boolean;
}

export interface MotherEvents {
  episode_id: string;
  discharges: DischargeRecord[];
  readmissions: ReadmissionRecord[];
  losses: LossReport[];
  active_pause: MessagePause | null;
  transfers: Transfer[];
  contacts: FollowUpContact[];
  children: ChildSummary[];
  can_record_birth: boolean;
  can_record_discharge: boolean;
  can_confirm_outcome: boolean;
  can_transfer: boolean;
  can_record_family_planning: boolean;
}

export interface PrivateConcern {
  id: string;
  category: ConcernCategory;
  text: string | null;
  safe_contact: SafeContact;
  owner_name: string | null;
  status: "OPEN" | "CLOSED";
  outcome: string | null;
  recorded_by_name: string | null;
  recorded_at: string;
  closed_at: string | null;
  version: number;
}

export interface FamilyPlanningNote {
  id: string;
  discussed_on: string | null;
  note: string;
  recorded_by_name: string | null;
  recorded_at: string;
}

/** The mother (her pregnancy record) or one child. */
export type SubjectRef = { kind: "mother"; episodeId: string } | { kind: "child"; childId: string };

export const subjectPath = (s: SubjectRef) => (s.kind === "mother" ? `/pregnancy-episodes/${s.episodeId}` : `/children/${s.childId}`);

export interface DischargeInput {
  discharged_on: string;
  responsible_clinician_staff_user_id?: string | null;
  instructions?: string | null;
  instructions_version?: string | null;
  summary?: string | null;
  outstanding_results?: string | null;
  teaching_acknowledged: "YES" | "NO" | "UNKNOWN";
  follow_up_note?: string | null;
}

export interface ContactInput {
  label: string;
  contact_type: FollowUpContactType;
  planned_on: string;
  owner_staff_user_id: string;
  backup_staff_user_id?: string | null;
}

export interface BirthInput {
  occurred_on: string | null;
  date_precision: DatePrecision;
  occurred_time: string | null;
  place: BirthPlace;
  source: InfoSource;
  facility_summary: string | null;
  babies: { outcome: BabyOutcome; full_name: string | null }[];
}

export const birthApi = {
  birth: (episodeId: string) => request<Birth>(`/pregnancy-episodes/${episodeId}/birth`),
  recordBirth: (episodeId: string, body: BirthInput, idempotencyKey: string) =>
    request<Birth>(`/pregnancy-episodes/${episodeId}/birth`, { method: "POST", body: JSON.stringify(body), idempotencyKey }),
  mother: (episodeId: string) => request<MotherEvents>(`/pregnancy-episodes/${episodeId}/postpartum`),
  child: (childId: string) => request<ChildDetail>(`/children/${childId}`),
  children: (facilityId: string, q: string) =>
    request<ChildSummary[]>(`/children?facility_id=${encodeURIComponent(facilityId)}${q ? `&q=${encodeURIComponent(q)}` : ""}`),
  createChild: (body: {
    facility_id: string;
    full_name: string;
    birth_date: string | null;
    birth_date_precision: DatePrecision;
    source: InfoSource;
    mother_person_id?: string | null;
  }) => post<ChildSummary>("/children", body),
  updateChild: (
    childId: string,
    body: { expected_version: number; full_name: string; birth_date: string | null; birth_date_precision: DatePrecision; birth_time: string | null; source: InfoSource },
  ) => put<ChildSummary>(`/children/${childId}`, body),
  discharge: (s: SubjectRef, body: DischargeInput) => post<DischargeRecord>(`${subjectPath(s)}/discharges`, body),
  readmit: (
    s: SubjectRef,
    body: { kind: "READMISSION" | "SPECIAL_CARE"; admitted_on: string | null; date_precision: DatePrecision; care_facility_name: string | null; source: InfoSource; summary: string | null },
  ) => post<ReadmissionRecord>(`${subjectPath(s)}/readmissions`, body),
  reportLoss: (s: SubjectRef, body: { reported_kind: LossKind; report_source: LossReportSource }) => post<LossReport>(`${subjectPath(s)}/loss-reports`, body),
  confirmLoss: (reportId: string, body: { expected_version: number; confirmed: boolean; confirmed_kind: LossKind | null; confirmation_source: InfoSource | null }) =>
    post<LossReport>(`/loss-reports/${reportId}/confirm`, body),
  liftPause: (pauseId: string, expectedVersion: number, reason: string) =>
    post<MessagePause>(`/message-pauses/${pauseId}/lift`, { expected_version: expectedVersion, reason }),
  destinations: (fromFacilityId: string) => request<TransferDestination[]>(`/transfer-destinations?from_facility_id=${encodeURIComponent(fromFacilityId)}`),
  requestTransfer: (
    s: SubjectRef,
    body: { to_facility_id: string; receiving_owner_staff_user_id: string; moved_on: string | null; moved_on_source: InfoSource; handover_note: string | null },
  ) => post<Transfer>(`${subjectPath(s)}/transfers`, body),
  incoming: () => request<Transfer[]>("/transfers/incoming"),
  respondTransfer: (id: string, action: "accept" | "decline" | "cancel", expectedVersion: number, declineReason?: string) =>
    post<Transfer>(`/transfers/${id}/${action}`, { expected_version: expectedVersion, decline_reason: declineReason ?? null }),
  createContact: (s: SubjectRef, body: ContactInput, idempotencyKey: string) =>
    request<FollowUpContact>(`${subjectPath(s)}/follow-up-contacts`, { method: "POST", body: JSON.stringify(body), idempotencyKey }),
  myContacts: () => request<FollowUpContact[]>("/follow-up-contacts"),
  completeContact: (id: string, body: { expected_version: number; completed_on: string; completion_source: CompletionSource; outcome_note: string | null }) =>
    post<FollowUpContact>(`/follow-up-contacts/${id}/complete`, body),
  missContact: (id: string, expectedVersion: number) => post<FollowUpContact>(`/follow-up-contacts/${id}/missed`, { expected_version: expectedVersion }),
  cancelContact: (id: string, expectedVersion: number, reason: string) =>
    post<FollowUpContact>(`/follow-up-contacts/${id}/cancel`, { expected_version: expectedVersion, reason }),
  contactReminder: (id: string) => post<{ message_id: string; status: string }>(`/follow-up-contacts/${id}/reminders`, {}),
  concerns: (episodeId: string) => request<{ concerns: PrivateConcern[]; hidden_count: number }>(`/pregnancy-episodes/${episodeId}/concerns`),
  recordConcern: (episodeId: string, body: { category: ConcernCategory; text: string | null; safe_contact: SafeContact; owner_staff_user_id: string }) =>
    post<PrivateConcern>(`/pregnancy-episodes/${episodeId}/concerns`, body),
  closeConcern: (id: string, expectedVersion: number, outcome: string) => post<PrivateConcern>(`/concerns/${id}/close`, { expected_version: expectedVersion, outcome }),
  fpNotes: (episodeId: string) => request<FamilyPlanningNote[]>(`/pregnancy-episodes/${episodeId}/family-planning-notes`),
  recordFpNote: (episodeId: string, body: { discussed_on: string | null; note: string }) =>
    post<FamilyPlanningNote>(`/pregnancy-episodes/${episodeId}/family-planning-notes`, body),
};

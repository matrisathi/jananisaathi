"""SG4 request/response shapes. Free text is length-limited; nothing here is
interpreted. Unknown stays unknown: a date is either given with a precision or
left empty with precision UNKNOWN."""

from datetime import date, datetime, time
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.models.birth import (
    AdmissionKind,
    Answer,
    BabyOutcome,
    BirthPlace,
    CompletionSource,
    ConcernCategory,
    DatePrecision,
    FollowUpContactType,
    InfoSource,
    LossKind,
    LossReportSource,
    SafeContact,
)


def _strip(v: object) -> object:
    if isinstance(v, str):
        v = v.strip()
        return v or None
    return v


class _Clean(BaseModel):
    @field_validator("*", mode="before")
    @classmethod
    def _s(cls, v: object) -> object:
        return _strip(v)


def _check_date(value: date | None, precision: DatePrecision, at: time | None, label: str) -> None:
    if (precision is DatePrecision.UNKNOWN) != (value is None):
        raise ValueError(f"{label}: give a date with its precision, or leave both unknown")
    if at is not None and precision is not DatePrecision.EXACT:
        raise ValueError(f"{label}: a time needs an exact date")
    if value is not None and value > date.today():
        raise ValueError(f"{label} cannot be in the future")


# --- birth ---------------------------------------------------------------------------------


class BabyIn(_Clean):
    outcome: BabyOutcome
    # A live-born baby gets its own person record; the name may be a
    # placeholder such as "Baby A of ..." until the family names the child.
    full_name: str | None = Field(default=None, max_length=200)

    @model_validator(mode="after")
    def _named(self) -> "BabyIn":
        if self.outcome is BabyOutcome.LIVE_BIRTH and not self.full_name:
            raise ValueError("a live-born baby needs a name or placeholder name")
        if self.outcome is not BabyOutcome.LIVE_BIRTH and self.full_name:
            raise ValueError("only a live-born baby gets a child record")
        return self


class BirthIn(_Clean):
    occurred_on: date | None = None
    date_precision: DatePrecision
    occurred_time: time | None = None
    place: BirthPlace
    source: InfoSource
    facility_summary: str | None = Field(default=None, max_length=2000)
    babies: list[BabyIn] = Field(min_length=1, max_length=6)

    @model_validator(mode="after")
    def _rules(self) -> "BirthIn":
        _check_date(self.occurred_on, self.date_precision, self.occurred_time, "birth date")
        return self


class BirthCorrectIn(_Clean):
    expected_version: int
    occurred_on: date | None = None
    date_precision: DatePrecision
    occurred_time: time | None = None
    place: BirthPlace
    source: InfoSource
    facility_summary: str | None = Field(default=None, max_length=2000)
    correction_reason: str = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def _rules(self) -> "BirthCorrectIn":
        _check_date(self.occurred_on, self.date_precision, self.occurred_time, "birth date")
        return self


class ChildSummary(BaseModel):
    id: str
    person_id: str
    full_name: str
    birth_order: int | None
    birth_date: date | None
    birth_date_precision: str
    birth_time: time | None
    facility_id: str
    facility_name: str
    episode_id: str | None
    mother_person_id: str | None
    mother_name: str | None
    version: int


class BabyOut(BaseModel):
    baby_order: int
    outcome: str
    child: ChildSummary | None


class BirthEventOut(BaseModel):
    id: str
    occurred_on: date | None
    date_precision: str
    occurred_time: time | None
    place: str
    source: str
    baby_count: int
    facility_summary: str | None
    recorded_by_name: str | None
    recorded_at: datetime
    superseded_at: datetime | None
    correction_reason: str | None
    version: int


class BirthOut(BaseModel):
    episode_id: str
    current: BirthEventOut | None
    history: list[BirthEventOut]
    babies: list[BabyOut]


# --- children ------------------------------------------------------------------------------


class ChildIn(_Clean):
    """An existing child with incomplete history (F022, AT29)."""

    facility_id: str
    full_name: str = Field(min_length=1, max_length=200)
    birth_date: date | None = None
    birth_date_precision: DatePrecision
    source: InfoSource
    mother_person_id: str | None = None
    episode_id: str | None = None

    @model_validator(mode="after")
    def _rules(self) -> "ChildIn":
        _check_date(self.birth_date, self.birth_date_precision, None, "birth date")
        return self


class ChildUpdateIn(_Clean):
    expected_version: int
    full_name: str = Field(min_length=1, max_length=200)
    birth_date: date | None = None
    birth_date_precision: DatePrecision
    birth_time: time | None = None
    source: InfoSource

    @model_validator(mode="after")
    def _rules(self) -> "ChildUpdateIn":
        _check_date(self.birth_date, self.birth_date_precision, self.birth_time, "birth date")
        return self


# --- discharge and readmission ---------------------------------------------------------------


class DischargeIn(_Clean):
    discharged_on: date
    responsible_clinician_staff_user_id: str | None = None
    instructions: str | None = Field(default=None, max_length=4000)
    instructions_version: str | None = Field(default=None, max_length=50)
    summary: str | None = Field(default=None, max_length=4000)
    outstanding_results: str | None = Field(default=None, max_length=2000)
    teaching_acknowledged: Answer = Answer.UNKNOWN
    follow_up_note: str | None = Field(default=None, max_length=2000)

    @field_validator("discharged_on")
    @classmethod
    def _not_future(cls, v: date) -> date:
        if v > date.today():
            raise ValueError("discharge date cannot be in the future")
        return v


class DischargeCorrectIn(DischargeIn):
    expected_version: int
    correction_reason: str = Field(min_length=1, max_length=200)


class DischargeOut(BaseModel):
    id: str
    subject: Literal["MOTHER", "CHILD"]
    episode_id: str | None
    child_id: str | None
    discharged_on: date
    approved_by_name: str | None
    responsible_clinician_name: str | None
    instructions: str | None
    instructions_version: str | None
    summary: str | None
    outstanding_results: str | None
    teaching_acknowledged: str
    follow_up_note: str | None
    recorded_at: datetime
    superseded_at: datetime | None
    correction_reason: str | None
    version: int


class ReadmissionIn(_Clean):
    kind: AdmissionKind
    admitted_on: date | None = None
    date_precision: DatePrecision
    care_facility_name: str | None = Field(default=None, max_length=200)
    source: InfoSource
    summary: str | None = Field(default=None, max_length=4000)

    @model_validator(mode="after")
    def _rules(self) -> "ReadmissionIn":
        _check_date(self.admitted_on, self.date_precision, None, "admission date")
        return self


class ReadmissionOut(BaseModel):
    id: str
    kind: str
    admitted_on: date | None
    date_precision: str
    care_facility_name: str | None
    source: str
    summary: str | None
    recorded_by_name: str | None
    recorded_at: datetime


# --- loss and pause ----------------------------------------------------------------------------


class LossReportIn(_Clean):
    reported_kind: LossKind
    report_source: LossReportSource


class LossConfirmIn(_Clean):
    expected_version: int
    confirmed: bool
    confirmed_kind: LossKind | None = None
    confirmation_source: InfoSource | None = None

    @model_validator(mode="after")
    def _rules(self) -> "LossConfirmIn":
        if self.confirmed and (self.confirmed_kind is None or self.confirmation_source is None):
            raise ValueError("confirming needs the confirmed outcome and its source")
        if not self.confirmed and self.confirmed_kind is not None:
            raise ValueError("a report that is not confirmed has no confirmed outcome")
        return self


class PauseOut(BaseModel):
    id: str
    subject_kind: str
    active: bool
    paused_count: int
    in_flight_count: int
    created_at: datetime
    lifted_at: datetime | None
    lift_reason: str | None
    version: int


class LossReportOut(BaseModel):
    id: str
    subject: Literal["PREGNANCY", "CHILD"]
    episode_id: str | None
    child_id: str | None
    reported_kind: str
    report_source: str
    reported_by_name: str | None
    reported_at: datetime
    status: str
    confirmed_kind: str | None
    confirmation_source: str | None
    confirmed_by_name: str | None
    confirmed_at: datetime | None
    pause: PauseOut | None
    version: int


PAUSE_LIFT_REASONS = ("REPORT_NOT_CONFIRMED", "FAMILY_ASKED_TO_RESUME", "CLINICIAN_DECISION", "RECORDED_IN_ERROR")


class PauseLiftIn(_Clean):
    expected_version: int
    reason: Literal["REPORT_NOT_CONFIRMED", "FAMILY_ASKED_TO_RESUME", "CLINICIAN_DECISION", "RECORDED_IN_ERROR"]


# --- transfer -----------------------------------------------------------------------------------


class TransferIn(_Clean):
    to_facility_id: str
    receiving_owner_staff_user_id: str
    moved_on: date | None = None
    moved_on_source: InfoSource = InfoSource.UNKNOWN
    handover_note: str | None = Field(default=None, max_length=300)

    @model_validator(mode="after")
    def _rules(self) -> "TransferIn":
        if self.moved_on is not None and self.moved_on > date.today():
            raise ValueError("the transfer date cannot be in the future")
        if self.moved_on is None and self.moved_on_source is not InfoSource.UNKNOWN:
            raise ValueError("a date source needs a date")
        return self


TRANSFER_DECLINE_REASONS = ("NOT_OUR_AREA", "NO_CAPACITY", "WRONG_PERSON", "OTHER")


class TransferRespondIn(_Clean):
    expected_version: int
    decline_reason: Literal["NOT_OUR_AREA", "NO_CAPACITY", "WRONG_PERSON", "OTHER"] | None = None


class TransferOut(BaseModel):
    id: str
    subject: Literal["MOTHER", "CHILD"]
    episode_id: str | None
    child_id: str | None
    subject_name: str
    from_facility_id: str
    from_facility_name: str
    to_facility_id: str
    to_facility_name: str
    receiving_owner_staff_user_id: str
    receiving_owner_name: str | None
    status: str
    requested_by_name: str | None
    requested_at: datetime
    moved_on: date | None
    moved_on_source: str
    handover_note: str | None
    responded_by_name: str | None
    responded_at: datetime | None
    decline_reason: str | None
    open_task_count: int
    moved_task_count: int | None
    moved_contact_count: int | None
    version: int


class DestinationStaff(BaseModel):
    staff_user_id: str
    full_name: str
    role: str


class DestinationOut(BaseModel):
    facility_id: str
    facility_name: str
    staff: list[DestinationStaff]


# --- follow-up contacts -----------------------------------------------------------------------


class ContactIn(_Clean):
    label: str = Field(min_length=1, max_length=100)
    contact_type: FollowUpContactType
    planned_on: date
    owner_staff_user_id: str
    backup_staff_user_id: str | None = None


class ContactUpdateIn(ContactIn):
    expected_version: int


class ContactCompleteIn(_Clean):
    expected_version: int
    completed_on: date
    completion_source: CompletionSource
    outcome_note: str | None = Field(default=None, max_length=2000)

    @field_validator("completed_on")
    @classmethod
    def _not_future(cls, v: date) -> date:
        if v > date.today():
            raise ValueError("the contact date cannot be in the future")
        return v


CONTACT_CANCEL_REASONS = ("NO_LONGER_NEEDED", "TRANSFERRED_ELSEWHERE", "FAMILY_DECLINED", "RECORDED_IN_ERROR")


class ContactStatusIn(_Clean):
    expected_version: int
    reason: Literal["NO_LONGER_NEEDED", "TRANSFERRED_ELSEWHERE", "FAMILY_DECLINED", "RECORDED_IN_ERROR"] | None = None


class ContactOut(BaseModel):
    id: str
    subject: Literal["MOTHER", "CHILD"]
    episode_id: str | None
    child_id: str | None
    subject_name: str
    facility_id: str
    label: str
    contact_type: str
    planned_on: date
    owner_staff_user_id: str
    owner_name: str | None
    backup_staff_user_id: str | None
    backup_name: str | None
    status: str
    overdue: bool
    completed_on: date | None
    completion_source: str | None
    outcome_note: str | None
    status_reason: str | None
    follow_up_task_id: str | None
    version: int


# --- private concerns and family planning -----------------------------------------------------


class ConcernIn(_Clean):
    category: ConcernCategory
    text: str | None = Field(default=None, max_length=2000)
    safe_contact: SafeContact
    owner_staff_user_id: str


CONCERN_OUTCOMES = ("CALLED_BACK", "SEEN_IN_PERSON", "REFERRED", "NO_CONTACT_POSSIBLE", "NO_ACTION_NEEDED")


class ConcernCloseIn(_Clean):
    expected_version: int
    outcome: Literal["CALLED_BACK", "SEEN_IN_PERSON", "REFERRED", "NO_CONTACT_POSSIBLE", "NO_ACTION_NEEDED"]


class ConcernOut(BaseModel):
    id: str
    episode_id: str | None
    category: str
    text: str | None
    safe_contact: str
    owner_staff_user_id: str
    owner_name: str | None
    status: str
    outcome: str | None
    recorded_by_name: str | None
    recorded_at: datetime
    closed_at: datetime | None
    version: int


class ConcernListOut(BaseModel):
    concerns: list[ConcernOut]
    # Concerns the caller may not open (routed to someone else). The count is
    # shown so nobody assumes there are none; the content never is.
    hidden_count: int


class FamilyPlanningIn(_Clean):
    discussed_on: date | None = None
    note: str = Field(min_length=1, max_length=2000)


class FamilyPlanningOut(BaseModel):
    id: str
    discussed_on: date | None
    note: str
    recorded_by_name: str | None
    recorded_at: datetime


# --- the child page ------------------------------------------------------------------------------


class ChildDetailOut(BaseModel):
    child: ChildSummary
    birth_outcome: str | None
    siblings: list[ChildSummary]
    discharges: list[DischargeOut]
    readmissions: list[ReadmissionOut]
    losses: list[LossReportOut]
    active_pause: PauseOut | None
    transfers: list[TransferOut]
    contacts: list[ContactOut]
    can_record_discharge: bool
    can_confirm_outcome: bool
    can_transfer: bool


class MotherEventsOut(BaseModel):
    """The mother's own SG4 records for one episode."""

    episode_id: str
    discharges: list[DischargeOut]
    readmissions: list[ReadmissionOut]
    losses: list[LossReportOut]
    active_pause: PauseOut | None
    transfers: list[TransferOut]
    contacts: list[ContactOut]
    children: list[ChildSummary]
    can_record_birth: bool
    can_record_discharge: bool
    can_confirm_outcome: bool
    can_transfer: bool
    can_record_family_planning: bool

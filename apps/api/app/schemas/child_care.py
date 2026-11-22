"""SG5 part 1 request/response shapes. Structural validation only: no
clinical threshold, schedule or interpretation exists here."""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.models.birth import CompletionSource
from app.models.child_care import (
    DatePrecision5,
    DoseEvidence,
    GuardianEvidence,
    GuardianRelationship,
    MeasurementKind,
    MeasurementSource,
    MilestoneObservation,
)
from app.schemas.birth import _Clean

# Units a value may be recorded in, per kind. Structural only (a weight is
# never in cm): no value range is judged.
UNITS: dict[MeasurementKind, tuple[str, ...]] = {
    MeasurementKind.WEIGHT: ("kg", "g"),
    MeasurementKind.LENGTH_HEIGHT: ("cm", "mm"),
    MeasurementKind.HEAD_CIRCUMFERENCE: ("cm", "mm"),
    MeasurementKind.MUAC: ("cm", "mm"),
    MeasurementKind.OTHER: ("kg", "g", "cm", "mm", "count"),
}


def _not_future(v: date | None, label: str) -> date | None:
    if v is not None and v > date.today():
        raise ValueError(f"{label} cannot be in the future")
    return v


# --- plan and doses --------------------------------------------------------------------------


class PlannedDoseIn(_Clean):
    vaccine: str = Field(min_length=1, max_length=60)
    dose_label: str = Field(min_length=1, max_length=30)
    planned_on: date | None = None


class ChildPlanIn(_Clean):
    """A clinician approves the whole plan version; the server keeps one live
    row per dose and never duplicates one."""

    schedule_reference: str = Field(min_length=1, max_length=200)
    note: str | None = Field(default=None, max_length=2000)
    doses: list[PlannedDoseIn] = Field(default=[], max_length=60)

    @model_validator(mode="after")
    def _unique(self) -> "ChildPlanIn":
        keys = [(d.vaccine.lower(), d.dose_label.lower()) for d in self.doses]
        if len(keys) != len(set(keys)):
            raise ValueError("each vaccine dose can be planned once")
        return self


class ChildPlanOut(BaseModel):
    id: str
    version_no: int
    status: str
    schedule_reference: str
    note: str | None
    approved_by_name: str | None
    approved_at: datetime


class DoseRecordIn(_Clean):
    """A dose given here, reported from outside, or unknown."""

    vaccine: str = Field(min_length=1, max_length=60)
    dose_label: str = Field(min_length=1, max_length=30)
    outcome: Literal["ADMINISTERED", "REPORTED", "UNKNOWN"]
    given_on: date | None = None
    given_on_precision: DatePrecision5 = DatePrecision5.UNKNOWN
    provider_name: str | None = Field(default=None, max_length=200)
    evidence: DoseEvidence = DoseEvidence.NONE

    @model_validator(mode="after")
    def _rules(self) -> "DoseRecordIn":
        _not_future(self.given_on, "the dose date")
        if (self.given_on_precision is DatePrecision5.UNKNOWN) != (self.given_on is None):
            raise ValueError("give the dose date with its precision, or leave both unknown")
        if self.outcome == "UNKNOWN" and (self.given_on is not None or self.evidence is not DoseEvidence.NONE):
            raise ValueError("an unknown dose has no date or evidence")
        if self.outcome == "ADMINISTERED" and self.given_on is None:
            raise ValueError("a dose given here needs the date it was given")
        return self


class DoseVerifyIn(_Clean):
    expected_version: int
    evidence: DoseEvidence

    @field_validator("evidence")
    @classmethod
    def _real(cls, v: DoseEvidence) -> DoseEvidence:
        if v in (DoseEvidence.NONE, DoseEvidence.FAMILY_VERBAL):
            raise ValueError("verification needs documentary evidence (MCP card or official record)")
        return v


class DoseErrorIn(_Clean):
    expected_version: int


class DoseOut(BaseModel):
    id: str
    vaccine: str
    dose_label: str
    planned_on: date | None
    status: str
    given_on: date | None
    given_on_precision: str
    source: str
    provider_name: str | None
    evidence: str
    verification: str
    verified_by_name: str | None
    verified_at: datetime | None
    recorded_by_name: str | None
    plan_version: int | None
    version: int


# --- measurements, milestones, referrals --------------------------------------------------------


class MeasurementIn(_Clean):
    kind: MeasurementKind
    other_name: str | None = Field(default=None, max_length=100)
    value: Decimal = Field(gt=0, max_digits=9, decimal_places=3)
    unit: str = Field(min_length=1, max_length=10)
    measured_on: date
    source: MeasurementSource

    @model_validator(mode="after")
    def _rules(self) -> "MeasurementIn":
        _not_future(self.measured_on, "the measurement date")
        if self.unit not in UNITS[self.kind]:
            raise ValueError(f"unit must be one of: {', '.join(UNITS[self.kind])}")
        if (self.kind is MeasurementKind.OTHER) != bool(self.other_name):
            raise ValueError("name the other measurement (and only for 'other')")
        return self


class MeasurementCorrectIn(MeasurementIn):
    correction_reason: Literal["TYPING_ERROR", "WRONG_UNIT", "WRONG_CHILD", "WRONG_DATE"]


class MeasurementOut(BaseModel):
    id: str
    kind: str
    other_name: str | None
    value: str
    unit: str
    measured_on: date
    source: str
    recorded_by_name: str | None
    recorded_at: datetime
    superseded_at: datetime | None
    correction_reason: str | None
    # Stated on every response: raw values only.
    interpretation: Literal["NONE"] = "NONE"


class MilestoneIn(_Clean):
    milestone: str = Field(min_length=1, max_length=120)
    observation: MilestoneObservation
    reported_on: date
    source: MeasurementSource
    note: str | None = Field(default=None, max_length=500)

    @field_validator("reported_on")
    @classmethod
    def _nf(cls, v: date) -> date:
        _not_future(v, "the date")
        return v


class MilestoneOut(BaseModel):
    id: str
    milestone: str
    observation: str
    reported_on: date
    source: str
    note: str | None
    recorded_by_name: str | None
    recorded_at: datetime


class ChildReferralIn(_Clean):
    destination_name: str = Field(min_length=1, max_length=200)
    clinician_instruction: str | None = Field(default=None, max_length=2000)
    owner_staff_user_id: str


class ChildReferralStepIn(_Clean):
    expected_version: int
    to: Literal["CONTACTED", "ATTENDED", "ADVICE_RECEIVED", "CLOSED"]
    closure_reason: Literal["FOLLOW_UP_COMPLETED", "FAMILY_DECLINED", "NOT_ATTENDED_AFTER_FOLLOW_UP", "NO_LONGER_NEEDED_PER_CLINICIAN", "RECORDED_IN_ERROR"] | None = None


class ChildReferralOut(BaseModel):
    id: str
    destination_name: str
    clinician_instruction: str | None
    referred_by_name: str | None
    owner_name: str | None
    status: str
    closure_reason: str | None
    created_at: datetime
    version: int


class ChildCareOut(BaseModel):
    child_id: str
    plan: ChildPlanOut | None
    plan_history: list[ChildPlanOut]
    doses: list[DoseOut]
    measurements: list[MeasurementOut]
    milestones: list[MilestoneOut]
    referrals: list[ChildReferralOut]
    can_approve_plan: bool
    can_verify_doses: bool
    can_refer: bool


# --- guardians ---------------------------------------------------------------------------------


GUARDIAN_SCOPES = ("NEXT_STEP", "REMINDERS", "CHILD_RECORD")


class GuardianIn(_Clean):
    full_name: str = Field(min_length=1, max_length=200)
    relationship: GuardianRelationship
    scopes: list[Literal["NEXT_STEP", "REMINDERS", "CHILD_RECORD"]] = Field(min_length=1)


class GuardianVerifyIn(_Clean):
    expected_version: int
    evidence: GuardianEvidence
    valid_days: int = Field(default=365, ge=1, le=365)


class GuardianRevokeIn(_Clean):
    expected_version: int
    reason: Literal["RELATIONSHIP_CHANGED", "COURT_OR_OFFICIAL_ORDER", "SAFETY_CONCERN", "RECORDED_IN_ERROR", "FAMILY_REQUEST"]


class GuardianOut(BaseModel):
    id: str
    guardian_person_id: str
    guardian_name: str
    relationship: str
    status: str
    scopes: list[str]
    evidence: str | None
    verified_by_name: str | None
    verified_at: datetime | None
    expires_at: datetime | None
    revoked_at: datetime | None
    revoke_reason: str | None
    version: int


class GuardianCheckOut(BaseModel):
    """What staff may share with this person about this child, right now."""

    allowed: bool
    reason: str


# --- content -----------------------------------------------------------------------------------


class ContentIn(_Clean):
    # The organisation is derived on the server from this facility (where the
    # caller must work); an organisation id is never taken from the request.
    facility_id: str
    topic: str = Field(min_length=1, max_length=120)
    stage: str = Field(min_length=1, max_length=60)
    language: str = Field(min_length=2, max_length=10)
    version_label: str = Field(min_length=1, max_length=30)
    body_text: str = Field(min_length=1, max_length=8000)
    audio_reference: str | None = Field(default=None, max_length=300)
    audio_language: str | None = Field(default=None, max_length=10)
    source: str = Field(min_length=1, max_length=300)
    review_due_on: date | None = None
    expires_on: date | None = None

    @model_validator(mode="after")
    def _audio(self) -> "ContentIn":
        if self.audio_reference and self.audio_language != self.language:
            raise ValueError("the audio must be in the same language as the text")
        if not self.audio_reference and self.audio_language:
            raise ValueError("an audio language needs an audio file")
        return self


class ContentActionIn(_Clean):
    expected_version: int
    withdraw_reason: Literal["CLINICAL_RECALL", "WORDING_ERROR", "AUDIO_MISMATCH", "EXPIRED_REVIEW", "OTHER"] | None = None


class ContentOut(BaseModel):
    id: str
    organization_id: str
    topic: str
    stage: str
    language: str
    version_label: str
    body_text: str
    audio_reference: str | None
    audio_language: str | None
    source: str
    status: str
    created_by_name: str | None
    language_reviewed_by_name: str | None
    approved_by_name: str | None
    approved_at: datetime | None
    published_at: datetime | None
    withdrawn_at: datetime | None
    withdraw_reason: str | None
    review_due_on: date | None
    expires_on: date | None
    version: int


class PublicContentOut(BaseModel):
    id: str
    topic: str
    language: str
    version_label: str
    body_text: str
    audio_reference: str | None
    expires_on: date | None


# --- offline visit-draft sync ---------------------------------------------------------------------


class DraftMeasurementIn(_Clean):
    kind: MeasurementKind
    other_name: str | None = Field(default=None, max_length=100)
    value: Decimal = Field(gt=0, max_digits=9, decimal_places=3)
    unit: str = Field(min_length=1, max_length=10)

    @model_validator(mode="after")
    def _rules(self) -> "DraftMeasurementIn":
        if self.unit not in UNITS[self.kind]:
            raise ValueError(f"unit must be one of: {', '.join(UNITS[self.kind])}")
        if (self.kind is MeasurementKind.OTHER) != bool(self.other_name):
            raise ValueError("name the other measurement (and only for 'other')")
        return self


class VisitDraftIn(_Clean):
    """Only these fields may be drafted offline (T016): completing one
    assigned contact, an outcome note and raw measurements for a child."""

    operation_id: str
    contact_id: str
    base_version: int
    completed_on: date
    completion_source: CompletionSource
    outcome_note: str | None = Field(default=None, max_length=2000)
    measurements: list[DraftMeasurementIn] = Field(default=[], max_length=10)
    drafted_at: datetime | None = None

    @field_validator("completed_on")
    @classmethod
    def _nf(cls, v: date) -> date:
        _not_future(v, "the visit date")
        return v


class SyncResultOut(BaseModel):
    operation_id: str
    result: Literal["APPLIED", "CONFLICT", "REJECTED"]
    reason: str | None
    contact_id: str
    contact_version: int | None
    conflict_id: str | None
    replayed: bool


class ConflictOut(BaseModel):
    id: str
    operation_id: str
    contact_id: str
    contact_label: str
    subject_name: str
    drafted_by_name: str | None
    draft: dict
    base_version: int
    server_version: int
    current_status: str
    reason: str
    status: str
    created_at: datetime
    version: int


class ConflictResolveIn(_Clean):
    expected_version: int
    action: Literal["APPLY_TO_CURRENT", "DISCARD"]

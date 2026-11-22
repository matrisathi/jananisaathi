"""SG5 part 1: child care independent of the mother's episode, guardians,
content versions, and offline visit-draft sync (M033-M037; F029-F034;
T016, T017; AT19-AT21).

Nothing here interprets anything. A vaccine dose is planned, administered
here, reported from outside, or unknown, and those stay distinct. A
measurement is a raw value with its unit and source: no percentile, score or
classification exists anywhere. Milestones are recorded as reported.
"""

import enum
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, uuid_pk


def _fk(target: str, nullable: bool = False) -> Any:
    return mapped_column(UUID(as_uuid=True), ForeignKey(target), nullable=nullable)


def _version() -> Any:
    return mapped_column(Integer, nullable=False, default=1, server_default="1")


# --- the child's plan (clinician-approved, versioned) ----------------------------------


class PlanStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    SUPERSEDED = "SUPERSEDED"


class ChildPlan(Base, TimestampMixin):
    """A clinician-approved plan version for one child (W5-A2). Its planned
    doses are rows in `vaccine_dose` with status PLANNED. A new version
    supersedes the old one without duplicating any dose."""

    __tablename__ = "child_plan"
    __table_args__ = (
        Index("uq_child_plan_active", "child_id", unique=True, postgresql_where=text("status = 'ACTIVE'")),
        Index("uq_child_plan_version", "child_id", "version_no", unique=True),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    child_id: Mapped[uuid.UUID] = _fk("child.id")
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[PlanStatus] = mapped_column(Enum(PlanStatus, name="child_plan_status"), nullable=False)
    # Where the schedule comes from (e.g. the facility's approved programme
    # schedule reference). The app never chooses a clinical standard.
    schedule_reference: Mapped[str] = mapped_column(String(200), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    approved_by_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    approved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class DoseStatus(str, enum.Enum):
    PLANNED = "PLANNED"  # on the approved plan, not yet given
    ADMINISTERED = "ADMINISTERED"  # given here, recorded by a vaccinator
    REPORTED = "REPORTED"  # given elsewhere, as reported (with or without evidence)
    UNKNOWN = "UNKNOWN"  # nobody knows whether it was given
    CANCELLED = "CANCELLED"  # removed from the plan by a later approved version


class DoseSource(str, enum.Enum):
    GIVEN_HERE = "GIVEN_HERE"
    OUTSIDE = "OUTSIDE"
    UNKNOWN = "UNKNOWN"


class DoseEvidence(str, enum.Enum):
    MCP_CARD = "MCP_CARD"
    OFFICIAL_RECORD = "OFFICIAL_RECORD"
    FAMILY_VERBAL = "FAMILY_VERBAL"
    NONE = "NONE"


class Verification(str, enum.Enum):
    UNVERIFIED = "UNVERIFIED"
    VERIFIED = "VERIFIED"
    NOT_APPLICABLE = "NOT_APPLICABLE"  # planned or unknown doses: nothing to verify


class DatePrecision5(str, enum.Enum):
    EXACT = "EXACT"
    APPROXIMATE = "APPROXIMATE"
    UNKNOWN = "UNKNOWN"


class VaccineDose(Base, TimestampMixin):
    """One dose of one vaccine for one child. At most one live row per
    (child, vaccine, dose): a reported or given dose updates the planned row,
    it never adds a second one (no duplicate dose or reminder)."""

    __tablename__ = "vaccine_dose"
    __table_args__ = (
        Index(
            "uq_vaccine_dose_live",
            "child_id",
            text("lower(vaccine)"),
            text("lower(dose_label)"),
            unique=True,
            postgresql_where=text("status <> 'CANCELLED' AND entered_in_error_at IS NULL"),
        ),
        CheckConstraint(
            "(given_on_precision = 'UNKNOWN') = (given_on IS NULL)", name="ck_vaccine_dose_given_precision"
        ),
        CheckConstraint(
            "status IN ('ADMINISTERED', 'REPORTED') OR (given_on IS NULL AND verification = 'NOT_APPLICABLE')",
            name="ck_vaccine_dose_given_only_when_given",
        ),
        CheckConstraint(
            "status <> 'ADMINISTERED' OR (source = 'GIVEN_HERE' AND verification = 'VERIFIED')",
            name="ck_vaccine_dose_given_here_verified",
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    child_id: Mapped[uuid.UUID] = _fk("child.id")
    plan_id: Mapped[uuid.UUID | None] = _fk("child_plan.id", nullable=True)
    vaccine: Mapped[str] = mapped_column(String(60), nullable=False)  # as named in the approved plan
    dose_label: Mapped[str] = mapped_column(String(30), nullable=False)
    planned_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[DoseStatus] = mapped_column(Enum(DoseStatus, name="dose_status"), nullable=False)
    given_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    given_on_precision: Mapped[DatePrecision5] = mapped_column(
        Enum(DatePrecision5, name="date_precision", create_type=False), nullable=False
    )
    source: Mapped[DoseSource] = mapped_column(Enum(DoseSource, name="dose_source"), nullable=False)
    provider_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    evidence: Mapped[DoseEvidence] = mapped_column(Enum(DoseEvidence, name="dose_evidence"), nullable=False)
    verification: Mapped[Verification] = mapped_column(Enum(Verification, name="dose_verification"), nullable=False)
    verified_by_staff_user_id: Mapped[uuid.UUID | None] = _fk("staff_user.id", nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    recorded_by_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    entered_in_error_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    version: Mapped[int] = _version()

    __mapper_args__ = {"version_id_col": version}


# --- raw measurements and reported milestones ------------------------------------------


class MeasurementKind(str, enum.Enum):
    WEIGHT = "WEIGHT"
    LENGTH_HEIGHT = "LENGTH_HEIGHT"
    HEAD_CIRCUMFERENCE = "HEAD_CIRCUMFERENCE"
    MUAC = "MUAC"
    OTHER = "OTHER"


class MeasurementSource(str, enum.Enum):
    MEASURED_HERE = "MEASURED_HERE"
    ANGANWADI = "ANGANWADI"
    OUTSIDE_RECORD = "OUTSIDE_RECORD"
    FAMILY_REPORT = "FAMILY_REPORT"


class ChildMeasurement(Base, TimestampMixin):
    """A raw, dated value with its unit and source. Corrections supersede;
    the original stays."""

    __tablename__ = "child_measurement"
    __table_args__ = (
        CheckConstraint("value > 0", name="ck_child_measurement_positive"),
        CheckConstraint("(kind = 'OTHER') = (other_name IS NOT NULL)", name="ck_child_measurement_other_named"),
        Index("ix_child_measurement_child", "child_id", "measured_on"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    child_id: Mapped[uuid.UUID] = _fk("child.id")
    kind: Mapped[MeasurementKind] = mapped_column(Enum(MeasurementKind, name="measurement_kind"), nullable=False)
    other_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    value: Mapped[Decimal] = mapped_column(Numeric(9, 3), nullable=False)
    unit: Mapped[str] = mapped_column(String(10), nullable=False)
    measured_on: Mapped[date] = mapped_column(Date, nullable=False)
    source: Mapped[MeasurementSource] = mapped_column(Enum(MeasurementSource, name="measurement_source"), nullable=False)
    recorded_by_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    # Set when the value came from an offline visit draft (one per operation).
    sync_operation_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    superseded_by_id: Mapped[uuid.UUID | None] = _fk("child_measurement.id", nullable=True)
    correction_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)


class MilestoneObservation(str, enum.Enum):
    REPORTED_SEEN = "REPORTED_SEEN"
    REPORTED_NOT_YET = "REPORTED_NOT_YET"
    UNKNOWN = "UNKNOWN"


class ChildMilestone(Base, TimestampMixin):
    """A milestone as reported. No normal/delayed label exists."""

    __tablename__ = "child_milestone"

    id: Mapped[uuid.UUID] = uuid_pk()
    child_id: Mapped[uuid.UUID] = _fk("child.id")
    milestone: Mapped[str] = mapped_column(String(120), nullable=False)  # as named in the approved list
    observation: Mapped[MilestoneObservation] = mapped_column(
        Enum(MilestoneObservation, name="milestone_observation"), nullable=False
    )
    reported_on: Mapped[date] = mapped_column(Date, nullable=False)
    source: Mapped[MeasurementSource] = mapped_column(
        Enum(MeasurementSource, name="measurement_source", create_type=False), nullable=False
    )
    note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    recorded_by_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")


class ChildReferralStatus(str, enum.Enum):
    SENT = "SENT"
    CONTACTED = "CONTACTED"
    ATTENDED = "ATTENDED"
    ADVICE_RECEIVED = "ADVICE_RECEIVED"
    CLOSED = "CLOSED"


class ChildReferral(Base, TimestampMixin):
    """A clinician's referral for a child, tracked to a recorded closure.
    Destination and reason are the clinician's; nothing is matched or
    suggested."""

    __tablename__ = "child_referral"
    __table_args__ = (
        CheckConstraint("(status = 'CLOSED') = (closure_reason IS NOT NULL)", name="ck_child_referral_closed"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    child_id: Mapped[uuid.UUID] = _fk("child.id")
    facility_id: Mapped[uuid.UUID] = _fk("facility.id")
    destination_name: Mapped[str] = mapped_column(String(200), nullable=False)
    clinician_instruction: Mapped[str | None] = mapped_column(Text, nullable=True)
    referred_by_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    owner_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    status: Mapped[ChildReferralStatus] = mapped_column(Enum(ChildReferralStatus, name="child_referral_status"), nullable=False)
    closure_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    version: Mapped[int] = _version()

    __mapper_args__ = {"version_id_col": version}


# --- guardians (F032) -------------------------------------------------------------------


class GuardianRelationship(str, enum.Enum):
    MOTHER = "MOTHER"
    FATHER = "FATHER"
    GRANDPARENT = "GRANDPARENT"
    OTHER_RELATIVE = "OTHER_RELATIVE"
    LEGAL_GUARDIAN = "LEGAL_GUARDIAN"
    OTHER = "OTHER"


class GuardianStatus(str, enum.Enum):
    UNVERIFIED = "UNVERIFIED"
    VERIFIED = "VERIFIED"
    REVOKED = "REVOKED"


class GuardianEvidence(str, enum.Enum):
    KNOWN_IN_PERSON = "KNOWN_IN_PERSON"
    ID_DOCUMENT = "ID_DOCUMENT"
    MCP_CARD = "MCP_CARD"
    OFFICIAL_ORDER = "OFFICIAL_ORDER"
    OTHER = "OTHER"


class GuardianLink(Base, TimestampMixin):
    """An explicit relationship between a child and a guardian person, with
    its authority status. Claiming a relationship, or sharing a phone,
    grants nothing: only a VERIFIED, unexpired, unrevoked link does."""

    __tablename__ = "guardian_link"
    __table_args__ = (
        Index(
            "uq_guardian_link_live", "child_id", "guardian_person_id", unique=True,
            postgresql_where=text("status <> 'REVOKED'"),
        ),
        CheckConstraint("child_id IS NOT NULL", name="ck_guardian_link_child"),
        CheckConstraint(
            "(status = 'VERIFIED') = (verified_by_staff_user_id IS NOT NULL AND evidence IS NOT NULL AND verified_at IS NOT NULL)"
            " OR status = 'REVOKED'",
            name="ck_guardian_link_verified_has_evidence",
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    child_id: Mapped[uuid.UUID] = _fk("child.id")
    guardian_person_id: Mapped[uuid.UUID] = _fk("person.id")
    relationship: Mapped[GuardianRelationship] = mapped_column(Enum(GuardianRelationship, name="guardian_relationship"), nullable=False)
    status: Mapped[GuardianStatus] = mapped_column(Enum(GuardianStatus, name="guardian_status"), nullable=False)
    scopes: Mapped[list[str]] = mapped_column(ARRAY(String(32)), nullable=False)
    evidence: Mapped[GuardianEvidence | None] = mapped_column(Enum(GuardianEvidence, name="guardian_evidence"), nullable=True)
    verified_by_staff_user_id: Mapped[uuid.UUID | None] = _fk("staff_user.id", nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    recorded_by_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_by_staff_user_id: Mapped[uuid.UUID | None] = _fk("staff_user.id", nullable=True)
    revoke_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    version: Mapped[int] = _version()

    __mapper_args__ = {"version_id_col": version}


# --- content versions (F034, T017) ------------------------------------------------------


class ContentStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    APPROVED = "APPROVED"
    PUBLISHED = "PUBLISHED"
    SUPERSEDED = "SUPERSEDED"  # replaced by a newer published version
    WITHDRAWN = "WITHDRAWN"  # recalled: never distributed again


class ContentVersion(Base, TimestampMixin):
    """One language version of one education topic: matching text and audio,
    source, language review, clinical approval, publish/withdraw and expiry.
    Public education only: never patient data."""

    __tablename__ = "content_version"
    __table_args__ = (
        Index(
            "uq_content_published",
            "organization_id",
            text("lower(topic)"),
            "language",
            unique=True,
            postgresql_where=text("status = 'PUBLISHED'"),
        ),
        CheckConstraint("audio_reference IS NULL OR audio_language = language", name="ck_content_audio_matches_language"),
        CheckConstraint(
            "status NOT IN ('APPROVED', 'PUBLISHED', 'SUPERSEDED', 'WITHDRAWN')"
            " OR (approved_by_staff_user_id IS NOT NULL AND language_reviewed_by_staff_user_id IS NOT NULL)",
            name="ck_content_approved_and_reviewed",
        ),
        CheckConstraint("(status = 'WITHDRAWN') = (withdrawn_at IS NOT NULL)", name="ck_content_withdrawn"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    organization_id: Mapped[uuid.UUID] = _fk("organization.id")
    topic: Mapped[str] = mapped_column(String(120), nullable=False)
    stage: Mapped[str] = mapped_column(String(60), nullable=False)
    language: Mapped[str] = mapped_column(String(10), nullable=False)
    version_label: Mapped[str] = mapped_column(String(30), nullable=False)
    body_text: Mapped[str] = mapped_column(Text, nullable=False)
    # A reference to the narrated file in the approved media library; its
    # language must match the text (no upload storage for public media yet).
    audio_reference: Mapped[str | None] = mapped_column(String(300), nullable=True)
    audio_language: Mapped[str | None] = mapped_column(String(10), nullable=True)
    source: Mapped[str] = mapped_column(String(300), nullable=False)
    status: Mapped[ContentStatus] = mapped_column(Enum(ContentStatus, name="content_status"), nullable=False)
    created_by_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    language_reviewed_by_staff_user_id: Mapped[uuid.UUID | None] = _fk("staff_user.id", nullable=True)
    language_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_by_staff_user_id: Mapped[uuid.UUID | None] = _fk("staff_user.id", nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_due_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    expires_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    published_by_staff_user_id: Mapped[uuid.UUID | None] = _fk("staff_user.id", nullable=True)
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    withdrawn_by_staff_user_id: Mapped[uuid.UUID | None] = _fk("staff_user.id", nullable=True)
    withdraw_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    version: Mapped[int] = _version()

    __mapper_args__ = {"version_id_col": version}


# --- offline visit-draft sync (T016, AT20) -----------------------------------------------


class SyncResult(str, enum.Enum):
    APPLIED = "APPLIED"
    CONFLICT = "CONFLICT"
    REJECTED = "REJECTED"


class SyncOperation(Base):
    """One row per client operation ID: the server applies a draft once.
    A replay returns the stored result."""

    __tablename__ = "sync_operation"

    operation_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    contact_id: Mapped[uuid.UUID] = _fk("follow_up_contact.id")
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    base_version: Mapped[int] = mapped_column(Integer, nullable=False)
    result: Mapped[SyncResult] = mapped_column(Enum(SyncResult, name="sync_result"), nullable=False)
    result_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ConflictStatus(str, enum.Enum):
    OPEN = "OPEN"
    APPLIED = "APPLIED"
    DISCARDED = "DISCARDED"


class SyncConflict(Base, TimestampMixin):
    """A draft that could not be applied because the record changed after the
    draft started. Kept for an authorised person; the record is never
    overwritten automatically."""

    __tablename__ = "sync_conflict"
    __table_args__ = (Index("ix_sync_conflict_facility", "facility_id", "status"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    operation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sync_operation.operation_id"), nullable=False, unique=True
    )
    contact_id: Mapped[uuid.UUID] = _fk("follow_up_contact.id")
    facility_id: Mapped[uuid.UUID] = _fk("facility.id")
    drafted_by_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    draft: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    base_version: Mapped[int] = mapped_column(Integer, nullable=False)
    server_version: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[ConflictStatus] = mapped_column(Enum(ConflictStatus, name="sync_conflict_status"), nullable=False)
    resolved_by_staff_user_id: Mapped[uuid.UUID | None] = _fk("staff_user.id", nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    version: Mapped[int] = _version()

    __mapper_args__ = {"version_id_col": version}

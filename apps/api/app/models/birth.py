"""SG4: birth, children, per-subject events and early postpartum work
(M025, M027-M029; F021-F028; T014, T015).

A *subject* is either the mother's pregnancy episode or one child. Every
per-subject table carries exactly one of `episode_id` / `child_id` (checked
by the database), so discharge, follow-up, loss and transfer of one twin can
never touch the sibling or the mother.

Nothing here decides anything clinical. Dates that are not known stay NULL
with an explicit precision; no metric unlocks a discharge; no score is
computed. Corrections supersede (the earlier row is kept), nothing is
deleted.
"""

import enum
import uuid
from datetime import date, datetime, time
from typing import Any

from sqlalchemy import CheckConstraint, Date, DateTime, Enum, ForeignKey, Index, Integer, String, Text, Time, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, uuid_pk


def _fk(target: str, nullable: bool = False) -> Any:
    return mapped_column(UUID(as_uuid=True), ForeignKey(target), nullable=nullable)


def _version() -> Any:
    return mapped_column(Integer, nullable=False, default=1, server_default="1")


def _one_subject(name: str) -> CheckConstraint:
    """T014: a record that can target the episode or a child targets exactly one."""
    return CheckConstraint("num_nonnulls(episode_id, child_id) = 1", name=f"ck_{name}_one_subject")


class DatePrecision(str, enum.Enum):
    EXACT = "EXACT"
    APPROXIMATE = "APPROXIMATE"  # e.g. "around the 10th", from a card or memory
    UNKNOWN = "UNKNOWN"


class InfoSource(str, enum.Enum):
    """Where a fact came from. Unknown stays unknown."""

    FACILITY_RECORD = "FACILITY_RECORD"
    STAFF_OBSERVED = "STAFF_OBSERVED"
    MCP_CARD = "MCP_CARD"
    FAMILY_REPORT = "FAMILY_REPORT"
    OTHER_RECORD = "OTHER_RECORD"
    UNKNOWN = "UNKNOWN"


class BirthPlace(str, enum.Enum):
    THIS_FACILITY = "THIS_FACILITY"
    OTHER_FACILITY = "OTHER_FACILITY"
    HOME = "HOME"
    IN_TRANSIT = "IN_TRANSIT"
    OTHER = "OTHER"
    UNKNOWN = "UNKNOWN"


class BabyOutcome(str, enum.Enum):
    LIVE_BIRTH = "LIVE_BIRTH"
    STILLBIRTH = "STILLBIRTH"
    UNKNOWN = "UNKNOWN"


class Answer(str, enum.Enum):
    YES = "YES"
    NO = "NO"
    UNKNOWN = "UNKNOWN"


# --- the child: its own person and its own record -------------------------------------


class Child(Base, TimestampMixin):
    """A child is a Person with this child record. The mother link and the
    pregnancy episode are optional (AT29): a child brought in later with no
    known pregnancy is recorded as such, nothing is invented."""

    __tablename__ = "child"
    __table_args__ = (
        CheckConstraint(
            "(birth_date_precision = 'UNKNOWN') = (birth_date IS NULL)", name="ck_child_birth_date_precision"
        ),
        CheckConstraint("birth_time IS NULL OR birth_date_precision = 'EXACT'", name="ck_child_time_needs_exact_date"),
        CheckConstraint("birth_order IS NULL OR birth_order BETWEEN 1 AND 6", name="ck_child_birth_order"),
        Index("ix_child_mother", "mother_person_id"),
        Index("ix_child_episode", "episode_id"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    person_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("person.id"), nullable=False, unique=True)
    # The owning facility: the access boundary for the child's record, set by
    # the server (the episode's facility, or the registering facility).
    facility_id: Mapped[uuid.UUID] = _fk("facility.id")
    mother_person_id: Mapped[uuid.UUID | None] = _fk("person.id", nullable=True)
    episode_id: Mapped[uuid.UUID | None] = _fk("pregnancy_episode.id", nullable=True)
    birth_order: Mapped[int | None] = mapped_column(Integer, nullable=True)  # 1, 2 ... within one birth
    birth_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    birth_date_precision: Mapped[DatePrecision] = mapped_column(
        Enum(DatePrecision, name="date_precision"), nullable=False
    )
    birth_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    source: Mapped[InfoSource] = mapped_column(Enum(InfoSource, name="info_source"), nullable=False)
    created_by_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    version: Mapped[int] = _version()

    __mapper_args__ = {"version_id_col": version}


# --- the birth event -------------------------------------------------------------------


class BirthEvent(Base, TimestampMixin):
    """The recorded birth for one pregnancy episode. A correction adds a new
    row and marks the earlier one superseded; only one is current."""

    __tablename__ = "birth_event"
    __table_args__ = (
        Index("uq_birth_event_current", "episode_id", unique=True, postgresql_where=text("superseded_at IS NULL")),
        CheckConstraint("(date_precision = 'UNKNOWN') = (occurred_on IS NULL)", name="ck_birth_event_date_precision"),
        CheckConstraint("occurred_time IS NULL OR date_precision = 'EXACT'", name="ck_birth_event_time_needs_exact_date"),
        CheckConstraint("baby_count BETWEEN 1 AND 6", name="ck_birth_event_baby_count"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    episode_id: Mapped[uuid.UUID] = _fk("pregnancy_episode.id")
    facility_id: Mapped[uuid.UUID] = _fk("facility.id")
    occurred_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    date_precision: Mapped[DatePrecision] = mapped_column(
        Enum(DatePrecision, name="date_precision", create_type=False), nullable=False
    )
    occurred_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    place: Mapped[BirthPlace] = mapped_column(Enum(BirthPlace, name="birth_place"), nullable=False)
    source: Mapped[InfoSource] = mapped_column(Enum(InfoSource, name="info_source", create_type=False), nullable=False)
    baby_count: Mapped[int] = mapped_column(Integer, nullable=False)
    # The facility's own summary, as written by staff (F021). Optional.
    facility_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    recorded_by_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    superseded_by_id: Mapped[uuid.UUID | None] = _fk("birth_event.id", nullable=True)
    correction_reason: Mapped[str | None] = mapped_column(String(200), nullable=True)
    version: Mapped[int] = _version()

    __mapper_args__ = {"version_id_col": version}


class BirthOutcomeRecord(Base, TimestampMixin):
    """One row per baby of one birth: a live birth always has its own child."""

    __tablename__ = "birth_outcome"
    __table_args__ = (
        Index("uq_birth_outcome_order", "episode_id", "baby_order", unique=True),
        CheckConstraint("(outcome = 'LIVE_BIRTH') = (child_id IS NOT NULL)", name="ck_birth_outcome_child_iff_live"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    episode_id: Mapped[uuid.UUID] = _fk("pregnancy_episode.id")
    baby_order: Mapped[int] = mapped_column(Integer, nullable=False)
    outcome: Mapped[BabyOutcome] = mapped_column(Enum(BabyOutcome, name="baby_outcome"), nullable=False)
    child_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("child.id"), nullable=True, unique=True
    )
    recorded_by_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")


# --- discharge and readmission (per subject) ---------------------------------------------


class Discharge(Base, TimestampMixin):
    """A clinician's discharge decision for one subject (F023). There are no
    metric fields: nothing measured can clear a discharge."""

    __tablename__ = "discharge"
    __table_args__ = (_one_subject("discharge"), Index("ix_discharge_child", "child_id"), Index("ix_discharge_episode", "episode_id"))

    id: Mapped[uuid.UUID] = uuid_pk()
    episode_id: Mapped[uuid.UUID | None] = _fk("pregnancy_episode.id", nullable=True)  # the mother
    child_id: Mapped[uuid.UUID | None] = _fk("child.id", nullable=True)
    facility_id: Mapped[uuid.UUID] = _fk("facility.id")
    discharged_on: Mapped[date] = mapped_column(Date, nullable=False)
    approved_by_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    responsible_clinician_staff_user_id: Mapped[uuid.UUID | None] = _fk("staff_user.id", nullable=True)
    # The instructions given, as written or as a reference to the approved
    # version. Approved wording is the doctor's (M031); nothing is generated.
    instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    instructions_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    outstanding_results: Mapped[str | None] = mapped_column(Text, nullable=True)
    teaching_acknowledged: Mapped[Answer] = mapped_column(Enum(Answer, name="yes_no_unknown"), nullable=False)
    follow_up_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    superseded_by_id: Mapped[uuid.UUID | None] = _fk("discharge.id", nullable=True)
    correction_reason: Mapped[str | None] = mapped_column(String(200), nullable=True)
    version: Mapped[int] = _version()

    __mapper_args__ = {"version_id_col": version}


class AdmissionKind(str, enum.Enum):
    READMISSION = "READMISSION"
    SPECIAL_CARE = "SPECIAL_CARE"  # neonatal special care, as supplied by the clinician


class Readmission(Base, TimestampMixin):
    """A clinician-supplied readmission or special-care event (F028). Earlier
    birth and discharge records stay exactly as they were."""

    __tablename__ = "readmission"
    __table_args__ = (
        _one_subject("readmission"),
        CheckConstraint("(date_precision = 'UNKNOWN') = (admitted_on IS NULL)", name="ck_readmission_date_precision"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    episode_id: Mapped[uuid.UUID | None] = _fk("pregnancy_episode.id", nullable=True)
    child_id: Mapped[uuid.UUID | None] = _fk("child.id", nullable=True)
    facility_id: Mapped[uuid.UUID] = _fk("facility.id")
    kind: Mapped[AdmissionKind] = mapped_column(Enum(AdmissionKind, name="admission_kind"), nullable=False)
    admitted_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    date_precision: Mapped[DatePrecision] = mapped_column(
        Enum(DatePrecision, name="date_precision", create_type=False), nullable=False
    )
    care_facility_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    source: Mapped[InfoSource] = mapped_column(Enum(InfoSource, name="info_source", create_type=False), nullable=False)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    recorded_by_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    version: Mapped[int] = _version()

    __mapper_args__ = {"version_id_col": version}


# --- reported loss and the message pause --------------------------------------------------


class LossKind(str, enum.Enum):
    MISCARRIAGE = "MISCARRIAGE"
    TERMINATION = "TERMINATION"
    STILLBIRTH = "STILLBIRTH"
    NEONATAL_DEATH = "NEONATAL_DEATH"
    UNKNOWN = "UNKNOWN"


class LossReportSource(str, enum.Enum):
    FAMILY = "FAMILY"
    STAFF = "STAFF"
    FACILITY_RECORD = "FACILITY_RECORD"
    OTHER = "OTHER"


class LossStatus(str, enum.Enum):
    REPORTED = "REPORTED"  # protective: messages are paused before any confirmation
    CONFIRMED = "CONFIRMED"  # a clinician confirmed the outcome and its source
    NOT_CONFIRMED = "NOT_CONFIRMED"  # a clinician found the report was not a loss


class LossReport(Base, TimestampMixin):
    """A reported loss for one subject (F026). No narrative is stored: only
    the kind, who reported it, from where, and the clinician's confirmation."""

    __tablename__ = "loss_report"
    __table_args__ = (
        _one_subject("loss_report"),
        Index(
            "uq_loss_report_open_per_subject",
            text("coalesce(episode_id, child_id)"),
            unique=True,
            postgresql_where=text("status = 'REPORTED'"),
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    episode_id: Mapped[uuid.UUID | None] = _fk("pregnancy_episode.id", nullable=True)
    child_id: Mapped[uuid.UUID | None] = _fk("child.id", nullable=True)
    facility_id: Mapped[uuid.UUID] = _fk("facility.id")
    reported_kind: Mapped[LossKind] = mapped_column(Enum(LossKind, name="loss_kind"), nullable=False)
    report_source: Mapped[LossReportSource] = mapped_column(Enum(LossReportSource, name="loss_report_source"), nullable=False)
    reported_by_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    reported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[LossStatus] = mapped_column(Enum(LossStatus, name="loss_status"), nullable=False)
    confirmed_kind: Mapped[LossKind | None] = mapped_column(
        Enum(LossKind, name="loss_kind", create_type=False), nullable=True
    )
    confirmation_source: Mapped[InfoSource | None] = mapped_column(
        Enum(InfoSource, name="info_source", create_type=False), nullable=True
    )
    confirmed_by_staff_user_id: Mapped[uuid.UUID | None] = _fk("staff_user.id", nullable=True)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    version: Mapped[int] = _version()

    __mapper_args__ = {"version_id_col": version}


class PauseSubject(str, enum.Enum):
    PREGNANCY = "PREGNANCY"  # messages about the pregnancy itself (antenatal)
    CHILD = "CHILD"  # messages about one child


class MessagePause(Base, TimestampMixin):
    """Pauses unsent messages about one subject (decided 2026-11-21, option
    "subject-tagged pause"). Checked when queued messages are paused and again
    inside the send transaction. Messages about the mother's own postnatal
    care and about other children are not affected."""

    __tablename__ = "message_pause"
    __table_args__ = (
        _one_subject("message_pause"),
        CheckConstraint(
            "(subject_kind = 'PREGNANCY') = (episode_id IS NOT NULL)", name="ck_message_pause_kind_matches"
        ),
        Index(
            "uq_message_pause_active",
            text("coalesce(episode_id, child_id)"),
            unique=True,
            postgresql_where=text("lifted_at IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    subject_kind: Mapped[PauseSubject] = mapped_column(Enum(PauseSubject, name="pause_subject"), nullable=False)
    episode_id: Mapped[uuid.UUID | None] = _fk("pregnancy_episode.id", nullable=True)
    child_id: Mapped[uuid.UUID | None] = _fk("child.id", nullable=True)
    facility_id: Mapped[uuid.UUID] = _fk("facility.id")
    loss_report_id: Mapped[uuid.UUID | None] = _fk("loss_report.id", nullable=True)
    paused_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Messages already handed to the provider when the pause started: these
    # may not be retractable (F026). Counted and shown, never hidden.
    in_flight_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_by_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    lifted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    lifted_by_staff_user_id: Mapped[uuid.UUID | None] = _fk("staff_user.id", nullable=True)
    lift_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    version: Mapped[int] = _version()

    __mapper_args__ = {"version_id_col": version}


# --- transfer with an accept step ----------------------------------------------------------


class TransferStatus(str, enum.Enum):
    REQUESTED = "REQUESTED"
    ACCEPTED = "ACCEPTED"
    DECLINED = "DECLINED"
    CANCELLED = "CANCELLED"


class Transfer(Base, TimestampMixin):
    """Handover of one subject to a named receiving owner at another facility
    of the same organisation (F027). Until accepted, the sending facility
    keeps the record and its open work; nothing closes silently."""

    __tablename__ = "transfer"
    __table_args__ = (
        _one_subject("transfer"),
        CheckConstraint("from_facility_id <> to_facility_id", name="ck_transfer_other_facility"),
        Index(
            "uq_transfer_pending_per_subject",
            text("coalesce(episode_id, child_id)"),
            unique=True,
            postgresql_where=text("status = 'REQUESTED'"),
        ),
        Index("ix_transfer_receiving", "to_facility_id", "status"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    episode_id: Mapped[uuid.UUID | None] = _fk("pregnancy_episode.id", nullable=True)
    child_id: Mapped[uuid.UUID | None] = _fk("child.id", nullable=True)
    from_facility_id: Mapped[uuid.UUID] = _fk("facility.id")
    to_facility_id: Mapped[uuid.UUID] = _fk("facility.id")
    receiving_owner_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    status: Mapped[TransferStatus] = mapped_column(Enum(TransferStatus, name="transfer_status"), nullable=False)
    requested_by_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    # The actual movement date, if known, and where that date came from.
    moved_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    moved_on_source: Mapped[InfoSource] = mapped_column(
        Enum(InfoSource, name="info_source", create_type=False), nullable=False
    )
    # How the sending team agreed the handover (e.g. phone call). Short, no clinical detail.
    handover_note: Mapped[str | None] = mapped_column(String(300), nullable=True)
    responded_by_staff_user_id: Mapped[uuid.UUID | None] = _fk("staff_user.id", nullable=True)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    decline_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    moved_task_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    moved_contact_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    version: Mapped[int] = _version()

    __mapper_args__ = {"version_id_col": version}


# --- postnatal and newborn follow-up -------------------------------------------------------


class FollowUpContactType(str, enum.Enum):
    HOME_VISIT = "HOME_VISIT"
    CLINIC_VISIT = "CLINIC_VISIT"
    PHONE = "PHONE"
    ASSISTED = "ASSISTED"


class ContactStatus(str, enum.Enum):
    PLANNED = "PLANNED"
    COMPLETED = "COMPLETED"
    MISSED = "MISSED"
    CANCELLED = "CANCELLED"


class CompletionSource(str, enum.Enum):
    IN_PERSON = "IN_PERSON"
    PHONE = "PHONE"
    FAMILY_REPORT = "FAMILY_REPORT"
    OTHER = "OTHER"


class FollowUpContact(Base, TimestampMixin):
    """One planned postnatal or newborn contact (F024). Dates are entered by
    staff from the locally approved schedule; the app proposes none."""

    __tablename__ = "follow_up_contact"
    __table_args__ = (
        _one_subject("follow_up_contact"),
        CheckConstraint(
            "(status = 'COMPLETED') = (completed_on IS NOT NULL AND completion_source IS NOT NULL)",
            name="ck_follow_up_contact_completion",
        ),
        Index("ix_follow_up_contact_owner", "owner_staff_user_id", "status"),
        Index("ix_follow_up_contact_child", "child_id"),
        Index("ix_follow_up_contact_episode", "episode_id"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    episode_id: Mapped[uuid.UUID | None] = _fk("pregnancy_episode.id", nullable=True)  # the mother
    child_id: Mapped[uuid.UUID | None] = _fk("child.id", nullable=True)
    facility_id: Mapped[uuid.UUID] = _fk("facility.id")
    label: Mapped[str] = mapped_column(String(100), nullable=False)  # e.g. as named in the local plan
    contact_type: Mapped[FollowUpContactType] = mapped_column(Enum(FollowUpContactType, name="follow_up_contact_type"), nullable=False)
    planned_on: Mapped[date] = mapped_column(Date, nullable=False)
    owner_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    backup_staff_user_id: Mapped[uuid.UUID | None] = _fk("staff_user.id", nullable=True)
    status: Mapped[ContactStatus] = mapped_column(Enum(ContactStatus, name="contact_status"), nullable=False)
    completed_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    completion_source: Mapped[CompletionSource | None] = mapped_column(
        Enum(CompletionSource, name="completion_source"), nullable=True
    )
    outcome_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    status_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_by_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    updated_by_staff_user_id: Mapped[uuid.UUID | None] = _fk("staff_user.id", nullable=True)
    version: Mapped[int] = _version()

    __mapper_args__ = {"version_id_col": version}


# --- private concerns and family-planning notes -------------------------------------------


class ConcernCategory(str, enum.Enum):
    RECOVERY = "RECOVERY"
    FEEDING = "FEEDING"
    WELLBEING = "WELLBEING"
    SAFETY = "SAFETY"
    OTHER = "OTHER"


class SafeContact(str, enum.Enum):
    CALL_THIS_NUMBER = "CALL_THIS_NUMBER"
    IN_PERSON_ONLY = "IN_PERSON_ONLY"
    NO_PHONE_CONTACT = "NO_PHONE_CONTACT"
    ASK_AT_NEXT_VISIT = "ASK_AT_NEXT_VISIT"


class ConcernStatus(str, enum.Enum):
    OPEN = "OPEN"
    CLOSED = "CLOSED"


class PrivateConcern(Base, TimestampMixin):
    """A private wellbeing or safety concern routed to one authorised person
    (F025). No score, no interpretation, never shown to a caregiver."""

    __tablename__ = "private_concern"
    __table_args__ = (
        CheckConstraint("(status = 'CLOSED') = (closed_at IS NOT NULL)", name="ck_private_concern_closed"),
        Index("ix_private_concern_owner", "owner_staff_user_id", "status"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    person_id: Mapped[uuid.UUID] = _fk("person.id")  # whose concern (mother)
    episode_id: Mapped[uuid.UUID | None] = _fk("pregnancy_episode.id", nullable=True)
    facility_id: Mapped[uuid.UUID] = _fk("facility.id")
    category: Mapped[ConcernCategory] = mapped_column(Enum(ConcernCategory, name="concern_category"), nullable=False)
    text: Mapped[str | None] = mapped_column(Text, nullable=True)
    safe_contact: Mapped[SafeContact] = mapped_column(Enum(SafeContact, name="safe_contact"), nullable=False)
    owner_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    status: Mapped[ConcernStatus] = mapped_column(Enum(ConcernStatus, name="concern_status"), nullable=False)
    outcome: Mapped[str | None] = mapped_column(String(64), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    recorded_by_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")
    version: Mapped[int] = _version()

    __mapper_args__ = {"version_id_col": version}


class FamilyPlanningNote(Base, TimestampMixin):
    """An administrative note that family planning was discussed and what the
    mother chose to record (W4-B3). The app offers no options or advice."""

    __tablename__ = "family_planning_note"

    id: Mapped[uuid.UUID] = uuid_pk()
    episode_id: Mapped[uuid.UUID] = _fk("pregnancy_episode.id")
    facility_id: Mapped[uuid.UUID] = _fk("facility.id")
    discussed_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    note: Mapped[str] = mapped_column(Text, nullable=False)
    recorded_by_staff_user_id: Mapped[uuid.UUID] = _fk("staff_user.id")

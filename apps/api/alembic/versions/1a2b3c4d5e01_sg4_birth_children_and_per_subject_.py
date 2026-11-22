"""SG4: birth, children and per-subject events (W4-A1, W4-A3, W4-A4, W4-B3)

Revision ID: 1a2b3c4d5e01
Revises: b7c3e9d1f2a4
Create Date: 2026-11-21

Adds the child as its own subject (a person plus a child record with an
optional mother link and optional pregnancy episode), the birth event and one
outcome row per baby, and per-subject discharge, readmission, reported loss,
message pause, transfer with an accept step, postnatal/newborn follow-up
contacts, private concerns and family-planning notes.

Changes to existing tables are additive: `care_task` may now be about a
child (episode_id becomes nullable, with a check that exactly one subject is
set), and `outbox_message` records what each message is about. Existing
messages linked to an appointment are tagged PREGNANCY; all others MOTHER.
No existing row is deleted or rewritten otherwise.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pg

from app.core.migration_helpers import APPEND_ONLY, NO_DELETE, grant_app_role

revision: str = "1a2b3c4d5e01"
down_revision: str | None = "b7c3e9d1f2a4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ENUMS: dict[str, tuple[str, ...]] = {
    "date_precision": ("EXACT", "APPROXIMATE", "UNKNOWN"),
    "birth_place": ("THIS_FACILITY", "OTHER_FACILITY", "HOME", "IN_TRANSIT", "OTHER", "UNKNOWN"),
    "info_source": (
        "FACILITY_RECORD",
        "STAFF_OBSERVED",
        "MCP_CARD",
        "FAMILY_REPORT",
        "OTHER_RECORD",
        "UNKNOWN",
    ),
    "concern_category": ("RECOVERY", "FEEDING", "WELLBEING", "SAFETY", "OTHER"),
    "safe_contact": ("CALL_THIS_NUMBER", "IN_PERSON_ONLY", "NO_PHONE_CONTACT", "ASK_AT_NEXT_VISIT"),
    "concern_status": ("OPEN", "CLOSED"),
    "baby_outcome": ("LIVE_BIRTH", "STILLBIRTH", "UNKNOWN"),
    "yes_no_unknown": ("YES", "NO", "UNKNOWN"),
    "follow_up_contact_type": ("HOME_VISIT", "CLINIC_VISIT", "PHONE", "ASSISTED"),
    "contact_status": ("PLANNED", "COMPLETED", "MISSED", "CANCELLED"),
    "completion_source": ("IN_PERSON", "PHONE", "FAMILY_REPORT", "OTHER"),
    "loss_kind": ("MISCARRIAGE", "TERMINATION", "STILLBIRTH", "NEONATAL_DEATH", "UNKNOWN"),
    "loss_report_source": ("FAMILY", "STAFF", "FACILITY_RECORD", "OTHER"),
    "loss_status": ("REPORTED", "CONFIRMED", "NOT_CONFIRMED"),
    "admission_kind": ("READMISSION", "SPECIAL_CARE"),
    "transfer_status": ("REQUESTED", "ACCEPTED", "DECLINED", "CANCELLED"),
    "pause_subject": ("PREGNANCY", "CHILD"),
    "message_subject": ("PREGNANCY", "MOTHER", "CHILD"),
}

GRANTS: dict[str, tuple[str, ...]] = {
    "child": NO_DELETE,
    "birth_event": NO_DELETE,  # corrected by superseding
    "birth_outcome": APPEND_ONLY,
    "discharge": NO_DELETE,  # corrected by superseding
    "readmission": NO_DELETE,
    "loss_report": NO_DELETE,
    "message_pause": NO_DELETE,  # lifted, never deleted
    "transfer": NO_DELETE,
    "follow_up_contact": NO_DELETE,
    "private_concern": NO_DELETE,
    "family_planning_note": APPEND_ONLY,
}


def _e(name: str) -> pg.ENUM:
    return pg.ENUM(*ENUMS[name], name=name, create_type=False)


def upgrade() -> None:
    bind = op.get_bind()
    # A new enum value must be committed before an index predicate can use it.
    with op.get_context().autocommit_block():
        op.execute("ALTER TYPE task_kind ADD VALUE IF NOT EXISTS 'MISSED_CONTACT'")
    for name, values in ENUMS.items():
        pg.ENUM(*values, name=name).create(bind, checkfirst=False)

    op.create_table(
        "birth_event",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("episode_id", sa.UUID(), nullable=False),
        sa.Column("facility_id", sa.UUID(), nullable=False),
        sa.Column("occurred_on", sa.Date(), nullable=True),
        sa.Column("date_precision", _e("date_precision"), nullable=False),
        sa.Column("occurred_time", sa.Time(), nullable=True),
        sa.Column("place", _e("birth_place"), nullable=False),
        sa.Column("source", _e("info_source"), nullable=False),
        sa.Column("baby_count", sa.Integer(), nullable=False),
        sa.Column("facility_summary", sa.Text(), nullable=True),
        sa.Column("recorded_by_staff_user_id", sa.UUID(), nullable=False),
        sa.Column("superseded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("superseded_by_id", sa.UUID(), nullable=True),
        sa.Column("correction_reason", sa.String(length=200), nullable=True),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "(date_precision = 'UNKNOWN') = (occurred_on IS NULL)",
            name="ck_birth_event_date_precision",
        ),
        sa.CheckConstraint(
            "occurred_time IS NULL OR date_precision = 'EXACT'",
            name="ck_birth_event_time_needs_exact_date",
        ),
        sa.CheckConstraint("baby_count BETWEEN 1 AND 6", name="ck_birth_event_baby_count"),
        sa.ForeignKeyConstraint(
            ["episode_id"],
            ["pregnancy_episode.id"],
        ),
        sa.ForeignKeyConstraint(
            ["facility_id"],
            ["facility.id"],
        ),
        sa.ForeignKeyConstraint(
            ["recorded_by_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.ForeignKeyConstraint(
            ["superseded_by_id"],
            ["birth_event.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "uq_birth_event_current",
        "birth_event",
        ["episode_id"],
        unique=True,
        postgresql_where=sa.text("superseded_at IS NULL"),
    )
    op.create_table(
        "child",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("person_id", sa.UUID(), nullable=False),
        sa.Column("facility_id", sa.UUID(), nullable=False),
        sa.Column("mother_person_id", sa.UUID(), nullable=True),
        sa.Column("episode_id", sa.UUID(), nullable=True),
        sa.Column("birth_order", sa.Integer(), nullable=True),
        sa.Column("birth_date", sa.Date(), nullable=True),
        sa.Column("birth_date_precision", _e("date_precision"), nullable=False),
        sa.Column("birth_time", sa.Time(), nullable=True),
        sa.Column("source", _e("info_source"), nullable=False),
        sa.Column("created_by_staff_user_id", sa.UUID(), nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "(birth_date_precision = 'UNKNOWN') = (birth_date IS NULL)",
            name="ck_child_birth_date_precision",
        ),
        sa.CheckConstraint(
            "birth_time IS NULL OR birth_date_precision = 'EXACT'",
            name="ck_child_time_needs_exact_date",
        ),
        sa.CheckConstraint(
            "birth_order IS NULL OR birth_order BETWEEN 1 AND 6", name="ck_child_birth_order"
        ),
        sa.ForeignKeyConstraint(
            ["created_by_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.ForeignKeyConstraint(
            ["episode_id"],
            ["pregnancy_episode.id"],
        ),
        sa.ForeignKeyConstraint(
            ["facility_id"],
            ["facility.id"],
        ),
        sa.ForeignKeyConstraint(
            ["mother_person_id"],
            ["person.id"],
        ),
        sa.ForeignKeyConstraint(
            ["person_id"],
            ["person.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("person_id"),
    )
    op.create_index("ix_child_episode", "child", ["episode_id"], unique=False)
    op.create_index("ix_child_mother", "child", ["mother_person_id"], unique=False)
    op.create_table(
        "family_planning_note",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("episode_id", sa.UUID(), nullable=False),
        sa.Column("facility_id", sa.UUID(), nullable=False),
        sa.Column("discussed_on", sa.Date(), nullable=True),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("recorded_by_staff_user_id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["episode_id"],
            ["pregnancy_episode.id"],
        ),
        sa.ForeignKeyConstraint(
            ["facility_id"],
            ["facility.id"],
        ),
        sa.ForeignKeyConstraint(
            ["recorded_by_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "private_concern",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("person_id", sa.UUID(), nullable=False),
        sa.Column("episode_id", sa.UUID(), nullable=True),
        sa.Column("facility_id", sa.UUID(), nullable=False),
        sa.Column("category", _e("concern_category"), nullable=False),
        sa.Column("text", sa.Text(), nullable=True),
        sa.Column("safe_contact", _e("safe_contact"), nullable=False),
        sa.Column("owner_staff_user_id", sa.UUID(), nullable=False),
        sa.Column("status", _e("concern_status"), nullable=False),
        sa.Column("outcome", sa.String(length=64), nullable=True),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("recorded_by_staff_user_id", sa.UUID(), nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "(status = 'CLOSED') = (closed_at IS NOT NULL)", name="ck_private_concern_closed"
        ),
        sa.ForeignKeyConstraint(
            ["episode_id"],
            ["pregnancy_episode.id"],
        ),
        sa.ForeignKeyConstraint(
            ["facility_id"],
            ["facility.id"],
        ),
        sa.ForeignKeyConstraint(
            ["owner_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.ForeignKeyConstraint(
            ["person_id"],
            ["person.id"],
        ),
        sa.ForeignKeyConstraint(
            ["recorded_by_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_private_concern_owner",
        "private_concern",
        ["owner_staff_user_id", "status"],
        unique=False,
    )
    op.create_table(
        "birth_outcome",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("episode_id", sa.UUID(), nullable=False),
        sa.Column("baby_order", sa.Integer(), nullable=False),
        sa.Column("outcome", _e("baby_outcome"), nullable=False),
        sa.Column("child_id", sa.UUID(), nullable=True),
        sa.Column("recorded_by_staff_user_id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "(outcome = 'LIVE_BIRTH') = (child_id IS NOT NULL)",
            name="ck_birth_outcome_child_iff_live",
        ),
        sa.ForeignKeyConstraint(
            ["child_id"],
            ["child.id"],
        ),
        sa.ForeignKeyConstraint(
            ["episode_id"],
            ["pregnancy_episode.id"],
        ),
        sa.ForeignKeyConstraint(
            ["recorded_by_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("child_id"),
    )
    op.create_index(
        "uq_birth_outcome_order", "birth_outcome", ["episode_id", "baby_order"], unique=True
    )
    op.create_table(
        "discharge",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("episode_id", sa.UUID(), nullable=True),
        sa.Column("child_id", sa.UUID(), nullable=True),
        sa.Column("facility_id", sa.UUID(), nullable=False),
        sa.Column("discharged_on", sa.Date(), nullable=False),
        sa.Column("approved_by_staff_user_id", sa.UUID(), nullable=False),
        sa.Column("responsible_clinician_staff_user_id", sa.UUID(), nullable=True),
        sa.Column("instructions", sa.Text(), nullable=True),
        sa.Column("instructions_version", sa.String(length=50), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("outstanding_results", sa.Text(), nullable=True),
        sa.Column("teaching_acknowledged", _e("yes_no_unknown"), nullable=False),
        sa.Column("follow_up_note", sa.Text(), nullable=True),
        sa.Column("superseded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("superseded_by_id", sa.UUID(), nullable=True),
        sa.Column("correction_reason", sa.String(length=200), nullable=True),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "num_nonnulls(episode_id, child_id) = 1", name="ck_discharge_one_subject"
        ),
        sa.ForeignKeyConstraint(
            ["approved_by_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.ForeignKeyConstraint(
            ["child_id"],
            ["child.id"],
        ),
        sa.ForeignKeyConstraint(
            ["episode_id"],
            ["pregnancy_episode.id"],
        ),
        sa.ForeignKeyConstraint(
            ["facility_id"],
            ["facility.id"],
        ),
        sa.ForeignKeyConstraint(
            ["responsible_clinician_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.ForeignKeyConstraint(
            ["superseded_by_id"],
            ["discharge.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_discharge_child", "discharge", ["child_id"], unique=False)
    op.create_index("ix_discharge_episode", "discharge", ["episode_id"], unique=False)
    op.create_table(
        "follow_up_contact",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("episode_id", sa.UUID(), nullable=True),
        sa.Column("child_id", sa.UUID(), nullable=True),
        sa.Column("facility_id", sa.UUID(), nullable=False),
        sa.Column("label", sa.String(length=100), nullable=False),
        sa.Column("contact_type", _e("follow_up_contact_type"), nullable=False),
        sa.Column("planned_on", sa.Date(), nullable=False),
        sa.Column("owner_staff_user_id", sa.UUID(), nullable=False),
        sa.Column("backup_staff_user_id", sa.UUID(), nullable=True),
        sa.Column("status", _e("contact_status"), nullable=False),
        sa.Column("completed_on", sa.Date(), nullable=True),
        sa.Column("completion_source", _e("completion_source"), nullable=True),
        sa.Column("outcome_note", sa.Text(), nullable=True),
        sa.Column("status_reason", sa.String(length=64), nullable=True),
        sa.Column("created_by_staff_user_id", sa.UUID(), nullable=False),
        sa.Column("updated_by_staff_user_id", sa.UUID(), nullable=True),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "(status = 'COMPLETED') = (completed_on IS NOT NULL AND completion_source IS NOT NULL)",
            name="ck_follow_up_contact_completion",
        ),
        sa.CheckConstraint(
            "num_nonnulls(episode_id, child_id) = 1", name="ck_follow_up_contact_one_subject"
        ),
        sa.ForeignKeyConstraint(
            ["backup_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.ForeignKeyConstraint(
            ["child_id"],
            ["child.id"],
        ),
        sa.ForeignKeyConstraint(
            ["created_by_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.ForeignKeyConstraint(
            ["episode_id"],
            ["pregnancy_episode.id"],
        ),
        sa.ForeignKeyConstraint(
            ["facility_id"],
            ["facility.id"],
        ),
        sa.ForeignKeyConstraint(
            ["owner_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.ForeignKeyConstraint(
            ["updated_by_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_follow_up_contact_child", "follow_up_contact", ["child_id"], unique=False)
    op.create_index(
        "ix_follow_up_contact_episode", "follow_up_contact", ["episode_id"], unique=False
    )
    op.create_index(
        "ix_follow_up_contact_owner",
        "follow_up_contact",
        ["owner_staff_user_id", "status"],
        unique=False,
    )
    op.create_table(
        "loss_report",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("episode_id", sa.UUID(), nullable=True),
        sa.Column("child_id", sa.UUID(), nullable=True),
        sa.Column("facility_id", sa.UUID(), nullable=False),
        sa.Column("reported_kind", _e("loss_kind"), nullable=False),
        sa.Column("report_source", _e("loss_report_source"), nullable=False),
        sa.Column("reported_by_staff_user_id", sa.UUID(), nullable=False),
        sa.Column("reported_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", _e("loss_status"), nullable=False),
        sa.Column("confirmed_kind", _e("loss_kind"), nullable=True),
        sa.Column("confirmation_source", _e("info_source"), nullable=True),
        sa.Column("confirmed_by_staff_user_id", sa.UUID(), nullable=True),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "num_nonnulls(episode_id, child_id) = 1", name="ck_loss_report_one_subject"
        ),
        sa.ForeignKeyConstraint(
            ["child_id"],
            ["child.id"],
        ),
        sa.ForeignKeyConstraint(
            ["confirmed_by_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.ForeignKeyConstraint(
            ["episode_id"],
            ["pregnancy_episode.id"],
        ),
        sa.ForeignKeyConstraint(
            ["facility_id"],
            ["facility.id"],
        ),
        sa.ForeignKeyConstraint(
            ["reported_by_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "uq_loss_report_open_per_subject",
        "loss_report",
        [sa.text("coalesce(episode_id, child_id)")],
        unique=True,
        postgresql_where=sa.text("status = 'REPORTED'"),
    )
    op.create_table(
        "readmission",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("episode_id", sa.UUID(), nullable=True),
        sa.Column("child_id", sa.UUID(), nullable=True),
        sa.Column("facility_id", sa.UUID(), nullable=False),
        sa.Column("kind", _e("admission_kind"), nullable=False),
        sa.Column("admitted_on", sa.Date(), nullable=True),
        sa.Column("date_precision", _e("date_precision"), nullable=False),
        sa.Column("care_facility_name", sa.String(length=200), nullable=True),
        sa.Column("source", _e("info_source"), nullable=False),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("recorded_by_staff_user_id", sa.UUID(), nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "(date_precision = 'UNKNOWN') = (admitted_on IS NULL)",
            name="ck_readmission_date_precision",
        ),
        sa.CheckConstraint(
            "num_nonnulls(episode_id, child_id) = 1", name="ck_readmission_one_subject"
        ),
        sa.ForeignKeyConstraint(
            ["child_id"],
            ["child.id"],
        ),
        sa.ForeignKeyConstraint(
            ["episode_id"],
            ["pregnancy_episode.id"],
        ),
        sa.ForeignKeyConstraint(
            ["facility_id"],
            ["facility.id"],
        ),
        sa.ForeignKeyConstraint(
            ["recorded_by_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "transfer",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("episode_id", sa.UUID(), nullable=True),
        sa.Column("child_id", sa.UUID(), nullable=True),
        sa.Column("from_facility_id", sa.UUID(), nullable=False),
        sa.Column("to_facility_id", sa.UUID(), nullable=False),
        sa.Column("receiving_owner_staff_user_id", sa.UUID(), nullable=False),
        sa.Column("status", _e("transfer_status"), nullable=False),
        sa.Column("requested_by_staff_user_id", sa.UUID(), nullable=False),
        sa.Column("moved_on", sa.Date(), nullable=True),
        sa.Column("moved_on_source", _e("info_source"), nullable=False),
        sa.Column("handover_note", sa.String(length=300), nullable=True),
        sa.Column("responded_by_staff_user_id", sa.UUID(), nullable=True),
        sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decline_reason", sa.String(length=64), nullable=True),
        sa.Column("moved_task_count", sa.Integer(), nullable=True),
        sa.Column("moved_contact_count", sa.Integer(), nullable=True),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("from_facility_id <> to_facility_id", name="ck_transfer_other_facility"),
        sa.CheckConstraint(
            "num_nonnulls(episode_id, child_id) = 1", name="ck_transfer_one_subject"
        ),
        sa.ForeignKeyConstraint(
            ["child_id"],
            ["child.id"],
        ),
        sa.ForeignKeyConstraint(
            ["episode_id"],
            ["pregnancy_episode.id"],
        ),
        sa.ForeignKeyConstraint(
            ["from_facility_id"],
            ["facility.id"],
        ),
        sa.ForeignKeyConstraint(
            ["receiving_owner_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.ForeignKeyConstraint(
            ["requested_by_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.ForeignKeyConstraint(
            ["responded_by_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.ForeignKeyConstraint(
            ["to_facility_id"],
            ["facility.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_transfer_receiving", "transfer", ["to_facility_id", "status"], unique=False)
    op.create_index(
        "uq_transfer_pending_per_subject",
        "transfer",
        [sa.text("coalesce(episode_id, child_id)")],
        unique=True,
        postgresql_where=sa.text("status = 'REQUESTED'"),
    )
    op.create_table(
        "message_pause",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("subject_kind", _e("pause_subject"), nullable=False),
        sa.Column("episode_id", sa.UUID(), nullable=True),
        sa.Column("child_id", sa.UUID(), nullable=True),
        sa.Column("facility_id", sa.UUID(), nullable=False),
        sa.Column("loss_report_id", sa.UUID(), nullable=True),
        sa.Column("paused_count", sa.Integer(), nullable=False),
        sa.Column("in_flight_count", sa.Integer(), nullable=False),
        sa.Column("created_by_staff_user_id", sa.UUID(), nullable=False),
        sa.Column("lifted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("lifted_by_staff_user_id", sa.UUID(), nullable=True),
        sa.Column("lift_reason", sa.String(length=64), nullable=True),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "(subject_kind = 'PREGNANCY') = (episode_id IS NOT NULL)",
            name="ck_message_pause_kind_matches",
        ),
        sa.CheckConstraint(
            "num_nonnulls(episode_id, child_id) = 1", name="ck_message_pause_one_subject"
        ),
        sa.ForeignKeyConstraint(
            ["child_id"],
            ["child.id"],
        ),
        sa.ForeignKeyConstraint(
            ["created_by_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.ForeignKeyConstraint(
            ["episode_id"],
            ["pregnancy_episode.id"],
        ),
        sa.ForeignKeyConstraint(
            ["facility_id"],
            ["facility.id"],
        ),
        sa.ForeignKeyConstraint(
            ["lifted_by_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.ForeignKeyConstraint(
            ["loss_report_id"],
            ["loss_report.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "uq_message_pause_active",
        "message_pause",
        [sa.text("coalesce(episode_id, child_id)")],
        unique=True,
        postgresql_where=sa.text("lifted_at IS NULL"),
    )
    op.add_column("care_task", sa.Column("child_id", sa.UUID(), nullable=True))
    op.alter_column("care_task", "episode_id", existing_type=sa.UUID(), nullable=True)
    op.create_index(
        "uq_care_task_one_per_missed_contact",
        "care_task",
        ["source_record_id"],
        unique=True,
        postgresql_where=sa.text("kind = 'MISSED_CONTACT'"),
    )
    op.create_foreign_key("fk_care_task_child", "care_task", "child", ["child_id"], ["id"])
    op.add_column(
        "outbox_message",
        sa.Column("subject_kind", _e("message_subject"), server_default="MOTHER", nullable=False),
    )
    op.add_column("outbox_message", sa.Column("subject_episode_id", sa.UUID(), nullable=True))
    op.add_column("outbox_message", sa.Column("subject_child_id", sa.UUID(), nullable=True))
    op.create_foreign_key(
        "fk_outbox_subject_child", "outbox_message", "child", ["subject_child_id"], ["id"]
    )
    op.create_foreign_key(
        "fk_outbox_subject_episode",
        "outbox_message",
        "pregnancy_episode",
        ["subject_episode_id"],
        ["id"],
    )

    # T014: a task is about the mother's episode or one child, never both.
    op.create_check_constraint(
        "ck_care_task_one_subject", "care_task", "num_nonnulls(episode_id, child_id) = 1"
    )
    # Existing messages: a reminder for an (antenatal) appointment is about the
    # pregnancy; everything else so far is about the mother herself.
    op.execute(
        "UPDATE outbox_message m SET subject_kind = 'PREGNANCY', subject_episode_id = a.episode_id"
        " FROM appointment a WHERE m.appointment_id = a.id"
    )
    op.create_check_constraint(
        "ck_outbox_subject_named",
        "outbox_message",
        "(subject_kind <> 'CHILD' OR subject_child_id IS NOT NULL)"
        " AND (subject_kind <> 'PREGNANCY' OR subject_episode_id IS NOT NULL)",
    )
    op.create_index("ix_outbox_subject_child", "outbox_message", ["subject_child_id", "status"])
    op.create_index("ix_outbox_subject_episode", "outbox_message", ["subject_episode_id", "status"])

    for table, rights in GRANTS.items():
        grant_app_role(table, rights)


def downgrade() -> None:
    # Local/disposable databases only: rows about children cannot survive
    # without the child table. The MISSED_CONTACT enum value stays (PostgreSQL
    # cannot drop an enum value); nothing uses it after this downgrade.
    op.drop_index("ix_outbox_subject_episode", table_name="outbox_message")
    op.drop_index("ix_outbox_subject_child", table_name="outbox_message")
    op.drop_constraint("ck_outbox_subject_named", "outbox_message", type_="check")
    op.drop_constraint("ck_care_task_one_subject", "care_task", type_="check")
    op.execute("DELETE FROM care_task WHERE child_id IS NOT NULL")
    op.execute("DELETE FROM care_task WHERE kind = 'MISSED_CONTACT'")
    op.drop_constraint("fk_outbox_subject_episode", "outbox_message", type_="foreignkey")
    op.drop_constraint("fk_outbox_subject_child", "outbox_message", type_="foreignkey")
    op.drop_column("outbox_message", "subject_child_id")
    op.drop_column("outbox_message", "subject_episode_id")
    op.drop_column("outbox_message", "subject_kind")
    op.drop_constraint("fk_care_task_child", "care_task", type_="foreignkey")
    op.drop_index(
        "uq_care_task_one_per_missed_contact",
        table_name="care_task",
        postgresql_where=sa.text("kind = 'MISSED_CONTACT'"),
    )
    op.alter_column("care_task", "episode_id", existing_type=sa.UUID(), nullable=False)
    op.drop_column("care_task", "child_id")
    op.drop_index(
        "uq_message_pause_active",
        table_name="message_pause",
        postgresql_where=sa.text("lifted_at IS NULL"),
    )
    op.drop_table("message_pause")
    op.drop_index(
        "uq_transfer_pending_per_subject",
        table_name="transfer",
        postgresql_where=sa.text("status = 'REQUESTED'"),
    )
    op.drop_index("ix_transfer_receiving", table_name="transfer")
    op.drop_table("transfer")
    op.drop_table("readmission")
    op.drop_index(
        "uq_loss_report_open_per_subject",
        table_name="loss_report",
        postgresql_where=sa.text("status = 'REPORTED'"),
    )
    op.drop_table("loss_report")
    op.drop_index("ix_follow_up_contact_owner", table_name="follow_up_contact")
    op.drop_index("ix_follow_up_contact_episode", table_name="follow_up_contact")
    op.drop_index("ix_follow_up_contact_child", table_name="follow_up_contact")
    op.drop_table("follow_up_contact")
    op.drop_index("ix_discharge_episode", table_name="discharge")
    op.drop_index("ix_discharge_child", table_name="discharge")
    op.drop_table("discharge")
    op.drop_index("uq_birth_outcome_order", table_name="birth_outcome")
    op.drop_table("birth_outcome")
    op.drop_index("ix_private_concern_owner", table_name="private_concern")
    op.drop_table("private_concern")
    op.drop_table("family_planning_note")
    op.drop_index("ix_child_mother", table_name="child")
    op.drop_index("ix_child_episode", table_name="child")
    op.drop_table("child")
    op.drop_index(
        "uq_birth_event_current",
        table_name="birth_event",
        postgresql_where=sa.text("superseded_at IS NULL"),
    )
    op.drop_table("birth_event")
    bind = op.get_bind()
    for name in ENUMS:
        pg.ENUM(name=name).drop(bind, checkfirst=False)

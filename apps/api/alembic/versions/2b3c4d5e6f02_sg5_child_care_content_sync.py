"""SG5 part 1: child care, guardians, content versions, offline sync (W5-A1..A4)

Revision ID: 2b3c4d5e6f02
Revises: 1a2b3c4d5e01
Create Date: 2026-11-21

Adds the clinician-approved, versioned child plan and its vaccine doses
(planned / administered here / reported / unknown, with source, evidence and
verification; one live row per child, vaccine and dose), raw child
measurements, reported milestones, child referrals, guardian links with an
authority status, content versions (text/audio, language review, approval,
publish/withdraw, expiry), and the offline visit-draft sync ledger
(one row per client operation ID) with conflicts kept for human review.

Changes to existing tables are additive and nullable:
`outbox_message.content_version_id` and `pregnancy_episode.closure_reason`.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pg

from app.core.migration_helpers import APPEND_ONLY, NO_DELETE, grant_app_role

revision: str = "2b3c4d5e6f02"
down_revision: str | None = "1a2b3c4d5e01"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Created by 1a2b3c4d5e01; reused here.
EXISTING = {"date_precision"}

ENUMS: dict[str, tuple[str, ...]] = {
    "content_status": ("DRAFT", "APPROVED", "PUBLISHED", "SUPERSEDED", "WITHDRAWN"),
    "measurement_kind": ("WEIGHT", "LENGTH_HEIGHT", "HEAD_CIRCUMFERENCE", "MUAC", "OTHER"),
    "measurement_source": ("MEASURED_HERE", "ANGANWADI", "OUTSIDE_RECORD", "FAMILY_REPORT"),
    "milestone_observation": ("REPORTED_SEEN", "REPORTED_NOT_YET", "UNKNOWN"),
    "child_plan_status": ("ACTIVE", "SUPERSEDED"),
    "child_referral_status": ("SENT", "CONTACTED", "ATTENDED", "ADVICE_RECEIVED", "CLOSED"),
    "guardian_relationship": (
        "MOTHER",
        "FATHER",
        "GRANDPARENT",
        "OTHER_RELATIVE",
        "LEGAL_GUARDIAN",
        "OTHER",
    ),
    "guardian_status": ("UNVERIFIED", "VERIFIED", "REVOKED"),
    "guardian_evidence": ("KNOWN_IN_PERSON", "ID_DOCUMENT", "MCP_CARD", "OFFICIAL_ORDER", "OTHER"),
    "sync_result": ("APPLIED", "CONFLICT", "REJECTED"),
    "dose_status": ("PLANNED", "ADMINISTERED", "REPORTED", "UNKNOWN", "CANCELLED"),
    "date_precision": ("EXACT", "APPROXIMATE", "UNKNOWN"),
    "dose_source": ("GIVEN_HERE", "OUTSIDE", "UNKNOWN"),
    "dose_evidence": ("MCP_CARD", "OFFICIAL_RECORD", "FAMILY_VERBAL", "NONE"),
    "dose_verification": ("UNVERIFIED", "VERIFIED", "NOT_APPLICABLE"),
    "sync_conflict_status": ("OPEN", "APPLIED", "DISCARDED"),
}

GRANTS: dict[str, tuple[str, ...]] = {
    "child_plan": NO_DELETE,  # superseded, never deleted
    "vaccine_dose": NO_DELETE,  # marked in error or cancelled, never deleted
    "child_measurement": NO_DELETE,  # superseded on correction
    "child_milestone": APPEND_ONLY,
    "child_referral": NO_DELETE,
    "guardian_link": NO_DELETE,  # revoked, never deleted
    "content_version": NO_DELETE,  # withdrawn, never deleted
    "sync_operation": APPEND_ONLY,  # the once-per-operation ledger
    "sync_conflict": NO_DELETE,
}


def _e(name: str) -> pg.ENUM:
    return pg.ENUM(*ENUMS[name], name=name, create_type=False)


def upgrade() -> None:
    bind = op.get_bind()
    for name, values in ENUMS.items():
        if name not in EXISTING:
            pg.ENUM(*values, name=name).create(bind, checkfirst=False)

    op.create_table(
        "content_version",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("organization_id", sa.UUID(), nullable=False),
        sa.Column("topic", sa.String(length=120), nullable=False),
        sa.Column("stage", sa.String(length=60), nullable=False),
        sa.Column("language", sa.String(length=10), nullable=False),
        sa.Column("version_label", sa.String(length=30), nullable=False),
        sa.Column("body_text", sa.Text(), nullable=False),
        sa.Column("audio_reference", sa.String(length=300), nullable=True),
        sa.Column("audio_language", sa.String(length=10), nullable=True),
        sa.Column("source", sa.String(length=300), nullable=False),
        sa.Column("status", _e("content_status"), nullable=False),
        sa.Column("created_by_staff_user_id", sa.UUID(), nullable=False),
        sa.Column("language_reviewed_by_staff_user_id", sa.UUID(), nullable=True),
        sa.Column("language_reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approved_by_staff_user_id", sa.UUID(), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_due_on", sa.Date(), nullable=True),
        sa.Column("expires_on", sa.Date(), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("published_by_staff_user_id", sa.UUID(), nullable=True),
        sa.Column("withdrawn_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("withdrawn_by_staff_user_id", sa.UUID(), nullable=True),
        sa.Column("withdraw_reason", sa.String(length=64), nullable=True),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "(status = 'WITHDRAWN') = (withdrawn_at IS NOT NULL)", name="ck_content_withdrawn"
        ),
        sa.CheckConstraint(
            "status NOT IN ('APPROVED', 'PUBLISHED', 'SUPERSEDED', 'WITHDRAWN') OR (approved_by_staff_user_id IS NOT NULL AND language_reviewed_by_staff_user_id IS NOT NULL)",
            name="ck_content_approved_and_reviewed",
        ),
        sa.CheckConstraint(
            "audio_reference IS NULL OR audio_language = language",
            name="ck_content_audio_matches_language",
        ),
        sa.ForeignKeyConstraint(
            ["approved_by_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.ForeignKeyConstraint(
            ["created_by_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.ForeignKeyConstraint(
            ["language_reviewed_by_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organization.id"],
        ),
        sa.ForeignKeyConstraint(
            ["published_by_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.ForeignKeyConstraint(
            ["withdrawn_by_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "uq_content_published",
        "content_version",
        ["organization_id", sa.text("lower(topic)"), "language"],
        unique=True,
        postgresql_where=sa.text("status = 'PUBLISHED'"),
    )
    op.create_table(
        "child_measurement",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("child_id", sa.UUID(), nullable=False),
        sa.Column("kind", _e("measurement_kind"), nullable=False),
        sa.Column("other_name", sa.String(length=100), nullable=True),
        sa.Column("value", sa.Numeric(precision=9, scale=3), nullable=False),
        sa.Column("unit", sa.String(length=10), nullable=False),
        sa.Column("measured_on", sa.Date(), nullable=False),
        sa.Column("source", _e("measurement_source"), nullable=False),
        sa.Column("recorded_by_staff_user_id", sa.UUID(), nullable=False),
        sa.Column("sync_operation_id", sa.UUID(), nullable=True),
        sa.Column("superseded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("superseded_by_id", sa.UUID(), nullable=True),
        sa.Column("correction_reason", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "(kind = 'OTHER') = (other_name IS NOT NULL)", name="ck_child_measurement_other_named"
        ),
        sa.CheckConstraint("value > 0", name="ck_child_measurement_positive"),
        sa.ForeignKeyConstraint(
            ["child_id"],
            ["child.id"],
        ),
        sa.ForeignKeyConstraint(
            ["recorded_by_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.ForeignKeyConstraint(
            ["superseded_by_id"],
            ["child_measurement.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_child_measurement_child", "child_measurement", ["child_id", "measured_on"], unique=False
    )
    op.create_table(
        "child_milestone",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("child_id", sa.UUID(), nullable=False),
        sa.Column("milestone", sa.String(length=120), nullable=False),
        sa.Column("observation", _e("milestone_observation"), nullable=False),
        sa.Column("reported_on", sa.Date(), nullable=False),
        sa.Column("source", _e("measurement_source"), nullable=False),
        sa.Column("note", sa.String(length=500), nullable=True),
        sa.Column("recorded_by_staff_user_id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["child_id"],
            ["child.id"],
        ),
        sa.ForeignKeyConstraint(
            ["recorded_by_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "child_plan",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("child_id", sa.UUID(), nullable=False),
        sa.Column("version_no", sa.Integer(), nullable=False),
        sa.Column("status", _e("child_plan_status"), nullable=False),
        sa.Column("schedule_reference", sa.String(length=200), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("approved_by_staff_user_id", sa.UUID(), nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("superseded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["approved_by_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.ForeignKeyConstraint(
            ["child_id"],
            ["child.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "uq_child_plan_active",
        "child_plan",
        ["child_id"],
        unique=True,
        postgresql_where=sa.text("status = 'ACTIVE'"),
    )
    op.create_index("uq_child_plan_version", "child_plan", ["child_id", "version_no"], unique=True)
    op.create_table(
        "child_referral",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("child_id", sa.UUID(), nullable=False),
        sa.Column("facility_id", sa.UUID(), nullable=False),
        sa.Column("destination_name", sa.String(length=200), nullable=False),
        sa.Column("clinician_instruction", sa.Text(), nullable=True),
        sa.Column("referred_by_staff_user_id", sa.UUID(), nullable=False),
        sa.Column("owner_staff_user_id", sa.UUID(), nullable=False),
        sa.Column("status", _e("child_referral_status"), nullable=False),
        sa.Column("closure_reason", sa.String(length=64), nullable=True),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "(status = 'CLOSED') = (closure_reason IS NOT NULL)", name="ck_child_referral_closed"
        ),
        sa.ForeignKeyConstraint(
            ["child_id"],
            ["child.id"],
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
            ["referred_by_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "guardian_link",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("child_id", sa.UUID(), nullable=False),
        sa.Column("guardian_person_id", sa.UUID(), nullable=False),
        sa.Column("relationship", _e("guardian_relationship"), nullable=False),
        sa.Column("status", _e("guardian_status"), nullable=False),
        sa.Column("scopes", pg.ARRAY(sa.String(length=32)), nullable=False),
        sa.Column("evidence", _e("guardian_evidence"), nullable=True),
        sa.Column("verified_by_staff_user_id", sa.UUID(), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("recorded_by_staff_user_id", sa.UUID(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_by_staff_user_id", sa.UUID(), nullable=True),
        sa.Column("revoke_reason", sa.String(length=64), nullable=True),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "(status = 'VERIFIED') = (verified_by_staff_user_id IS NOT NULL AND evidence IS NOT NULL AND verified_at IS NOT NULL) OR status = 'REVOKED'",
            name="ck_guardian_link_verified_has_evidence",
        ),
        sa.CheckConstraint("child_id IS NOT NULL", name="ck_guardian_link_child"),
        sa.ForeignKeyConstraint(
            ["child_id"],
            ["child.id"],
        ),
        sa.ForeignKeyConstraint(
            ["guardian_person_id"],
            ["person.id"],
        ),
        sa.ForeignKeyConstraint(
            ["recorded_by_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.ForeignKeyConstraint(
            ["revoked_by_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.ForeignKeyConstraint(
            ["verified_by_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "uq_guardian_link_live",
        "guardian_link",
        ["child_id", "guardian_person_id"],
        unique=True,
        postgresql_where=sa.text("status <> 'REVOKED'"),
    )
    op.create_table(
        "sync_operation",
        sa.Column("operation_id", sa.UUID(), nullable=False),
        sa.Column("staff_user_id", sa.UUID(), nullable=False),
        sa.Column("contact_id", sa.UUID(), nullable=False),
        sa.Column("payload_hash", sa.String(length=64), nullable=False),
        sa.Column("base_version", sa.Integer(), nullable=False),
        sa.Column("result", _e("sync_result"), nullable=False),
        sa.Column("result_reason", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["contact_id"],
            ["follow_up_contact.id"],
        ),
        sa.ForeignKeyConstraint(
            ["staff_user_id"],
            ["staff_user.id"],
        ),
        sa.PrimaryKeyConstraint("operation_id"),
    )
    op.create_table(
        "vaccine_dose",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("child_id", sa.UUID(), nullable=False),
        sa.Column("plan_id", sa.UUID(), nullable=True),
        sa.Column("vaccine", sa.String(length=60), nullable=False),
        sa.Column("dose_label", sa.String(length=30), nullable=False),
        sa.Column("planned_on", sa.Date(), nullable=True),
        sa.Column("status", _e("dose_status"), nullable=False),
        sa.Column("given_on", sa.Date(), nullable=True),
        sa.Column("given_on_precision", _e("date_precision"), nullable=False),
        sa.Column("source", _e("dose_source"), nullable=False),
        sa.Column("provider_name", sa.String(length=200), nullable=True),
        sa.Column("evidence", _e("dose_evidence"), nullable=False),
        sa.Column("verification", _e("dose_verification"), nullable=False),
        sa.Column("verified_by_staff_user_id", sa.UUID(), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("recorded_by_staff_user_id", sa.UUID(), nullable=False),
        sa.Column("entered_in_error_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "(given_on_precision = 'UNKNOWN') = (given_on IS NULL)",
            name="ck_vaccine_dose_given_precision",
        ),
        sa.CheckConstraint(
            "status <> 'ADMINISTERED' OR (source = 'GIVEN_HERE' AND verification = 'VERIFIED')",
            name="ck_vaccine_dose_given_here_verified",
        ),
        sa.CheckConstraint(
            "status IN ('ADMINISTERED', 'REPORTED') OR (given_on IS NULL AND verification = 'NOT_APPLICABLE')",
            name="ck_vaccine_dose_given_only_when_given",
        ),
        sa.ForeignKeyConstraint(
            ["child_id"],
            ["child.id"],
        ),
        sa.ForeignKeyConstraint(
            ["plan_id"],
            ["child_plan.id"],
        ),
        sa.ForeignKeyConstraint(
            ["recorded_by_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.ForeignKeyConstraint(
            ["verified_by_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "uq_vaccine_dose_live",
        "vaccine_dose",
        ["child_id", sa.text("lower(vaccine)"), sa.text("lower(dose_label)")],
        unique=True,
        postgresql_where=sa.text("status <> 'CANCELLED' AND entered_in_error_at IS NULL"),
    )
    op.create_table(
        "sync_conflict",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("operation_id", sa.UUID(), nullable=False),
        sa.Column("contact_id", sa.UUID(), nullable=False),
        sa.Column("facility_id", sa.UUID(), nullable=False),
        sa.Column("drafted_by_staff_user_id", sa.UUID(), nullable=False),
        sa.Column("draft", pg.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("base_version", sa.Integer(), nullable=False),
        sa.Column("server_version", sa.Integer(), nullable=False),
        sa.Column("reason", sa.String(length=64), nullable=False),
        sa.Column("status", _e("sync_conflict_status"), nullable=False),
        sa.Column("resolved_by_staff_user_id", sa.UUID(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["contact_id"],
            ["follow_up_contact.id"],
        ),
        sa.ForeignKeyConstraint(
            ["drafted_by_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.ForeignKeyConstraint(
            ["facility_id"],
            ["facility.id"],
        ),
        sa.ForeignKeyConstraint(
            ["operation_id"],
            ["sync_operation.operation_id"],
        ),
        sa.ForeignKeyConstraint(
            ["resolved_by_staff_user_id"],
            ["staff_user.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("operation_id"),
    )
    op.create_index(
        "ix_sync_conflict_facility", "sync_conflict", ["facility_id", "status"], unique=False
    )
    op.add_column("outbox_message", sa.Column("content_version_id", sa.UUID(), nullable=True))
    op.create_foreign_key(
        "fk_outbox_content_version",
        "outbox_message",
        "content_version",
        ["content_version_id"],
        ["id"],
    )
    op.add_column(
        "pregnancy_episode", sa.Column("closure_reason", sa.String(length=64), nullable=True)
    )

    for table, rights in GRANTS.items():
        grant_app_role(table, rights)


def downgrade() -> None:
    op.drop_column("pregnancy_episode", "closure_reason")
    op.drop_constraint("fk_outbox_content_version", "outbox_message", type_="foreignkey")
    op.drop_column("outbox_message", "content_version_id")
    op.drop_index("ix_sync_conflict_facility", table_name="sync_conflict")
    op.drop_table("sync_conflict")
    op.drop_index(
        "uq_vaccine_dose_live",
        table_name="vaccine_dose",
        postgresql_where=sa.text("status <> 'CANCELLED' AND entered_in_error_at IS NULL"),
    )
    op.drop_table("vaccine_dose")
    op.drop_table("sync_operation")
    op.drop_index(
        "uq_guardian_link_live",
        table_name="guardian_link",
        postgresql_where=sa.text("status <> 'REVOKED'"),
    )
    op.drop_table("guardian_link")
    op.drop_table("child_referral")
    op.drop_index("uq_child_plan_version", table_name="child_plan")
    op.drop_index(
        "uq_child_plan_active",
        table_name="child_plan",
        postgresql_where=sa.text("status = 'ACTIVE'"),
    )
    op.drop_table("child_plan")
    op.drop_table("child_milestone")
    op.drop_index("ix_child_measurement_child", table_name="child_measurement")
    op.drop_table("child_measurement")
    op.drop_index(
        "uq_content_published",
        table_name="content_version",
        postgresql_where=sa.text("status = 'PUBLISHED'"),
    )
    op.drop_table("content_version")
    bind = op.get_bind()
    for name in ENUMS:
        if name not in EXISTING:
            pg.ENUM(name=name).drop(bind, checkfirst=False)

"""Structured maternal registration

Revision ID: e4c1a7b9d2f6
Revises: d2b6e8f0a1c3
Create Date: 2026-11-15 10:00:00.000000

Adds address, emergency contact and identifier columns to `person`; a label
to `contact_method`; pregnancy details to `pregnancy_episode`; the EDD basis
to `episode_dating`; and tables for obstetric and medical history, the
initial clinical assessment, test records, the doctor-recorded risk status,
the care team and registration drafts.

Every new column is nullable, so existing synthetic records are kept as they
are (NULL = "not recorded yet"). Nothing is back-filled or inferred.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pg

from app.core.migration_helpers import APPEND_ONLY, NO_DELETE, grant_app_role

revision: str = "e4c1a7b9d2f6"
down_revision: str | None = "d2b6e8f0a1c3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ENUMS: dict[str, tuple[str, ...]] = {
    "answer": ("YES", "NO", "UNKNOWN"),
    "pregnancy_outcome": (
        "LIVE_BIRTH", "STILLBIRTH", "MISCARRIAGE", "ECTOPIC", "INDUCED_ABORTION", "OTHER", "UNKNOWN",
    ),
    "delivery_type": ("VAGINAL", "ASSISTED_VAGINAL", "CAESAREAN", "NOT_APPLICABLE", "UNKNOWN"),
    "delivery_place": ("GOVERNMENT_FACILITY", "PRIVATE_FACILITY", "HOME", "IN_TRANSIT", "OTHER", "UNKNOWN"),
    "condition_kind": (
        "DIABETES", "HYPERTENSION", "THYROID", "HEART_DISEASE", "KIDNEY_DISEASE", "RESPIRATORY",
        "TUBERCULOSIS", "EPILEPSY", "BLOOD_DISORDER", "OTHER",
    ),
    "treatment_status": ("ONGOING", "COMPLETED", "NOT_ON_TREATMENT", "UNKNOWN"),
    "allergy_type": ("MEDICATION", "FOOD", "OTHER"),
    "allergy_severity": ("MILD", "MODERATE", "SEVERE", "UNKNOWN"),
    "family_condition": (
        "DIABETES", "HYPERTENSION", "HEART_DISEASE", "GENETIC_DISORDER", "CONGENITAL_DISORDER",
        "MULTIPLE_PREGNANCY", "OTHER",
    ),
    "exam_finding": ("PRESENT", "ABSENT", "NOT_EXAMINED"),
    "referral_need": ("YES", "NO", "PENDING"),
    "risk_status": ("NOT_ASSESSED", "LOW_RISK", "HIGH_RISK", "FURTHER_EVALUATION"),
    "lab_test_kind": (
        "HAEMOGLOBIN", "BLOOD_GROUP", "RH_FACTOR", "BLOOD_GLUCOSE", "URINE_EXAMINATION", "HIV", "SYPHILIS",
        "HEPATITIS_B", "THYROID_FUNCTION", "OTHER",
    ),
    "lab_test_status": ("NOT_DONE", "PENDING", "COMPLETED", "DECLINED", "UNKNOWN"),
    "draft_status": ("OPEN", "COMPLETED", "DISCARDED"),
}

# Plain-text columns on existing tables, limited to these values.
CHECKS: list[tuple[str, str, str, tuple[str, ...]]] = [
    ("person", "ck_person_mcp_card", "mcp_card", ("YES", "NO", "UNKNOWN")),
    ("contact_method", "ck_contact_method_label", "label", ("PRIMARY", "ALTERNATE")),
    ("pregnancy_episode", "ck_episode_pregnancy_status", "pregnancy_status",
     ("REPORTED", "CONFIRMED", "AWAITING_CONFIRMATION")),
    ("pregnancy_episode", "ck_episode_confirmation_source", "confirmation_source",
     ("HOSPITAL", "ULTRASOUND", "URINE_TEST", "BLOOD_TEST", "REPORTED_BY_MOTHER", "OTHER")),
    ("pregnancy_episode", "ck_episode_pregnancy_type", "pregnancy_type", ("SINGLETON", "MULTIPLE", "UNKNOWN")),
    ("pregnancy_episode", "ck_episode_previously_registered", "previously_registered", ("YES", "NO", "UNKNOWN")),
    ("pregnancy_episode", "ck_episode_registration_source", "registration_source",
     ("WALK_IN", "ASHA_REFERRAL", "HOSPITAL_REFERRAL", "HEALTH_CAMP", "OTHER")),
    ("episode_dating", "ck_dating_edd_basis", "edd_basis", ("CALCULATED_FROM_LMP", "REPORTED", "CLINICAL")),
]


def _e(name: str) -> pg.ENUM:
    return pg.ENUM(*ENUMS[name], name=name, create_type=False)


def _id() -> sa.Column:
    return sa.Column("id", pg.UUID(as_uuid=True), primary_key=True)


def _fk(name: str, target: str, nullable: bool = False, **kw: object) -> sa.Column:
    return sa.Column(name, pg.UUID(as_uuid=True), sa.ForeignKey(target), nullable=nullable, **kw)


def _ts() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    ]


def _version() -> sa.Column:
    return sa.Column("version", sa.Integer(), nullable=False, server_default="1")


def _error_col() -> sa.Column:
    return sa.Column("entered_in_error_at", sa.DateTime(timezone=True), nullable=True)


def upgrade() -> None:
    bind = op.get_bind()
    for name, values in ENUMS.items():
        pg.ENUM(*values, name=name).create(bind, checkfirst=False)

    # --- existing tables: new nullable columns ---
    for name, length in (
        ("address_line", 300), ("state", 100), ("district", 100), ("block", 100), ("village", 150),
        ("pin_code", 6), ("emergency_contact_name", 200), ("emergency_contact_relationship", 100),
        ("emergency_contact_phone", 32), ("rch_mcts_id", 50), ("abha_id", 50), ("mcp_card", 10),
        ("hospital_registration_number", 50),
    ):
        op.add_column("person", sa.Column(name, sa.String(length), nullable=True))
    op.add_column("contact_method", sa.Column("label", sa.String(16), nullable=True))
    for name, col in (
        ("pregnancy_status", sa.String(32)), ("confirmation_date", sa.Date()), ("confirmation_source", sa.String(32)),
        ("pregnancy_type", sa.String(16)), ("fetus_count", sa.Integer()), ("previously_registered", sa.String(10)),
        ("registration_source", sa.String(32)), ("registration_source_other", sa.String(200)),
    ):
        op.add_column("pregnancy_episode", sa.Column(name, col, nullable=True))
    op.add_column("episode_dating", sa.Column("edd_basis", sa.String(32), nullable=True))
    for table, name, column, values in CHECKS:
        op.create_check_constraint(name, table, f"{column} IS NULL OR {column} IN ({', '.join(repr(v) for v in values)})")
    op.create_check_constraint("ck_person_pin_code", "person", "pin_code IS NULL OR pin_code ~ '^[1-9][0-9]{5}$'")
    op.create_check_constraint(
        "ck_episode_fetus_count",
        "pregnancy_episode",
        "pregnancy_type IS DISTINCT FROM 'MULTIPLE' OR (fetus_count IS NOT NULL AND fetus_count >= 2)",
    )

    # --- obstetric history ---
    op.create_table(
        "obstetric_summary",
        _id(),
        _fk("episode_id", "pregnancy_episode.id", unique=True),
        sa.Column("gravida", sa.Integer()),
        sa.Column("para", sa.Integer()),
        sa.Column("living_children", sa.Integer()),
        sa.Column("abortions", sa.Integer()),
        sa.Column("gpla_unknown", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("complications", pg.ARRAY(sa.String(40)), nullable=False, server_default="{}"),
        sa.Column("complications_other", sa.String(300)),
        sa.Column("previous_csection", _e("answer")),
        sa.Column("csection_count", sa.Integer()),
        sa.Column("last_csection_year", sa.Integer()),
        sa.Column("csection_notes", sa.String(500)),
        _fk("recorded_by_staff_user_id", "staff_user.id"),
        _version(),
        *_ts(),
        sa.CheckConstraint(
            "previous_csection IS DISTINCT FROM 'YES' OR (csection_count IS NOT NULL AND csection_count >= 1)",
            name="ck_obstetric_csection_count",
        ),
        sa.CheckConstraint(
            "NOT ('OTHER' = ANY(complications)) OR complications_other IS NOT NULL",
            name="ck_obstetric_other_described",
        ),
        sa.CheckConstraint(
            "coalesce(gravida, 0) >= 0 AND coalesce(para, 0) >= 0 AND coalesce(living_children, 0) >= 0"
            " AND coalesce(abortions, 0) >= 0",
            name="ck_obstetric_counts_not_negative",
        ),
    )
    grant_app_role("obstetric_summary", NO_DELETE)

    op.create_table(
        "previous_pregnancy",
        _id(),
        _fk("person_id", "person.id"),
        _fk("recorded_in_episode_id", "pregnancy_episode.id", nullable=True),
        sa.Column("pregnancy_year", sa.Integer()),
        sa.Column("outcome", _e("pregnancy_outcome"), nullable=False),
        sa.Column("outcome_other", sa.String(200)),
        sa.Column("delivery_date", sa.Date()),
        sa.Column("weeks_at_delivery", sa.Integer()),
        sa.Column("delivery_type", _e("delivery_type")),
        sa.Column("delivery_place", _e("delivery_place")),
        sa.Column("complications", sa.String(500)),
        sa.Column("notes", sa.String(1000)),
        _fk("recorded_by_staff_user_id", "staff_user.id"),
        _error_col(),
        *_ts(),
    )
    op.create_index("ix_previous_pregnancy_person", "previous_pregnancy", ["person_id"])
    grant_app_role("previous_pregnancy", NO_DELETE)

    # --- medical and family history (person) ---
    op.create_table(
        "medical_condition",
        _id(),
        _fk("person_id", "person.id"),
        sa.Column("condition", _e("condition_kind"), nullable=False),
        sa.Column("answer", _e("answer"), nullable=False),
        sa.Column("condition_name", sa.String(200)),
        sa.Column("year_diagnosed", sa.Integer()),
        sa.Column("treatment_status", _e("treatment_status")),
        sa.Column("treating_provider", sa.String(200)),
        sa.Column("notes", sa.String(1000)),
        _fk("recorded_by_staff_user_id", "staff_user.id"),
        _error_col(),
        *_ts(),
        sa.CheckConstraint(
            "NOT (condition = 'OTHER' AND answer = 'YES') OR condition_name IS NOT NULL",
            name="ck_medical_condition_other_named",
        ),
    )
    op.create_index("ix_medical_condition_person", "medical_condition", ["person_id"])
    grant_app_role("medical_condition", NO_DELETE)

    op.create_table(
        "medical_history_summary",
        _id(),
        _fk("person_id", "person.id", unique=True),
        sa.Column("previous_surgery", _e("answer")),
        sa.Column("previous_transfusion", _e("answer")),
        sa.Column("transfusion_when", sa.String(100)),
        sa.Column("transfusion_reason", sa.String(300)),
        sa.Column("known_allergies", _e("answer")),
        sa.Column("family_history", _e("answer")),
        _fk("recorded_by_staff_user_id", "staff_user.id"),
        _version(),
        *_ts(),
    )
    grant_app_role("medical_history_summary", NO_DELETE)

    for table, cols in (
        ("surgical_history", [
            sa.Column("surgery_name", sa.String(200), nullable=False),
            sa.Column("surgery_year", sa.Integer()),
            sa.Column("details", sa.String(500)),
        ]),
        ("medication_record", [
            sa.Column("medicine_name", sa.String(200), nullable=False),
            sa.Column("dosage", sa.String(100)),
            sa.Column("frequency", sa.String(100)),
            sa.Column("start_date", sa.Date()),
            sa.Column("prescriber", sa.String(200)),
            sa.Column("notes", sa.String(500)),
        ]),
        ("allergy_record", [
            sa.Column("allergy_type", _e("allergy_type"), nullable=False),
            sa.Column("allergen", sa.String(200), nullable=False),
            sa.Column("reaction", sa.String(300)),
            sa.Column("severity", _e("allergy_severity")),
        ]),
        ("family_history_entry", [
            sa.Column("condition", _e("family_condition"), nullable=False),
            sa.Column("relationship", sa.String(100)),
            sa.Column("notes", sa.String(500)),
        ]),
    ):
        extra = (
            [sa.CheckConstraint("condition <> 'OTHER' OR notes IS NOT NULL", name="ck_family_history_other_described")]
            if table == "family_history_entry"
            else []
        )
        op.create_table(
            table,
            _id(),
            _fk("person_id", "person.id"),
            *cols,
            _fk("recorded_by_staff_user_id", "staff_user.id"),
            _error_col(),
            *_ts(),
            *extra,
        )
        index = "ix_family_history_person" if table == "family_history_entry" else f"ix_{table}_person"
        op.create_index(index, table, ["person_id"])
        grant_app_role(table, NO_DELETE)

    op.create_table(
        "lifestyle_record",
        _id(),
        _fk("person_id", "person.id", unique=True),
        sa.Column("dietary_preference", sa.String(50)),
        sa.Column("nutritional_concerns", sa.String(500)),
        sa.Column("tobacco_exposure", _e("answer")),
        sa.Column("smoking", _e("answer")),
        sa.Column("alcohol", _e("answer")),
        sa.Column("occupation", sa.String(100)),
        sa.Column("nature_of_work", sa.String(300)),
        sa.Column("wellbeing_concern", _e("answer")),
        sa.Column("wellbeing_note", sa.String(1000)),
        sa.Column("household_support", _e("answer")),
        _fk("recorded_by_staff_user_id", "staff_user.id"),
        _version(),
        *_ts(),
    )
    grant_app_role("lifestyle_record", NO_DELETE)

    # --- initial clinical assessment (episode) ---
    op.create_table(
        "clinical_assessment",
        _id(),
        _fk("episode_id", "pregnancy_episode.id", unique=True),
        sa.Column("assessed_on", sa.Date()),
        sa.Column("pallor", _e("exam_finding")),
        sa.Column("pedal_oedema", _e("exam_finding")),
        sa.Column("jaundice", _e("exam_finding")),
        sa.Column("other_findings", sa.String(1000)),
        sa.Column("clinical_notes", sa.Text()),
        sa.Column("ultrasound_done", _e("answer")),
        sa.Column("ultrasound_date", sa.Date()),
        sa.Column("ultrasound_weeks", sa.Integer()),
        sa.Column("ultrasound_days", sa.Integer()),
        sa.Column("ultrasound_notes", sa.String(1000)),
        _fk("ultrasound_file_id", "file_object.id", nullable=True),
        sa.Column("risk_factors", sa.String(1000)),
        sa.Column("referral_required", _e("referral_need")),
        sa.Column("referral_reason", sa.String(500)),
        sa.Column("referral_facility", sa.String(200)),
        sa.Column("follow_up_recommendation", sa.String(500)),
        _fk("recorded_by_staff_user_id", "staff_user.id"),
        _version(),
        *_ts(),
        sa.CheckConstraint(
            "referral_required IS DISTINCT FROM 'YES' OR referral_reason IS NOT NULL",
            name="ck_assessment_referral_reason",
        ),
    )
    grant_app_role("clinical_assessment", NO_DELETE)

    op.create_table(
        "risk_status_entry",
        _id(),
        _fk("episode_id", "pregnancy_episode.id"),
        sa.Column("status", _e("risk_status"), nullable=False),
        sa.Column("note", sa.String(1000)),
        _fk("recorded_by_staff_user_id", "staff_user.id"),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_risk_status_episode", "risk_status_entry", ["episode_id", "recorded_at"])
    grant_app_role("risk_status_entry", APPEND_ONLY)

    op.create_table(
        "lab_test",
        _id(),
        _fk("episode_id", "pregnancy_episode.id"),
        _fk("facility_id", "facility.id"),
        sa.Column("test", _e("lab_test_kind"), nullable=False),
        sa.Column("test_name", sa.String(200)),
        sa.Column("test_date", sa.Date()),
        sa.Column("status", _e("lab_test_status"), nullable=False),
        sa.Column("result_text", sa.String(300)),
        sa.Column("unit", sa.String(30)),
        _fk("file_object_id", "file_object.id", nullable=True),
        _fk("entered_by_staff_user_id", "staff_user.id"),
        _fk("verified_by_staff_user_id", "staff_user.id", nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True)),
        _version(),
        *_ts(),
        sa.CheckConstraint("test <> 'OTHER' OR test_name IS NOT NULL", name="ck_lab_test_other_named"),
        sa.CheckConstraint(
            "(verified_by_staff_user_id IS NULL) = (verified_at IS NULL)", name="ck_lab_test_verification_attributed"
        ),
    )
    op.create_index("ix_lab_test_episode", "lab_test", ["episode_id"])
    grant_app_role("lab_test", NO_DELETE)

    op.create_table(
        "care_assignment",
        _id(),
        _fk("episode_id", "pregnancy_episode.id", unique=True),
        _fk("coordinator_staff_user_id", "staff_user.id", nullable=True),
        _fk("doctor_staff_user_id", "staff_user.id", nullable=True),
        _fk("nurse_staff_user_id", "staff_user.id", nullable=True),
        _fk("asha_staff_user_id", "staff_user.id", nullable=True),
        sa.Column("anganwadi_worker_name", sa.String(200)),
        sa.Column("preferred_delivery_facility", sa.String(200)),
        sa.Column("referral_facility", sa.String(200)),
        _fk("updated_by_staff_user_id", "staff_user.id"),
        _version(),
        *_ts(),
    )
    grant_app_role("care_assignment", NO_DELETE)

    op.create_table(
        "registration_draft",
        _id(),
        _fk("facility_id", "facility.id"),
        _fk("created_by_staff_user_id", "staff_user.id"),
        sa.Column("status", _e("draft_status"), nullable=False),
        sa.Column("label", sa.String(200), nullable=False),
        sa.Column("current_step", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("data", pg.JSONB(), nullable=False, server_default="{}"),
        _fk("completed_episode_id", "pregnancy_episode.id", nullable=True),
        _version(),
        *_ts(),
    )
    op.create_index("ix_registration_draft_owner", "registration_draft", ["created_by_staff_user_id", "status"])
    grant_app_role("registration_draft", NO_DELETE)


def downgrade() -> None:
    for table in (
        "registration_draft", "care_assignment", "lab_test", "risk_status_entry", "clinical_assessment",
        "lifestyle_record", "family_history_entry", "allergy_record", "medication_record", "surgical_history",
        "medical_history_summary", "medical_condition", "previous_pregnancy", "obstetric_summary",
    ):
        op.drop_table(table)
    op.drop_constraint("ck_episode_fetus_count", "pregnancy_episode")
    op.drop_constraint("ck_person_pin_code", "person")
    for table, name, _column, _values in CHECKS:
        op.drop_constraint(name, table)
    op.drop_column("episode_dating", "edd_basis")
    for name in (
        "pregnancy_status", "confirmation_date", "confirmation_source", "pregnancy_type", "fetus_count",
        "previously_registered", "registration_source", "registration_source_other",
    ):
        op.drop_column("pregnancy_episode", name)
    op.drop_column("contact_method", "label")
    for name in (
        "address_line", "state", "district", "block", "village", "pin_code", "emergency_contact_name",
        "emergency_contact_relationship", "emergency_contact_phone", "rch_mcts_id", "abha_id", "mcp_card",
        "hospital_registration_number",
    ):
        op.drop_column("person", name)
    bind = op.get_bind()
    for name in ENUMS:
        pg.ENUM(name=name).drop(bind, checkfirst=False)

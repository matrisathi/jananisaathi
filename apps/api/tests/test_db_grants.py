"""The app role's rights on every table, exactly (Phase 1 plan section 5).

A new table fails this test until it is listed here with its intended
rights, so a forgotten or excessive grant cannot slip through (as F8 did).
"""

import os

import psycopg

RW = {"SELECT", "INSERT", "UPDATE", "DELETE"}
NO_DELETE = {"SELECT", "INSERT", "UPDATE"}
APPEND_ONLY = {"SELECT", "INSERT"}
NONE: set[str] = set()

READ_ONLY = {"SELECT"}
INSERT_ONLY = {"SELECT", "INSERT"}

EXPECTED: dict[str, set[str]] = {
    "alembic_version": NONE,  # F8: migrator only
    "appointment": NO_DELETE,
    "care_plan": NO_DELETE,
    "care_plan_template": READ_ONLY,  # clinical templates: never edited by the app
    "care_plan_template_item": READ_ONLY,
    "care_task": NO_DELETE,
    "file_object": INSERT_ONLY,  # a stored file record never changes
    "investigation": NO_DELETE,
    "local_contact": NO_DELETE,
    "observation": NO_DELETE,  # corrections supersede; the earlier value is kept
    "prescription": NO_DELETE,
    "referral": NO_DELETE,
    "audit_event": APPEND_ONLY,
    "birth_plan": NO_DELETE,  # history cannot be changed
    "caregiver_grant": NO_DELETE,  # revoked, never deleted
    "contact_method": RW,
    "episode_dating": NO_DELETE,  # superseded, never deleted
    "facility": RW,
    "idempotency_key": RW,
    "login_attempt": RW,
    "organization": RW,
    "organization_admin": RW,
    "person": RW,
    "pregnancy_episode": RW,
    "refresh_token": RW,
    "staff_membership": RW,
    "staff_user": RW,
    # D05 and SG3: approved content is loaded by script, never edited by the app
    "urgent_help_content": READ_ONLY,
    "messaging_channel": READ_ONLY,
    "message_template": READ_ONLY,
    "contact_preference": NO_DELETE,
    "outbox_message": NO_DELETE,  # status changes are kept; never deleted
    "inbound_event": APPEND_ONLY,  # dedupe record
    "inbox_item": NO_DELETE,
    "inbound_media": INSERT_ONLY,
    # Structured registration: history is corrected or marked in error, never deleted
    "obstetric_summary": NO_DELETE,
    "previous_pregnancy": NO_DELETE,
    "medical_condition": NO_DELETE,
    "medical_history_summary": NO_DELETE,
    "surgical_history": NO_DELETE,
    "medication_record": NO_DELETE,
    "allergy_record": NO_DELETE,
    "family_history_entry": NO_DELETE,
    "lifestyle_record": NO_DELETE,
    "clinical_assessment": NO_DELETE,
    "risk_status_entry": APPEND_ONLY,  # a doctor's risk status history is never changed
    "lab_test": NO_DELETE,
    "care_assignment": NO_DELETE,
    "registration_draft": NO_DELETE,  # content cleared on completion, row kept
    # RELIABILITY-01: held delivery callbacks are deleted once applied or expired
    "pending_delivery_status": RW,
    # SG4: per-subject events are superseded, lifted or closed, never deleted
    "child": NO_DELETE,
    "birth_event": NO_DELETE,
    "birth_outcome": APPEND_ONLY,
    "discharge": NO_DELETE,
    "readmission": NO_DELETE,
    "loss_report": NO_DELETE,
    "message_pause": NO_DELETE,
    "transfer": NO_DELETE,
    "follow_up_contact": NO_DELETE,
    "private_concern": NO_DELETE,
    "family_planning_note": APPEND_ONLY,
    # SG5 part 1: superseded, revoked, withdrawn or cancelled, never deleted
    "child_plan": NO_DELETE,
    "vaccine_dose": NO_DELETE,
    "child_measurement": NO_DELETE,
    "child_milestone": APPEND_ONLY,
    "child_referral": NO_DELETE,
    "guardian_link": NO_DELETE,
    "content_version": NO_DELETE,
    "sync_operation": APPEND_ONLY,
    "sync_conflict": NO_DELETE,
}


def test_app_role_has_exactly_the_intended_rights_on_every_table():
    url = os.environ["DATABASE_URL_MIGRATOR"].replace("postgresql+psycopg://", "postgresql://")
    with psycopg.connect(url) as conn:
        tables = {r[0] for r in conn.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")}
        actual: dict[str, set[str]] = {t: set() for t in tables}
        for table, privilege in conn.execute(
            "SELECT table_name, privilege_type FROM information_schema.role_table_grants "
            "WHERE grantee = 'matrisathi_app' AND table_schema = 'public'"
        ):
            actual.setdefault(table, set()).add(privilege)

    unlisted = sorted(tables - EXPECTED.keys())
    assert not unlisted, f"new table(s) without an intended grant in this test: {unlisted}"
    wrong = {t: (sorted(actual.get(t, set())), sorted(EXPECTED[t])) for t in EXPECTED if actual.get(t, set()) != EXPECTED[t]}
    assert not wrong, f"app role rights differ (actual, expected): {wrong}"


def test_no_automatic_default_grants_to_the_app_role():
    """Migration b9d0e2a7c3f1: new tables get only explicitly granted rights."""
    url = os.environ["DATABASE_URL_MIGRATOR"].replace("postgresql+psycopg://", "postgresql://")
    with psycopg.connect(url) as conn:
        rows = conn.execute(
            "SELECT defaclrole::regrole::text, defaclacl::text FROM pg_default_acl "
            "WHERE defaclacl::text LIKE '%matrisathi_app=%'"
        ).fetchall()
    assert rows == [], f"default privileges still grant to the app role: {rows}"

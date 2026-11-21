"""Seeds one synthetic organization and facility with one user per staff
role (coordinator, doctor, nurse, ASHA) for manual demonstration. Safe to run repeatedly (skips if already seeded).

Usage: uv run python -m app.scripts.seed_dev

Before connecting, the same database-safety check as Alembic runs: ENV
must be explicit, and in development the database must be provably local
(app.core.startup_checks.check_entry_point_settings).

In every environment (second remediation, C1/C2): SEED_PASSWORD must come
from the environment, at least 12 characters, and not the value that used to
be committed here. The password is never printed. No account is ever
created with a password known from the repository.
"""

import os
from collections.abc import Mapping

from app.core.config import settings
from app.core.db import SessionLocal
from app.core.security import hash_password
from app.core.startup_checks import check_entry_point_settings
from app.models.facility import Facility
from app.models.organization import Organization, OrganizationAdmin
from app.models.staff import StaffMembership, StaffRole, StaffUser

DEV_USERNAME = "coordinator1"
DEV_DOCTOR_USERNAME = "doctor1"
# Organisation admin with NO facility membership: manages staff and views the
# audit trail, and by design cannot open any mother's record (F004).
DEV_ADMIN_USERNAME = "admin1"
DEV_NURSE_USERNAME = "nurse1"
DEV_ASHA_USERNAME = "asha1"
# Formerly the committed development seed password. Kept only so it can be
# refused: an account must never be created with a password from git.
DEV_PASSWORD = "synthetic-dev-password-123"  # noqa: S105 — refused value, never used
MIN_SEED_PASSWORD_LENGTH = 12


class UnsafeSeedError(RuntimeError):
    pass


def resolve_seed_password(env: str, environ: Mapping[str, str]) -> str:
    """SEED_PASSWORD from the environment, in every environment. It must not
    be the formerly committed value. `env` is accepted for compatibility and
    is not echoed (the message names only the setting)."""
    password = environ.get("SEED_PASSWORD", "")
    if password == DEV_PASSWORD or len(password) < MIN_SEED_PASSWORD_LENGTH:
        raise UnsafeSeedError(
            "Refusing to seed: set SEED_PASSWORD in the environment "
            f"(at least {MIN_SEED_PASSWORD_LENGTH} characters, not the formerly committed dev password)"
        )
    return password


def _ensure_staff(db, username: str, full_name: str, role: StaffRole, facility_id, password: str) -> bool:  # type: ignore[no-untyped-def]
    """Creates the user with a membership at the facility unless the
    username already exists. Returns True if created."""
    if db.query(StaffUser).filter(StaffUser.username == username).first():
        return False
    user = StaffUser(username=username, full_name=full_name, phone=None, password_hash=hash_password(password), active=True)
    db.add(user)
    db.flush()
    db.add(StaffMembership(staff_user_id=user.id, facility_id=facility_id, role=role, active=True))
    return True


def _ensure_org_admin(db, username: str, full_name: str, facility_id, password: str) -> bool:  # type: ignore[no-untyped-def]
    """Creates an organisation admin (no facility membership) for the
    facility's organisation unless the username already exists."""
    if db.query(StaffUser).filter(StaffUser.username == username).first():
        return False
    facility = db.get(Facility, facility_id)
    user = StaffUser(username=username, full_name=full_name, phone=None, password_hash=hash_password(password), active=True)
    db.add(user)
    db.flush()
    db.add(OrganizationAdmin(organization_id=facility.organization_id, staff_user_id=user.id))
    return True


def main() -> None:
    # Database-safety check first: nothing below may connect before it.
    check_entry_point_settings(settings)
    password = resolve_seed_password(settings.env, os.environ)

    def login_line(username: str) -> str:
        return f"username={username!r} (password from SEED_PASSWORD, not shown)"

    db = SessionLocal()
    try:
        coordinator = db.query(StaffUser).filter(StaffUser.username == DEV_USERNAME).first()
        if coordinator is None:
            org = Organization(name="Synthetic Pilot NGO")
            db.add(org)
            db.flush()
            facility = Facility(organization_id=org.id, name="Synthetic Rural Facility", active=True)
            db.add(facility)
            db.flush()
            _ensure_staff(db, DEV_USERNAME, "Synthetic Coordinator", StaffRole.COORDINATOR, facility.id, password)
            facility_id = facility.id
        else:
            membership = db.query(StaffMembership).filter(StaffMembership.staff_user_id == coordinator.id).first()
            assert membership is not None, "coordinator1 exists without a facility membership"
            facility_id = membership.facility_id

        # A synthetic clinician, so plan publishing and dating confirmation
        # (DOCTOR-only) can be built and demonstrated.
        created_doctor = _ensure_staff(db, DEV_DOCTOR_USERNAME, "Synthetic Doctor", StaffRole.DOCTOR, facility_id, password)
        created_admin = _ensure_org_admin(db, DEV_ADMIN_USERNAME, "Synthetic Org Admin", facility_id, password)
        # One of each remaining role, so role-specific screens can be checked.
        created_nurse = _ensure_staff(db, DEV_NURSE_USERNAME, "Synthetic Nurse", StaffRole.NURSE, facility_id, password)
        created_asha = _ensure_staff(db, DEV_ASHA_USERNAME, "Synthetic ASHA", StaffRole.ASHA, facility_id, password)
        db.commit()

        print("Synthetic data ready:")
        print(f"  coordinator  = {login_line(DEV_USERNAME)}")
        print(f"  doctor       = {login_line(DEV_DOCTOR_USERNAME)}" + (" (created)" if created_doctor else ""))
        print(f"  org admin    = {login_line(DEV_ADMIN_USERNAME)}" + (" (created)" if created_admin else ""))
        print(f"  nurse        = {login_line(DEV_NURSE_USERNAME)}" + (" (created)" if created_nurse else ""))
        print(f"  asha         = {login_line(DEV_ASHA_USERNAME)}" + (" (created)" if created_asha else ""))
    finally:
        db.close()


if __name__ == "__main__":
    main()

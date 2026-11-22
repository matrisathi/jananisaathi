"""The one server-side check for what may be shared with a child's guardian
(F032, T010, AT29). Every future guardian-facing path must call it.

It answers "no" unless the link is VERIFIED, unexpired, unrevoked, covers
the scope, and the guardian is not the child. A claimed relationship or a
shared phone grants nothing. `PATIENT_ACCESS_ENABLED` still gates any
patient/guardian sign-in (D07 option 3: none is built)."""

import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.birth import Child
from app.models.child_care import GuardianLink, GuardianStatus


def guardian_access(
    db: Session, child_id: uuid.UUID, guardian_person_id: uuid.UUID, scope: str, now: datetime
) -> tuple[bool, str]:
    child = db.get(Child, child_id)
    if child is None or child.person_id == guardian_person_id:
        return False, "NOT_A_GUARDIAN"
    links = db.execute(
        select(GuardianLink).where(GuardianLink.child_id == child_id, GuardianLink.guardian_person_id == guardian_person_id)
    ).scalars().all()
    live = [g for g in links if g.status is not GuardianStatus.REVOKED]
    if not live:
        return False, "REVOKED" if links else "NO_LINK"
    g = live[0]
    if g.status is not GuardianStatus.VERIFIED:
        return False, "UNVERIFIED"
    if g.expires_at is not None and g.expires_at <= now:
        return False, "EXPIRED"
    if scope not in g.scopes:
        return False, "SCOPE_NOT_GRANTED"
    return True, "VERIFIED"

"""SG5: education content versions: prepare, language review, clinical
approval, publish, withdraw (W5-A4, W5-B3; F034, T017; AT21).

Only an approved version can be published; a withdrawn version is never
distributed again (public link 410, queued messages blocked). Public content
is education only and never holds patient data. Organisation authority comes
from the caller's live memberships, never from the request alone.
"""

import uuid
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routers.care import _audit, _commit, _name, _now, _uuid, _version
from app.core.db import get_db
from app.core.deps import get_current_staff, require_csrf_header
from app.domain.permissions import DENIED_MESSAGE, Capability, has_capability
from app.models.audit import AuditOutcome
from app.models.child_care import ContentStatus, ContentVersion
from app.models.facility import Facility
from app.models.messaging import OutboxMessage, OutboxStatus
from app.models.staff import StaffMembership, StaffUser
from app.schemas.child_care import ContentActionIn, ContentIn, ContentOut, PublicContentOut
from app.services.audit_service import note_authorized_scope
from app.services.content_service import PUBLIC_CACHE_SECONDS

router = APIRouter(tags=["content"])
_CSRF = [Depends(require_csrf_header)]


def _org_of_facility(db: Session, staff: StaffUser, facility_id: str) -> uuid.UUID:
    """The organisation of a facility where the caller holds a live
    membership; 404 otherwise."""
    fid = _uuid(facility_id)
    facility = db.get(Facility, fid)
    if facility is None or not _org_roles(db, staff, facility.organization_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    member = db.execute(
        select(StaffMembership.id).where(
            StaffMembership.staff_user_id == staff.id,
            StaffMembership.facility_id == fid,
            StaffMembership.active.is_(True),
            StaffMembership.revoked_at.is_(None),
        )
    ).first()
    if member is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    return facility.organization_id


def _org_roles(db: Session, staff: StaffUser, org_id: uuid.UUID) -> list[str]:
    rows = db.execute(
        select(StaffMembership.role)
        .join(Facility, Facility.id == StaffMembership.facility_id)
        .where(
            StaffMembership.staff_user_id == staff.id,
            StaffMembership.active.is_(True),
            StaffMembership.revoked_at.is_(None),
            Facility.organization_id == org_id,
        )
    ).scalars().all()
    return [r.value for r in rows]


def _require_org(db: Session, staff: StaffUser, org_id: uuid.UUID, capability: Capability, action: str, entity_id: object) -> None:
    roles = _org_roles(db, staff, org_id)
    if not roles:
        _audit(staff, action, "ContentVersion", entity_id, AuditOutcome.DENIED, reason="not_authorized")
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    note_authorized_scope(org_id)
    if not has_capability(roles, capability):
        _audit(staff, action, "ContentVersion", entity_id, AuditOutcome.DENIED, reason="role_not_permitted", capability=capability)
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=DENIED_MESSAGE[capability])


def _out(db: Session, c: ContentVersion) -> ContentOut:
    return ContentOut(
        id=str(c.id), organization_id=str(c.organization_id), topic=c.topic, stage=c.stage, language=c.language,
        version_label=c.version_label, body_text=c.body_text, audio_reference=c.audio_reference, audio_language=c.audio_language,
        source=c.source, status=c.status.value, created_by_name=_name(db, c.created_by_staff_user_id),
        language_reviewed_by_name=_name(db, c.language_reviewed_by_staff_user_id), approved_by_name=_name(db, c.approved_by_staff_user_id),
        approved_at=c.approved_at, published_at=c.published_at, withdrawn_at=c.withdrawn_at, withdraw_reason=c.withdraw_reason,
        review_due_on=c.review_due_on, expires_on=c.expires_on, version=c.version,
    )


@router.get("/content-versions", response_model=list[ContentOut])
def list_content(facility_id: str = Query(...), db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)) -> list[ContentOut]:
    org_id = _org_of_facility(db, staff, facility_id)
    note_authorized_scope(org_id)
    rows = db.execute(
        select(ContentVersion).where(ContentVersion.organization_id == org_id).order_by(ContentVersion.topic, ContentVersion.created_at.desc())
    ).scalars().all()
    _audit(staff, "content.list", "Organization", org_id, count=len(rows))
    return [_out(db, c) for c in rows]


@router.post("/content-versions", response_model=ContentOut, status_code=status.HTTP_201_CREATED, dependencies=_CSRF)
def create_content(body: ContentIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)) -> ContentOut:
    action = "content.create"
    org_id = _org_of_facility(db, staff, body.facility_id)
    _require_org(db, staff, org_id, Capability.EDIT_CONTENT, action, None)
    c = ContentVersion(
        organization_id=org_id, topic=body.topic, stage=body.stage, language=body.language, version_label=body.version_label,
        body_text=body.body_text, audio_reference=body.audio_reference, audio_language=body.audio_language, source=body.source,
        status=ContentStatus.DRAFT, created_by_staff_user_id=staff.id, review_due_on=body.review_due_on, expires_on=body.expires_on,
    )
    db.add(c)
    _commit(db)
    _audit(staff, action, "ContentVersion", c.id)
    return _out(db, c)


def _content(db: Session, staff: StaffUser, content_id: str, capability: Capability, action: str, body: ContentActionIn) -> ContentVersion:
    c = db.execute(select(ContentVersion).where(ContentVersion.id == _uuid(content_id)).with_for_update()).scalar_one_or_none()
    if c is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    _require_org(db, staff, c.organization_id, capability, action, c.id)
    _version(c.version, body.expected_version)
    return c


@router.post("/content-versions/{content_id}/language-review", response_model=ContentOut, dependencies=_CSRF)
def language_review(content_id: str, body: ContentActionIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)) -> ContentOut:
    """Records that the text and its audio were checked in this language."""
    action = "content.language_review"
    c = _content(db, staff, content_id, Capability.EDIT_CONTENT, action, body)
    if c.status is not ContentStatus.DRAFT:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Only a draft is reviewed.")
    c.language_reviewed_by_staff_user_id, c.language_reviewed_at = staff.id, _now()
    _commit(db)
    _audit(staff, action, "ContentVersion", c.id)
    return _out(db, c)


@router.post("/content-versions/{content_id}/approve", response_model=ContentOut, dependencies=_CSRF)
def approve_content(content_id: str, body: ContentActionIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)) -> ContentOut:
    action = "content.approve"
    c = _content(db, staff, content_id, Capability.APPROVE_CONTENT, action, body)
    if c.status is not ContentStatus.DRAFT:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Only a draft can be approved.")
    if c.language_reviewed_by_staff_user_id is None:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="The language review must be recorded first.")
    c.status, c.approved_by_staff_user_id, c.approved_at = ContentStatus.APPROVED, staff.id, _now()
    _commit(db)
    _audit(staff, action, "ContentVersion", c.id)
    return _out(db, c)


@router.post("/content-versions/{content_id}/publish", response_model=ContentOut, dependencies=_CSRF)
def publish_content(content_id: str, body: ContentActionIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)) -> ContentOut:
    """Only an APPROVED, unexpired version is published. The version it
    replaces (same organisation, topic and language) becomes SUPERSEDED."""
    action = "content.publish"
    c = _content(db, staff, content_id, Capability.APPROVE_CONTENT, action, body)
    if c.status is not ContentStatus.APPROVED:
        _audit(staff, action, "ContentVersion", c.id, AuditOutcome.DENIED, reason=f"status_{c.status.value.lower()}")
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Only an approved version can be published.")
    if c.expires_on is not None and c.expires_on < date.today():
        raise HTTPException(status.HTTP_409_CONFLICT, detail="This version has expired.")
    for old in db.execute(
        select(ContentVersion)
        .where(
            ContentVersion.organization_id == c.organization_id,
            ContentVersion.language == c.language,
            ContentVersion.status == ContentStatus.PUBLISHED,
            ContentVersion.id != c.id,
        )
        .with_for_update()
    ).scalars():
        if old.topic.lower() == c.topic.lower():
            old.status = ContentStatus.SUPERSEDED
    db.flush()
    c.status, c.published_at, c.published_by_staff_user_id = ContentStatus.PUBLISHED, _now(), staff.id
    _commit(db)
    _audit(staff, action, "ContentVersion", c.id)
    return _out(db, c)


@router.post("/content-versions/{content_id}/withdraw", response_model=ContentOut, dependencies=_CSRF)
def withdraw_content(content_id: str, body: ContentActionIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)) -> ContentOut:
    """Stops all new distribution at once: queued messages carrying this
    version are blocked, and the public link answers 410 Gone."""
    action = "content.withdraw"
    c = _content(db, staff, content_id, Capability.WITHDRAW_CONTENT, action, body)
    if body.withdraw_reason is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Choose a reason.")
    if c.status not in (ContentStatus.APPROVED, ContentStatus.PUBLISHED, ContentStatus.SUPERSEDED):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="This version cannot be withdrawn.")
    c.status, c.withdrawn_at, c.withdrawn_by_staff_user_id, c.withdraw_reason = ContentStatus.WITHDRAWN, _now(), staff.id, body.withdraw_reason
    queued = db.execute(
        select(OutboxMessage).where(OutboxMessage.content_version_id == c.id, OutboxMessage.status == OutboxStatus.QUEUED).with_for_update()
    ).scalars().all()
    for m in queued:
        m.status, m.status_reason, m.lease_until = OutboxStatus.BLOCKED, "CONTENT_WITHDRAWN", None
    _commit(db)
    _audit(staff, action, "ContentVersion", c.id, reason=body.withdraw_reason, blocked_messages=len(queued))
    return _out(db, c)


@router.get("/public/content/{content_id}", response_model=PublicContentOut)
def public_content(content_id: str, response: Response, db: Session = Depends(get_db)) -> PublicContentOut:
    """Public education by link. Withdrawn: 410. Unknown, draft, approved but
    unpublished, superseded or expired: 404. Caches may keep a published copy
    for at most PUBLIC_CACHE_SECONDS (the documented limit)."""
    try:
        cid = uuid.UUID(content_id)
    except ValueError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found") from None
    c = db.get(ContentVersion, cid)
    if c is not None and c.status is ContentStatus.WITHDRAWN:
        response.headers["Cache-Control"] = "no-store"
        raise HTTPException(status.HTTP_410_GONE, detail="This content was withdrawn.", headers={"Cache-Control": "no-store"})
    if c is None or c.status is not ContentStatus.PUBLISHED or (c.expires_on is not None and c.expires_on < date.today()):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found", headers={"Cache-Control": "no-store"})
    max_age = PUBLIC_CACHE_SECONDS
    if c.expires_on is not None:
        until = (datetime.combine(c.expires_on, datetime.max.time()) - datetime.now()).total_seconds()
        max_age = max(0, min(max_age, int(until)))
    response.headers["Cache-Control"] = f"public, max-age={max_age}"
    return PublicContentOut(
        id=str(c.id), topic=c.topic, language=c.language, version_label=c.version_label, body_text=c.body_text,
        audio_reference=c.audio_reference, expires_on=c.expires_on,
    )

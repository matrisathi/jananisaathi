"""SG5: offline visit drafts and reconciliation (W5-A1; M033, M036; F033,
T016; AT20). Design: docs/development/week4-week5/OFFLINE_SYNC_DESIGN.md.

- Each draft carries a client operation ID (UUID) and the contact's base
  `version`. The server applies a draft **once per operation ID**: a replay
  returns the stored result and changes nothing.
- Authorization is re-checked at sync time: the caller must still work at
  the contact's facility, may manage follow-up there, and must be the
  contact's owner or backup (only drafts of visits assigned to them).
- If the contact changed after the draft started (a different version, or
  it was closed), the result is a **conflict for human review**; the record
  is never overwritten.
"""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routers.birth import _subject_name, complete_contact_row
from app.api.routers.care import _audit, _commit, _membership_for, _name, _now, _require_capability, _uuid, _version
from app.core.db import get_db
from app.core.deps import find_active_membership, get_current_staff, require_csrf_header
from app.domain.permissions import Capability, has_capability
from app.models.audit import AuditOutcome
from app.models.birth import ContactStatus, FollowUpContact
from app.models.child_care import (
    ChildMeasurement,
    ConflictStatus,
    MeasurementSource,
    SyncConflict,
    SyncOperation,
    SyncResult,
)
from app.models.staff import StaffUser
from app.schemas.child_care import ConflictOut, ConflictResolveIn, SyncResultOut, VisitDraftIn
from app.services import idempotency_service

router = APIRouter(tags=["sync"])
_CSRF = [Depends(require_csrf_header)]

OPEN_CONTACT = (ContactStatus.PLANNED, ContactStatus.MISSED)


def _draft_payload(body: VisitDraftIn) -> dict:
    """What is stored for a conflict: the drafted fields only."""
    return {
        "completed_on": body.completed_on.isoformat(),
        "completion_source": body.completion_source.value,
        "outcome_note": body.outcome_note,
        "measurements": [m.model_dump(mode="json") for m in body.measurements],
    }


def _apply(db: Session, staff_id: uuid.UUID, c: FollowUpContact, draft: dict, op_id: uuid.UUID) -> None:
    from datetime import date
    from decimal import Decimal

    from app.models.birth import CompletionSource
    from app.models.child_care import MeasurementKind

    done = date.fromisoformat(draft["completed_on"])
    complete_contact_row(c, staff_id, done, CompletionSource(draft["completion_source"]), draft.get("outcome_note"))
    for m in draft.get("measurements") or []:
        db.add(
            ChildMeasurement(
                child_id=c.child_id, kind=MeasurementKind(m["kind"]), other_name=m.get("other_name"), value=Decimal(str(m["value"])),
                unit=m["unit"], measured_on=done, source=MeasurementSource.MEASURED_HERE, recorded_by_staff_user_id=staff_id,
                sync_operation_id=op_id,
            )
        )


def _result(op: SyncOperation, c: FollowUpContact | None, conflict: SyncConflict | None, replayed: bool) -> SyncResultOut:
    return SyncResultOut(
        operation_id=str(op.operation_id), result=op.result.value, reason=op.result_reason, contact_id=str(op.contact_id),
        contact_version=c.version if c else None, conflict_id=str(conflict.id) if conflict else None, replayed=replayed,
    )


@router.post("/sync/visit-drafts", response_model=SyncResultOut, dependencies=_CSRF)
def sync_visit_draft(body: VisitDraftIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)) -> SyncResultOut:
    action = "sync.visit_draft"
    try:
        op_id = uuid.UUID(body.operation_id)
    except ValueError:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="The operation ID must be a UUID.") from None
    contact = db.execute(select(FollowUpContact).where(FollowUpContact.id == _uuid(body.contact_id)).with_for_update()).scalar_one_or_none()
    if contact is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    if contact.child_id is None and body.measurements:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Measurements are drafted only for a child's visit.")
    payload_hash = idempotency_service.hash_payload({"contact": body.contact_id, "base": body.base_version, **_draft_payload(body)})

    # 1. Once per operation ID: a replay returns the stored result.
    existing = db.get(SyncOperation, op_id)
    if existing is not None:
        if existing.staff_user_id != staff.id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
        if existing.payload_hash != payload_hash:
            raise HTTPException(status.HTTP_409_CONFLICT, detail="This operation ID was already used for a different draft.")
        conflict = db.execute(select(SyncConflict).where(SyncConflict.operation_id == op_id)).scalar_one_or_none()
        db.rollback()
        _audit(staff, action, "SyncOperation", op_id, replayed=True, sync_result=existing.result)
        return _result(existing, db.get(FollowUpContact, existing.contact_id), conflict, replayed=True)

    op = SyncOperation(
        operation_id=op_id, staff_user_id=staff.id, contact_id=contact.id, payload_hash=payload_hash,
        base_version=body.base_version, result=SyncResult.APPLIED, created_at=datetime.now(timezone.utc),
    )

    # 2. Authorization, re-checked now (membership, capability, assignment).
    membership = find_active_membership(db, staff.id, contact.facility_id)
    reason = None
    if membership is None:
        reason = "NOT_A_MEMBER"
    elif not has_capability([membership.role.value], Capability.MANAGE_FOLLOW_UP):
        reason = "ROLE_NOT_PERMITTED"
    elif staff.id not in (contact.owner_staff_user_id, contact.backup_staff_user_id):
        reason = "NOT_ASSIGNED"
    if reason is not None:
        op.result, op.result_reason = SyncResult.REJECTED, reason
        db.add(op)
        _commit(db)
        _audit(staff, action, "SyncOperation", op_id, AuditOutcome.DENIED, reason=reason)
        return _result(op, None, None, replayed=False)
    _membership_for(db, staff, contact.facility_id, action, "FollowUpContact", contact.id)  # notes the audit scope

    # 3. Stale base version or closed contact: a conflict, never an overwrite.
    conflict = None
    if contact.version != body.base_version or contact.status not in OPEN_CONTACT:
        op.result = SyncResult.CONFLICT
        op.result_reason = "ALREADY_CLOSED" if contact.status not in OPEN_CONTACT else "RECORD_CHANGED"
        db.add(op)
        db.flush()
        conflict = SyncConflict(
            operation_id=op_id, contact_id=contact.id, facility_id=contact.facility_id, drafted_by_staff_user_id=staff.id,
            draft=_draft_payload(body), base_version=body.base_version, server_version=contact.version,
            reason=op.result_reason, status=ConflictStatus.OPEN,
        )
        db.add(conflict)
    else:
        db.add(op)
        db.flush()
        _apply(db, staff.id, contact, _draft_payload(body), op_id)
    _commit(db)
    _audit(staff, action, "SyncOperation", op_id, sync_result=op.result, measurements=len(body.measurements))
    return _result(op, contact, conflict, replayed=False)


def _conflict_out(db: Session, c: SyncConflict) -> ConflictOut:
    contact = db.get(FollowUpContact, c.contact_id)
    return ConflictOut(
        id=str(c.id), operation_id=str(c.operation_id), contact_id=str(c.contact_id),
        contact_label=contact.label if contact else "", subject_name=_subject_name(db, contact.episode_id, contact.child_id) if contact else "",
        drafted_by_name=_name(db, c.drafted_by_staff_user_id), draft=c.draft, base_version=c.base_version,
        server_version=c.server_version, current_status=contact.status.value if contact else "", reason=c.reason,
        status=c.status.value, created_at=c.created_at, version=c.version,
    )


@router.get("/sync/conflicts", response_model=list[ConflictOut])
def list_conflicts(facility_id: str = Query(...), db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)) -> list[ConflictOut]:
    action = "sync.list_conflicts"
    fid = _uuid(facility_id)
    membership = _membership_for(db, staff, fid, action, "Facility", fid)
    _require_capability(staff, membership, Capability.RESOLVE_SYNC_CONFLICT, action, "Facility", fid)
    rows = db.execute(
        select(SyncConflict).where(SyncConflict.facility_id == fid, SyncConflict.status == ConflictStatus.OPEN).order_by(SyncConflict.created_at)
    ).scalars().all()
    _audit(staff, action, "Facility", fid, count=len(rows))
    return [_conflict_out(db, c) for c in rows]


@router.post("/sync/conflicts/{conflict_id}/resolve", response_model=ConflictOut, dependencies=_CSRF)
def resolve_conflict(
    conflict_id: str, body: ConflictResolveIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> ConflictOut:
    """An authorised person decides. APPLY_TO_CURRENT applies the drafted
    visit to the record as it is now (only if the contact is still open);
    DISCARD keeps the draft for the record and changes nothing."""
    action = "sync.resolve_conflict"
    c = db.execute(select(SyncConflict).where(SyncConflict.id == _uuid(conflict_id)).with_for_update()).scalar_one_or_none()
    if c is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    contact = db.execute(select(FollowUpContact).where(FollowUpContact.id == c.contact_id).with_for_update()).scalar_one()
    membership = _membership_for(db, staff, contact.facility_id, action, "SyncConflict", c.id)
    _require_capability(staff, membership, Capability.RESOLVE_SYNC_CONFLICT, action, "SyncConflict", c.id)
    _version(c.version, body.expected_version)
    if c.status is not ConflictStatus.OPEN:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Already resolved.")
    if body.action == "APPLY_TO_CURRENT":
        if contact.status not in OPEN_CONTACT:
            raise HTTPException(status.HTTP_409_CONFLICT, detail="The visit is already closed; discard the draft instead.")
        _apply(db, c.drafted_by_staff_user_id, contact, c.draft, c.operation_id)
        c.status = ConflictStatus.APPLIED
    else:
        c.status = ConflictStatus.DISCARDED
    c.resolved_by_staff_user_id, c.resolved_at = staff.id, _now()
    _commit(db)
    _audit(staff, action, "SyncConflict", c.id, decision=body.action)
    return _conflict_out(db, c)

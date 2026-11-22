"""SG5 part 1: the child's own care journey (W5-A2, W5-A3, W5-A4; F029-F032;
AT19, AT29).

The child record is its own access boundary (its facility). Nothing here
depends on the mother's pregnancy episode: closing that episode changes no
child record. Doses, measurements and milestones are recorded with their
source; nothing is interpreted, scored, scheduled or declared overdue.
Guardian links grant nothing until verified, and are checked live.
"""

import uuid
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.routers.birth import NOT_FOUND, Subject, _child_subject, _episode_subject, _require, _staff_at
from app.api.routers.care import OPEN_TASK_STATES, _audit, _commit, _name, _now, _uuid, _version
from app.core.db import get_db
from app.core.deps import get_current_staff, require_csrf_header
from app.domain.permissions import Capability, has_capability
from app.models.care import CareTask
from app.models.child_care import (
    ChildMeasurement,
    ChildMilestone,
    ChildPlan,
    ChildReferral,
    ChildReferralStatus,
    DatePrecision5,
    DoseEvidence,
    DoseSource,
    DoseStatus,
    GuardianLink,
    GuardianStatus,
    PlanStatus,
    VaccineDose,
    Verification,
)
from app.models.identity import AgePrecision, Person
from app.models.pregnancy import PregnancyEpisodeStatus
from app.models.staff import StaffUser
from app.schemas.child_care import (
    ChildCareOut,
    ChildPlanIn,
    ChildPlanOut,
    ChildReferralIn,
    ChildReferralOut,
    ChildReferralStepIn,
    DoseErrorIn,
    DoseOut,
    DoseRecordIn,
    DoseVerifyIn,
    GuardianCheckOut,
    GuardianIn,
    GuardianOut,
    GuardianRevokeIn,
    GuardianVerifyIn,
    MeasurementCorrectIn,
    MeasurementIn,
    MeasurementOut,
    MilestoneIn,
    MilestoneOut,
)
from app.services import idempotency_service
from app.services.guardian_access import guardian_access

router = APIRouter(tags=["child-care"])
_CSRF = [Depends(require_csrf_header)]


def _can(s: Subject, c: Capability) -> bool:
    return has_capability([s.membership.role.value], c)


# --- read ----------------------------------------------------------------------------------


def _plan_out(db: Session, p: ChildPlan) -> ChildPlanOut:
    return ChildPlanOut(
        id=str(p.id), version_no=p.version_no, status=p.status.value, schedule_reference=p.schedule_reference,
        note=p.note, approved_by_name=_name(db, p.approved_by_staff_user_id), approved_at=p.approved_at,
    )


def _dose_out(db: Session, d: VaccineDose) -> DoseOut:
    plan = db.get(ChildPlan, d.plan_id) if d.plan_id else None
    return DoseOut(
        id=str(d.id), vaccine=d.vaccine, dose_label=d.dose_label, planned_on=d.planned_on, status=d.status.value,
        given_on=d.given_on, given_on_precision=d.given_on_precision.value, source=d.source.value,
        provider_name=d.provider_name, evidence=d.evidence.value, verification=d.verification.value,
        verified_by_name=_name(db, d.verified_by_staff_user_id), verified_at=d.verified_at,
        recorded_by_name=_name(db, d.recorded_by_staff_user_id), plan_version=plan.version_no if plan else None,
        version=d.version,
    )


def _measurement_out(db: Session, m: ChildMeasurement) -> MeasurementOut:
    return MeasurementOut(
        id=str(m.id), kind=m.kind.value, other_name=m.other_name, value=format(m.value.normalize(), "f"), unit=m.unit,
        measured_on=m.measured_on, source=m.source.value, recorded_by_name=_name(db, m.recorded_by_staff_user_id),
        recorded_at=m.created_at, superseded_at=m.superseded_at, correction_reason=m.correction_reason,
    )


def _referral_out(db: Session, r: ChildReferral) -> ChildReferralOut:
    return ChildReferralOut(
        id=str(r.id), destination_name=r.destination_name, clinician_instruction=r.clinician_instruction,
        referred_by_name=_name(db, r.referred_by_staff_user_id), owner_name=_name(db, r.owner_staff_user_id),
        status=r.status.value, closure_reason=r.closure_reason, created_at=r.created_at, version=r.version,
    )


def _care_out(db: Session, s: Subject) -> ChildCareOut:
    assert s.child is not None
    cid = s.child.id
    plans = db.execute(select(ChildPlan).where(ChildPlan.child_id == cid).order_by(ChildPlan.version_no.desc())).scalars().all()
    active = next((p for p in plans if p.status is PlanStatus.ACTIVE), None)
    doses = db.execute(
        select(VaccineDose)
        .where(VaccineDose.child_id == cid, VaccineDose.entered_in_error_at.is_(None), VaccineDose.status != DoseStatus.CANCELLED)
        .order_by(VaccineDose.planned_on.asc().nulls_last(), VaccineDose.vaccine, VaccineDose.dose_label)
    ).scalars().all()
    measurements = db.execute(
        select(ChildMeasurement).where(ChildMeasurement.child_id == cid).order_by(ChildMeasurement.measured_on.desc(), ChildMeasurement.created_at.desc())
    ).scalars().all()
    milestones = db.execute(select(ChildMilestone).where(ChildMilestone.child_id == cid).order_by(ChildMilestone.reported_on.desc())).scalars().all()
    referrals = db.execute(select(ChildReferral).where(ChildReferral.child_id == cid).order_by(ChildReferral.created_at.desc())).scalars().all()
    return ChildCareOut(
        child_id=str(cid),
        plan=_plan_out(db, active) if active else None,
        plan_history=[_plan_out(db, p) for p in plans if p.status is not PlanStatus.ACTIVE],
        doses=[_dose_out(db, d) for d in doses],
        measurements=[_measurement_out(db, m) for m in measurements],
        milestones=[
            MilestoneOut(
                id=str(m.id), milestone=m.milestone, observation=m.observation.value, reported_on=m.reported_on,
                source=m.source.value, note=m.note, recorded_by_name=_name(db, m.recorded_by_staff_user_id), recorded_at=m.created_at,
            )
            for m in milestones
        ],
        referrals=[_referral_out(db, r) for r in referrals],
        can_approve_plan=_can(s, Capability.APPROVE_CHILD_PLAN),
        can_verify_doses=_can(s, Capability.VERIFY_VACCINE_DOSE),
        can_refer=_can(s, Capability.CREATE_REFERRAL),
    )


@router.get("/children/{child_id}/care", response_model=ChildCareOut)
def child_care(child_id: str, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)) -> ChildCareOut:
    s = _child_subject(db, staff, child_id, "child_care.read")
    assert s.child is not None
    _audit(staff, "child_care.read", "Child", s.child.id)
    return _care_out(db, s)


# --- the plan ----------------------------------------------------------------------------------


def _key(vaccine: str, dose: str) -> tuple[str, str]:
    return vaccine.strip().lower(), dose.strip().lower()


def _live_doses(db: Session, child_id: uuid.UUID, lock: bool = False) -> dict[tuple[str, str], VaccineDose]:
    q = select(VaccineDose).where(
        VaccineDose.child_id == child_id, VaccineDose.entered_in_error_at.is_(None), VaccineDose.status != DoseStatus.CANCELLED
    )
    if lock:
        q = q.with_for_update()
    return {_key(d.vaccine, d.dose_label): d for d in db.execute(q).scalars()}


@router.post("/children/{child_id}/plan", response_model=ChildCareOut, status_code=status.HTTP_201_CREATED, dependencies=_CSRF)
def approve_plan(child_id: str, body: ChildPlanIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)) -> ChildCareOut:
    """A clinician approves a new plan version. Planned doses are updated in
    place, removed ones are cancelled, recorded doses are never touched or
    duplicated. The app proposes no schedule."""
    action = "child_plan.approve"
    s = _child_subject(db, staff, child_id, action)
    _require(staff, s, Capability.APPROVE_CHILD_PLAN, action)
    assert s.child is not None
    cid = s.child.id
    previous = db.execute(
        select(ChildPlan).where(ChildPlan.child_id == cid, ChildPlan.status == PlanStatus.ACTIVE).with_for_update()
    ).scalar_one_or_none()
    number = (db.execute(select(func.max(ChildPlan.version_no)).where(ChildPlan.child_id == cid)).scalar() or 0) + 1
    if previous is not None:
        previous.status, previous.superseded_at = PlanStatus.SUPERSEDED, _now()
        db.flush()
    plan = ChildPlan(
        child_id=cid, version_no=number, status=PlanStatus.ACTIVE, schedule_reference=body.schedule_reference,
        note=body.note, approved_by_staff_user_id=staff.id, approved_at=_now(),
    )
    db.add(plan)
    db.flush()
    live = _live_doses(db, cid, lock=True)
    wanted = {_key(d.vaccine, d.dose_label): d for d in body.doses}
    added = updated = cancelled = 0
    for key, d in wanted.items():
        row = live.get(key)
        if row is None:
            db.add(
                VaccineDose(
                    child_id=cid, plan_id=plan.id, vaccine=d.vaccine, dose_label=d.dose_label, planned_on=d.planned_on,
                    status=DoseStatus.PLANNED, given_on_precision=DatePrecision5.UNKNOWN, source=DoseSource.UNKNOWN,
                    evidence=DoseEvidence.NONE, verification=Verification.NOT_APPLICABLE, recorded_by_staff_user_id=staff.id,
                )
            )
            added += 1
        elif row.status is DoseStatus.PLANNED:
            row.plan_id, row.planned_on = plan.id, d.planned_on
            updated += 1
        else:
            row.plan_id = plan.id  # already given/reported/unknown: kept as recorded
    for key, row in live.items():
        if key not in wanted and row.status is DoseStatus.PLANNED:
            row.status = DoseStatus.CANCELLED
            cancelled += 1
    _commit(db)
    _audit(staff, action, "ChildPlan", plan.id, version_no=number, added=added, updated=updated, cancelled=cancelled)
    return _care_out(db, s)


# --- doses -------------------------------------------------------------------------------------


@router.post("/children/{child_id}/doses", response_model=DoseOut, status_code=status.HTTP_201_CREATED, dependencies=_CSRF)
def record_dose(
    child_id: str,
    body: DoseRecordIn,
    response: Response,
    db: Session = Depends(get_db),
    staff: StaffUser = Depends(get_current_staff),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> DoseOut:
    """Records what is known about one dose. A planned or unknown dose is
    updated in place; a dose already given or reported is never recorded a
    second time (409)."""
    action = "dose.record"
    s = _child_subject(db, staff, child_id, action)
    _require(staff, s, Capability.RECORD_CHILD_CARE, action)
    if body.outcome == "ADMINISTERED":
        _require(staff, s, Capability.VERIFY_VACCINE_DOSE, action)
    assert s.child is not None
    claimed = None
    if idempotency_key:
        result = idempotency_service.claim(
            db, staff_user_id=staff.id, endpoint="POST /children/{id}/doses", key=idempotency_key,
            payload_hash=idempotency_service.hash_payload({"child": str(s.child.id), **body.model_dump(mode="json")}),
        )
        if result.payload_mismatch:
            raise HTTPException(status.HTTP_409_CONFLICT, detail="Idempotency key already used with a different request")
        if not result.won:
            row = db.get(VaccineDose, result.response_entity_id)
            if row is None:
                raise HTTPException(status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)
            response.status_code = status.HTTP_200_OK
            return _dose_out(db, row)
        claimed = result.idempotency_row_id
    live = _live_doses(db, s.child.id, lock=True)
    row = live.get(_key(body.vaccine, body.dose_label))
    if row is not None and row.status in (DoseStatus.ADMINISTERED, DoseStatus.REPORTED):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="This dose is already recorded. Mark it in error first if it is wrong.")
    if row is None:
        row = VaccineDose(child_id=s.child.id, vaccine=body.vaccine, dose_label=body.dose_label, recorded_by_staff_user_id=staff.id)
        db.add(row)
    row.status = DoseStatus(body.outcome)
    row.given_on, row.given_on_precision = body.given_on, body.given_on_precision
    row.provider_name, row.evidence = body.provider_name, body.evidence
    row.recorded_by_staff_user_id = staff.id
    if body.outcome == "ADMINISTERED":
        row.source, row.verification = DoseSource.GIVEN_HERE, Verification.VERIFIED
        row.verified_by_staff_user_id, row.verified_at = staff.id, _now()
    elif body.outcome == "REPORTED":
        row.source, row.verification = DoseSource.OUTSIDE, Verification.UNVERIFIED
        row.verified_by_staff_user_id, row.verified_at = None, None
    else:
        row.source, row.verification = DoseSource.UNKNOWN, Verification.NOT_APPLICABLE
        row.verified_by_staff_user_id, row.verified_at = None, None
    db.flush()
    if claimed is not None:
        idempotency_service.attach_result(db, idempotency_row_id=claimed, entity_id=row.id)
    _commit(db)
    _audit(staff, action, "VaccineDose", row.id, outcome=body.outcome)
    return _dose_out(db, row)


def _dose(db: Session, staff: StaffUser, dose_id: str, action: str) -> tuple[VaccineDose, Subject]:
    d = db.get(VaccineDose, _uuid(dose_id))
    if d is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)
    return d, _child_subject(db, staff, str(d.child_id), action)


@router.post("/doses/{dose_id}/verify", response_model=DoseOut, dependencies=_CSRF)
def verify_dose(dose_id: str, body: DoseVerifyIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)) -> DoseOut:
    action = "dose.verify"
    d, s = _dose(db, staff, dose_id, action)
    _require(staff, s, Capability.VERIFY_VACCINE_DOSE, action)
    _version(d.version, body.expected_version)
    if d.status is not DoseStatus.REPORTED or d.verification is not Verification.UNVERIFIED:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Only a reported, unverified dose can be verified.")
    d.evidence, d.verification = body.evidence, Verification.VERIFIED
    d.verified_by_staff_user_id, d.verified_at = staff.id, _now()
    _commit(db)
    _audit(staff, action, "VaccineDose", d.id, evidence=body.evidence)
    return _dose_out(db, d)


@router.post("/doses/{dose_id}/entered-in-error", response_model=DoseOut, dependencies=_CSRF)
def dose_in_error(dose_id: str, body: DoseErrorIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)) -> DoseOut:
    """Marks a recorded dose as entered in error (kept, not deleted). If it
    was on the plan, the planned dose is restored."""
    action = "dose.entered_in_error"
    d, s = _dose(db, staff, dose_id, action)
    _require(staff, s, Capability.VERIFY_VACCINE_DOSE, action)
    _version(d.version, body.expected_version)
    if d.entered_in_error_at is not None or d.status in (DoseStatus.PLANNED, DoseStatus.CANCELLED):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Only a recorded dose can be marked in error.")
    d.entered_in_error_at = _now()
    db.flush()
    if d.plan_id is not None:
        db.add(
            VaccineDose(
                child_id=d.child_id, plan_id=d.plan_id, vaccine=d.vaccine, dose_label=d.dose_label, planned_on=d.planned_on,
                status=DoseStatus.PLANNED, given_on_precision=DatePrecision5.UNKNOWN, source=DoseSource.UNKNOWN,
                evidence=DoseEvidence.NONE, verification=Verification.NOT_APPLICABLE, recorded_by_staff_user_id=staff.id,
            )
        )
    _commit(db)
    _audit(staff, action, "VaccineDose", d.id)
    return _dose_out(db, d)


# --- measurements and milestones -------------------------------------------------------------


def _new_measurement(s: Subject, staff: StaffUser, body: MeasurementIn) -> ChildMeasurement:
    assert s.child is not None
    return ChildMeasurement(
        child_id=s.child.id, kind=body.kind, other_name=body.other_name, value=body.value, unit=body.unit,
        measured_on=body.measured_on, source=body.source, recorded_by_staff_user_id=staff.id,
    )


@router.post("/children/{child_id}/measurements", response_model=MeasurementOut, status_code=status.HTTP_201_CREATED, dependencies=_CSRF)
def record_measurement(child_id: str, body: MeasurementIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)) -> MeasurementOut:
    action = "measurement.record"
    s = _child_subject(db, staff, child_id, action)
    _require(staff, s, Capability.RECORD_CHILD_CARE, action)
    m = _new_measurement(s, staff, body)
    db.add(m)
    _commit(db)
    _audit(staff, action, "ChildMeasurement", m.id, kind=body.kind)
    return _measurement_out(db, m)


@router.post("/measurements/{measurement_id}/correct", response_model=MeasurementOut, status_code=status.HTTP_201_CREATED, dependencies=_CSRF)
def correct_measurement(
    measurement_id: str, body: MeasurementCorrectIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> MeasurementOut:
    action = "measurement.correct"
    old = db.get(ChildMeasurement, _uuid(measurement_id))
    if old is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)
    s = _child_subject(db, staff, str(old.child_id), action)
    _require(staff, s, Capability.RECORD_CHILD_CARE, action)
    if old.superseded_at is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="This value was already corrected.")
    new = _new_measurement(s, staff, body)
    new.correction_reason = body.correction_reason
    db.add(new)
    db.flush()
    old.superseded_at, old.superseded_by_id = _now(), new.id
    _commit(db)
    _audit(staff, action, "ChildMeasurement", new.id, corrects=str(old.id), reason=body.correction_reason)
    return _measurement_out(db, new)


@router.post("/children/{child_id}/milestones", response_model=MilestoneOut, status_code=status.HTTP_201_CREATED, dependencies=_CSRF)
def record_milestone(child_id: str, body: MilestoneIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)) -> MilestoneOut:
    action = "milestone.record"
    s = _child_subject(db, staff, child_id, action)
    _require(staff, s, Capability.RECORD_CHILD_CARE, action)
    assert s.child is not None
    m = ChildMilestone(
        child_id=s.child.id, milestone=body.milestone, observation=body.observation, reported_on=body.reported_on,
        source=body.source, note=body.note, recorded_by_staff_user_id=staff.id,
    )
    db.add(m)
    _commit(db)
    _audit(staff, action, "ChildMilestone", m.id)
    return MilestoneOut(
        id=str(m.id), milestone=m.milestone, observation=m.observation.value, reported_on=m.reported_on, source=m.source.value,
        note=m.note, recorded_by_name=_name(db, m.recorded_by_staff_user_id), recorded_at=m.created_at,
    )


# --- child referrals -----------------------------------------------------------------------------

REFERRAL_NEXT: dict[ChildReferralStatus, tuple[ChildReferralStatus, ...]] = {
    ChildReferralStatus.SENT: (ChildReferralStatus.CONTACTED, ChildReferralStatus.ATTENDED, ChildReferralStatus.CLOSED),
    ChildReferralStatus.CONTACTED: (ChildReferralStatus.ATTENDED, ChildReferralStatus.CLOSED),
    ChildReferralStatus.ATTENDED: (ChildReferralStatus.ADVICE_RECEIVED, ChildReferralStatus.CLOSED),
    ChildReferralStatus.ADVICE_RECEIVED: (ChildReferralStatus.CLOSED,),
    ChildReferralStatus.CLOSED: (),
}


@router.post("/children/{child_id}/referrals", response_model=ChildReferralOut, status_code=status.HTTP_201_CREATED, dependencies=_CSRF)
def refer_child(
    child_id: str,
    body: ChildReferralIn,
    response: Response,
    db: Session = Depends(get_db),
    staff: StaffUser = Depends(get_current_staff),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> ChildReferralOut:
    action = "child_referral.create"
    s = _child_subject(db, staff, child_id, action)
    _require(staff, s, Capability.CREATE_REFERRAL, action)
    assert s.child is not None
    claimed = None
    if idempotency_key:
        result = idempotency_service.claim(
            db, staff_user_id=staff.id, endpoint="POST /children/{id}/referrals", key=idempotency_key,
            payload_hash=idempotency_service.hash_payload({"child": str(s.child.id), **body.model_dump(mode="json")}),
        )
        if result.payload_mismatch:
            raise HTTPException(status.HTTP_409_CONFLICT, detail="Idempotency key already used with a different request")
        if not result.won:
            existing = db.get(ChildReferral, result.response_entity_id)
            if existing is None:
                raise HTTPException(status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)
            response.status_code = status.HTTP_200_OK
            return _referral_out(db, existing)
        claimed = result.idempotency_row_id
    owner = _staff_at(db, body.owner_staff_user_id, s.child.facility_id, "follow-up owner")
    assert owner is not None
    r = ChildReferral(
        child_id=s.child.id, facility_id=s.child.facility_id, destination_name=body.destination_name,
        clinician_instruction=body.clinician_instruction, referred_by_staff_user_id=staff.id, owner_staff_user_id=owner,
        status=ChildReferralStatus.SENT,
    )
    db.add(r)
    db.flush()
    if claimed is not None:
        idempotency_service.attach_result(db, idempotency_row_id=claimed, entity_id=r.id)
    _commit(db)
    _audit(staff, action, "ChildReferral", r.id)
    return _referral_out(db, r)


@router.post("/child-referrals/{referral_id}/step", response_model=ChildReferralOut, dependencies=_CSRF)
def step_child_referral(
    referral_id: str, body: ChildReferralStepIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> ChildReferralOut:
    action = "child_referral.step"
    r = db.get(ChildReferral, _uuid(referral_id))
    if r is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)
    s = _child_subject(db, staff, str(r.child_id), action)
    _require(staff, s, Capability.RECORD_CHILD_CARE, action)
    _version(r.version, body.expected_version)
    target = ChildReferralStatus(body.to)
    if target not in REFERRAL_NEXT[r.status]:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=f"Cannot change from {r.status.value} to {target.value}.")
    if (target is ChildReferralStatus.CLOSED) != (body.closure_reason is not None):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Closing needs a reason, and only closing takes one.")
    r.status, r.closure_reason = target, body.closure_reason
    _commit(db)
    _audit(staff, action, "ChildReferral", r.id, to=target)
    return _referral_out(db, r)


# --- guardians -------------------------------------------------------------------------------------


def _guardian_out(db: Session, g: GuardianLink) -> GuardianOut:
    person = db.get(Person, g.guardian_person_id)
    return GuardianOut(
        id=str(g.id), guardian_person_id=str(g.guardian_person_id), guardian_name=person.full_name if person else "",
        relationship=g.relationship.value, status=g.status.value, scopes=list(g.scopes),
        evidence=g.evidence.value if g.evidence else None, verified_by_name=_name(db, g.verified_by_staff_user_id),
        verified_at=g.verified_at, expires_at=g.expires_at, revoked_at=g.revoked_at, revoke_reason=g.revoke_reason,
        version=g.version,
    )


@router.get("/children/{child_id}/guardians", response_model=list[GuardianOut])
def list_guardians(child_id: str, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)) -> list[GuardianOut]:
    s = _child_subject(db, staff, child_id, "guardian.list")
    assert s.child is not None
    rows = db.execute(select(GuardianLink).where(GuardianLink.child_id == s.child.id).order_by(GuardianLink.created_at)).scalars().all()
    _audit(staff, "guardian.list", "Child", s.child.id, count=len(rows))
    return [_guardian_out(db, g) for g in rows]


@router.post("/children/{child_id}/guardians", response_model=GuardianOut, status_code=status.HTTP_201_CREATED, dependencies=_CSRF)
def add_guardian(child_id: str, body: GuardianIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)) -> GuardianOut:
    """Records a claimed relationship. It is UNVERIFIED and grants nothing.
    No phone number is taken: a phone never establishes who someone is."""
    action = "guardian.add"
    s = _child_subject(db, staff, child_id, action)
    _require(staff, s, Capability.RECORD_CHILD_CARE, action)
    assert s.child is not None
    person = Person(full_name=body.full_name, registering_facility_id=s.child.facility_id, created_by_staff_user_id=staff.id, age_precision=AgePrecision.UNKNOWN)
    db.add(person)
    db.flush()
    g = GuardianLink(
        child_id=s.child.id, guardian_person_id=person.id, relationship=body.relationship, status=GuardianStatus.UNVERIFIED,
        scopes=list(dict.fromkeys(body.scopes)), recorded_by_staff_user_id=staff.id,
    )
    db.add(g)
    _commit(db)
    _audit(staff, action, "GuardianLink", g.id, relationship=body.relationship)
    return _guardian_out(db, g)


def _link(db: Session, staff: StaffUser, link_id: str, action: str) -> tuple[GuardianLink, Subject]:
    g = db.get(GuardianLink, _uuid(link_id))
    if g is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)
    return g, _child_subject(db, staff, str(g.child_id), action)


@router.post("/guardian-links/{link_id}/verify", response_model=GuardianOut, dependencies=_CSRF)
def verify_guardian(link_id: str, body: GuardianVerifyIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)) -> GuardianOut:
    action = "guardian.verify"
    g, s = _link(db, staff, link_id, action)
    _require(staff, s, Capability.VERIFY_GUARDIAN, action)
    _version(g.version, body.expected_version)
    if g.status is not GuardianStatus.UNVERIFIED:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Only an unverified link can be verified.")
    g.status, g.evidence = GuardianStatus.VERIFIED, body.evidence
    g.verified_by_staff_user_id, g.verified_at = staff.id, _now()
    g.expires_at = _now() + timedelta(days=body.valid_days)
    _commit(db)
    _audit(staff, action, "GuardianLink", g.id, evidence=body.evidence)
    return _guardian_out(db, g)


@router.post("/guardian-links/{link_id}/revoke", response_model=GuardianOut, dependencies=_CSRF)
def revoke_guardian(link_id: str, body: GuardianRevokeIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)) -> GuardianOut:
    action = "guardian.revoke"
    g, s = _link(db, staff, link_id, action)
    _require(staff, s, Capability.VERIFY_GUARDIAN, action)
    _version(g.version, body.expected_version)
    if g.status is GuardianStatus.REVOKED:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Already revoked.")
    g.status, g.revoke_reason = GuardianStatus.REVOKED, body.reason
    g.revoked_at, g.revoked_by_staff_user_id = _now(), staff.id
    _commit(db)
    _audit(staff, action, "GuardianLink", g.id, reason=body.reason)
    return _guardian_out(db, g)


@router.get("/guardian-links/{link_id}/check", response_model=GuardianCheckOut)
def check_guardian(
    link_id: str,
    scope: str = Query(..., pattern="^(NEXT_STEP|REMINDERS|CHILD_RECORD)$"),
    db: Session = Depends(get_db),
    staff: StaffUser = Depends(get_current_staff),
) -> GuardianCheckOut:
    """Staff ask before sharing anything about the child with this person
    (D07 option 3: there is no guardian sign-in). Checked live, audited."""
    action = "guardian.check"
    g, _s = _link(db, staff, link_id, action)
    allowed, reason = guardian_access(db, g.child_id, g.guardian_person_id, scope, _now())
    _audit(staff, action, "GuardianLink", g.id, scope=scope, allowed=allowed)
    return GuardianCheckOut(allowed=allowed, reason=reason)


# --- closing the mother's episode (AT19) ------------------------------------------------------------


class EpisodeCloseIn(BaseModel):
    reason: str = Field(pattern="^(CARE_COMPLETED|LOSS_FOLLOW_UP_COMPLETED|MOVED_AWAY|RECORDED_IN_ERROR|OTHER)$")


class EpisodeCloseOut(BaseModel):
    episode_id: str
    status: str
    closure_reason: str
    closed_at: datetime
    open_maternal_tasks: int
    children_unaffected: int


@router.post("/pregnancy-episodes/{episode_id}/close", response_model=EpisodeCloseOut, dependencies=_CSRF)
def close_episode(episode_id: str, body: EpisodeCloseIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)) -> EpisodeCloseOut:
    """A clinician closes the mother's pregnancy record. Children are their
    own records and are not changed; open maternal tasks are not closed
    silently (they stay open and are counted)."""
    from app.models.birth import Child

    action = "episode.close"
    s = _episode_subject(db, staff, episode_id, action)
    _require(staff, s, Capability.RECORD_DISCHARGE, action)
    episode = s.episode
    assert episode is not None
    if episode.status is not PregnancyEpisodeStatus.ACTIVE:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="This record is already closed.")
    episode.status, episode.closed_at, episode.closure_reason = PregnancyEpisodeStatus.CLOSED, _now(), body.reason
    open_tasks = len(
        db.execute(select(CareTask).where(CareTask.episode_id == episode.id, CareTask.status.in_(OPEN_TASK_STATES))).scalars().all()
    )
    children = len(db.execute(select(Child).where(Child.episode_id == episode.id)).scalars().all())
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, detail="The record changed. Reload.") from None
    _audit(staff, action, "PregnancyEpisode", episode.id, reason=body.reason, open_tasks=open_tasks)
    assert episode.closed_at is not None
    return EpisodeCloseOut(
        episode_id=str(episode.id), status=episode.status.value, closure_reason=body.reason, closed_at=episode.closed_at,
        open_maternal_tasks=open_tasks, children_unaffected=children,
    )

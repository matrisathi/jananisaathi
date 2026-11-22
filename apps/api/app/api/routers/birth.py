"""SG4: birth, children, per-subject discharge/readmission, reported loss with
message pause, transfer with an accept step, postnatal/newborn follow-up,
private concerns and family-planning notes (W4-A3, W4-A4, W4-B1..B3;
F021-F028; AT15-AT18, AT29).

Authorization, as everywhere: the record's facility is looked up on the
server, the caller must hold a live membership there, and the role must
have the capability in the role-capability table. Organisation and facility
ids in a request body are never trusted for access. Every action is audited
with ids and categories only, never names, free text or clinical detail.

Nothing here is clinical judgement. No metric clears a discharge; no date is
proposed; a loss pause is protective and is lifted only by a clinician.
"""

import uuid
from dataclasses import dataclass
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.routers.care import (
    OPEN_APPOINTMENT_STATES,
    OPEN_TASK_STATES,
    _audit,
    _commit,
    _membership_for,
    _name,
    _now,
    _require_capability,
    _uuid,
    _version,
)
from app.core.db import get_db
from app.core.deps import find_active_membership, get_current_staff, require_csrf_header
from app.domain.permissions import Capability, has_capability
from app.models.audit import AuditOutcome
from app.models.birth import (
    BabyOutcome,
    BirthEvent,
    BirthOutcomeRecord,
    Child,
    ConcernStatus,
    ContactStatus,
    DatePrecision,
    Discharge,
    FamilyPlanningNote,
    FollowUpContact,
    LossKind,
    LossReport,
    LossReportSource,
    LossStatus,
    MessagePause,
    PauseSubject,
    PrivateConcern,
    Readmission,
    Transfer,
    TransferStatus,
)
from app.models.care import Appointment, CareTask, TaskKind, TaskStatus
from app.models.facility import Facility
from app.models.identity import AgePrecision, Person
from app.models.messaging import MessagePurpose, MessageSubject
from app.models.pregnancy import PregnancyEpisode, PregnancyEpisodeStatus
from app.models.records import Referral, ReferralStatus
from app.models.staff import StaffMembership, StaffUser
from app.schemas.birth import (
    BabyOut,
    BirthCorrectIn,
    BirthEventOut,
    BirthIn,
    BirthOut,
    ChildDetailOut,
    ChildIn,
    ChildSummary,
    ChildUpdateIn,
    ConcernCloseIn,
    ConcernIn,
    ConcernListOut,
    ConcernOut,
    ContactCompleteIn,
    ContactIn,
    ContactOut,
    ContactStatusIn,
    ContactUpdateIn,
    DestinationOut,
    DestinationStaff,
    DischargeCorrectIn,
    DischargeIn,
    DischargeOut,
    FamilyPlanningIn,
    FamilyPlanningOut,
    LossConfirmIn,
    LossReportIn,
    LossReportOut,
    MotherEventsOut,
    PauseLiftIn,
    PauseOut,
    ReadmissionIn,
    ReadmissionOut,
    TransferIn,
    TransferOut,
    TransferRespondIn,
)
from app.services import idempotency_service, message_pause

router = APIRouter(tags=["birth"])
_CSRF = [Depends(require_csrf_header)]
NOT_FOUND = "Not found"


# --- subjects ------------------------------------------------------------------------------


@dataclass
class Subject:
    """The mother (her episode) or one child, with the caller's membership at
    the record's facility (already checked)."""

    kind: str  # "MOTHER" or "CHILD"
    episode: PregnancyEpisode | None
    child: Child | None
    membership: StaffMembership

    @property
    def facility_id(self) -> uuid.UUID:
        if self.child is not None:
            return self.child.facility_id
        assert self.episode is not None
        return self.episode.facility_id

    @property
    def entity(self) -> tuple[str, uuid.UUID]:
        if self.child is not None:
            return "Child", self.child.id
        assert self.episode is not None
        return "PregnancyEpisode", self.episode.id

    def ids(self) -> dict[str, uuid.UUID | None]:
        return {
            "episode_id": self.episode.id if self.child is None and self.episode is not None else None,
            "child_id": self.child.id if self.child is not None else None,
        }


def _episode_subject(db: Session, staff: StaffUser, episode_id: str, action: str) -> Subject:
    episode = db.get(PregnancyEpisode, _uuid(episode_id))
    if episode is None:
        _audit(staff, action, "PregnancyEpisode", episode_id, AuditOutcome.DENIED, reason="not_found")
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)
    membership = _membership_for(db, staff, episode.facility_id, action, "PregnancyEpisode", episode.id)
    return Subject("MOTHER", episode, None, membership)


def _child_subject(db: Session, staff: StaffUser, child_id: str, action: str) -> Subject:
    child = db.get(Child, _uuid(child_id))
    if child is None:
        _audit(staff, action, "Child", child_id, AuditOutcome.DENIED, reason="not_found")
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)
    membership = _membership_for(db, staff, child.facility_id, action, "Child", child.id)
    episode = db.get(PregnancyEpisode, child.episode_id) if child.episode_id else None
    return Subject("CHILD", episode, child, membership)


def _subject_of(db: Session, staff: StaffUser, row: object, action: str) -> Subject:
    """For a per-subject row (episode_id XOR child_id)."""
    child_id = getattr(row, "child_id", None)
    if child_id is not None:
        return _child_subject(db, staff, str(child_id), action)
    return _episode_subject(db, staff, str(row.episode_id), action)  # type: ignore[attr-defined]


def _require(staff: StaffUser, s: Subject, capability: Capability, action: str) -> None:
    entity_type, entity_id = s.entity
    _require_capability(staff, s.membership, capability, action, entity_type, entity_id)


def _can(s: Subject, capability: Capability) -> bool:
    return has_capability([s.membership.role.value], capability)


def _staff_at(db: Session, staff_id_raw: str | None, facility_id: uuid.UUID, label: str) -> uuid.UUID | None:
    """An active account with a live membership at the facility, or 422."""
    if staff_id_raw is None:
        return None
    try:
        staff_id = uuid.UUID(staff_id_raw)
    except ValueError:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Choose a {label} who works at this facility.") from None
    user = db.get(StaffUser, staff_id)
    if user is None or not user.active or find_active_membership(db, staff_id, facility_id) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Choose a {label} who works at this facility.")
    return staff_id


def _facility_name(db: Session, facility_id: uuid.UUID | None) -> str:
    f = db.get(Facility, facility_id) if facility_id else None
    return f.name if f else ""


def _person_name(db: Session, person_id: uuid.UUID | None) -> str | None:
    p = db.get(Person, person_id) if person_id else None
    return p.full_name if p else None


def _subject_name(db: Session, episode_id: uuid.UUID | None, child_id: uuid.UUID | None) -> str:
    if child_id is not None:
        child = db.get(Child, child_id)
        return (_person_name(db, child.person_id) if child else None) or ""
    episode = db.get(PregnancyEpisode, episode_id) if episode_id else None
    return (_person_name(db, episode.mother_person_id) if episode else None) or ""


def _child_out(db: Session, c: Child) -> ChildSummary:
    return ChildSummary(
        id=str(c.id),
        person_id=str(c.person_id),
        full_name=_person_name(db, c.person_id) or "",
        birth_order=c.birth_order,
        birth_date=c.birth_date,
        birth_date_precision=c.birth_date_precision.value,
        birth_time=c.birth_time,
        facility_id=str(c.facility_id),
        facility_name=_facility_name(db, c.facility_id),
        episode_id=str(c.episode_id) if c.episode_id else None,
        mother_person_id=str(c.mother_person_id) if c.mother_person_id else None,
        mother_name=_person_name(db, c.mother_person_id),
        version=c.version,
    )


def _person_age_fields(birth_date: date | None, precision: DatePrecision) -> dict[str, object]:
    """The child's Person keeps the same knowledge, never more: only an exact
    date becomes a date of birth; anything else is an unknown age."""
    if precision is DatePrecision.EXACT and birth_date is not None:
        return {"age_precision": AgePrecision.EXACT_DOB, "date_of_birth": birth_date}
    return {"age_precision": AgePrecision.UNKNOWN, "date_of_birth": None}


# --- birth ---------------------------------------------------------------------------------


def _birth_event_out(db: Session, b: BirthEvent) -> BirthEventOut:
    return BirthEventOut(
        id=str(b.id),
        occurred_on=b.occurred_on,
        date_precision=b.date_precision.value,
        occurred_time=b.occurred_time,
        place=b.place.value,
        source=b.source.value,
        baby_count=b.baby_count,
        facility_summary=b.facility_summary,
        recorded_by_name=_name(db, b.recorded_by_staff_user_id),
        recorded_at=b.created_at,
        superseded_at=b.superseded_at,
        correction_reason=b.correction_reason,
        version=b.version,
    )


def _birth_out(db: Session, episode: PregnancyEpisode) -> BirthOut:
    events = db.execute(
        select(BirthEvent).where(BirthEvent.episode_id == episode.id).order_by(BirthEvent.created_at.desc())
    ).scalars().all()
    current = next((e for e in events if e.superseded_at is None), None)
    outcomes = db.execute(
        select(BirthOutcomeRecord).where(BirthOutcomeRecord.episode_id == episode.id).order_by(BirthOutcomeRecord.baby_order)
    ).scalars().all()
    babies = []
    for o in outcomes:
        child = db.get(Child, o.child_id) if o.child_id else None
        babies.append(BabyOut(baby_order=o.baby_order, outcome=o.outcome.value, child=_child_out(db, child) if child else None))
    return BirthOut(
        episode_id=str(episode.id),
        current=_birth_event_out(db, current) if current else None,
        history=[_birth_event_out(db, e) for e in events if e.superseded_at is not None],
        babies=babies,
    )


@router.get("/pregnancy-episodes/{episode_id}/birth", response_model=BirthOut)
def get_birth(episode_id: str, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)) -> BirthOut:
    s = _episode_subject(db, staff, episode_id, "birth.read")
    assert s.episode is not None
    _audit(staff, "birth.read", "PregnancyEpisode", s.episode.id)
    return _birth_out(db, s.episode)


@router.post(
    "/pregnancy-episodes/{episode_id}/birth", response_model=BirthOut, status_code=status.HTTP_201_CREATED, dependencies=_CSRF
)
def record_birth(
    episode_id: str,
    body: BirthIn,
    response: Response,
    db: Session = Depends(get_db),
    staff: StaffUser = Depends(get_current_staff),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> BirthOut:
    """One birth event and one outcome per baby; each live-born baby gets its
    own person and child record (twins are two people, never one record)."""
    action = "birth.record"
    s = _episode_subject(db, staff, episode_id, action)
    _require(staff, s, Capability.RECORD_BIRTH, action)
    episode = s.episode
    assert episode is not None
    claimed: uuid.UUID | None = None
    if idempotency_key:
        result = idempotency_service.claim(
            db,
            staff_user_id=staff.id,
            endpoint="POST /pregnancy-episodes/{id}/birth",
            key=idempotency_key,
            payload_hash=idempotency_service.hash_payload({"episode": str(episode.id), **body.model_dump(mode="json")}),
        )
        if result.payload_mismatch:
            raise HTTPException(status.HTTP_409_CONFLICT, detail="Idempotency key already used with a different request")
        if not result.won:
            response.status_code = status.HTTP_200_OK
            return _birth_out(db, episode)
        claimed = result.idempotency_row_id
    if episode.status is not PregnancyEpisodeStatus.ACTIVE:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="This pregnancy record is closed.")
    existing = db.execute(
        select(BirthEvent).where(BirthEvent.episode_id == episode.id, BirthEvent.superseded_at.is_(None))
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="A birth is already recorded. Correct it instead.")

    event = BirthEvent(
        episode_id=episode.id,
        facility_id=episode.facility_id,
        occurred_on=body.occurred_on,
        date_precision=body.date_precision,
        occurred_time=body.occurred_time,
        place=body.place,
        source=body.source,
        baby_count=len(body.babies),
        facility_summary=body.facility_summary,
        recorded_by_staff_user_id=staff.id,
    )
    db.add(event)
    db.flush()
    live = 0
    for order, baby in enumerate(body.babies, start=1):
        child_id = None
        if baby.outcome is BabyOutcome.LIVE_BIRTH:
            assert baby.full_name is not None
            person = Person(
                full_name=baby.full_name,
                registering_facility_id=episode.facility_id,
                created_by_staff_user_id=staff.id,
                **_person_age_fields(body.occurred_on, body.date_precision),
            )
            db.add(person)
            db.flush()
            child = Child(
                person_id=person.id,
                facility_id=episode.facility_id,
                mother_person_id=episode.mother_person_id,
                episode_id=episode.id,
                birth_order=order,
                birth_date=body.occurred_on,
                birth_date_precision=body.date_precision,
                birth_time=body.occurred_time,
                source=body.source,
                created_by_staff_user_id=staff.id,
            )
            db.add(child)
            db.flush()
            child_id = child.id
            live += 1
        db.add(
            BirthOutcomeRecord(
                episode_id=episode.id, baby_order=order, outcome=baby.outcome, child_id=child_id,
                recorded_by_staff_user_id=staff.id,
            )
        )
    stillbirths = sum(1 for b in body.babies if b.outcome is BabyOutcome.STILLBIRTH)
    pause: MessagePause | None = None
    if stillbirths:
        # A recorded stillbirth is a reported loss of the pregnancy: messages
        # about the pregnancy pause at once (F026). Live-born siblings' and
        # the mother's own messages are not affected.
        report = LossReport(
            episode_id=episode.id,
            facility_id=episode.facility_id,
            reported_kind=LossKind.STILLBIRTH,
            report_source=LossReportSource.FACILITY_RECORD,
            reported_by_staff_user_id=staff.id,
            reported_at=_now(),
            status=LossStatus.REPORTED,
        )
        db.add(report)
        db.flush()
        pause = message_pause.start_pause(
            db, subject_kind=PauseSubject.PREGNANCY, episode_id=episode.id, child_id=None,
            facility_id=episode.facility_id, loss_report_id=report.id, staff_user_id=staff.id,
        )
    if claimed is not None:
        idempotency_service.attach_result(db, idempotency_row_id=claimed, entity_id=event.id)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, detail="A birth is already recorded. Reload.") from None
    _audit(
        staff, action, "BirthEvent", event.id, episode_id=str(episode.id), babies=len(body.babies), live_births=live,
        stillbirths=stillbirths, paused=pause.paused_count if pause else 0,
    )
    return _birth_out(db, episode)


@router.post("/pregnancy-episodes/{episode_id}/birth/correct", response_model=BirthOut, dependencies=_CSRF)
def correct_birth(
    episode_id: str, body: BirthCorrectIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> BirthOut:
    """A correction adds a new event and keeps the earlier one (superseded).
    The children and outcomes are separate records and are not changed."""
    action = "birth.correct"
    s = _episode_subject(db, staff, episode_id, action)
    _require(staff, s, Capability.RECORD_BIRTH, action)
    assert s.episode is not None
    old = db.execute(
        select(BirthEvent)
        .where(BirthEvent.episode_id == s.episode.id, BirthEvent.superseded_at.is_(None))
        .with_for_update()
    ).scalar_one_or_none()
    if old is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="No birth is recorded yet.")
    _version(old.version, body.expected_version)
    new = BirthEvent(
        episode_id=old.episode_id,
        facility_id=old.facility_id,
        occurred_on=body.occurred_on,
        date_precision=body.date_precision,
        occurred_time=body.occurred_time,
        place=body.place,
        source=body.source,
        baby_count=old.baby_count,
        facility_summary=body.facility_summary,
        recorded_by_staff_user_id=staff.id,
        correction_reason=body.correction_reason,
    )
    old.superseded_at = _now()
    db.flush()  # the old row stops being current before the new one is inserted
    db.add(new)
    db.flush()
    old.superseded_by_id = new.id
    _commit(db)
    _audit(staff, action, "BirthEvent", new.id, corrects=str(old.id))
    return _birth_out(db, s.episode)


# --- children ------------------------------------------------------------------------------


@router.post("/children", response_model=ChildSummary, status_code=status.HTTP_201_CREATED, dependencies=_CSRF)
def create_child(body: ChildIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)) -> ChildSummary:
    """An existing child with incomplete history (F022, AT29): no pregnancy
    episode or mother is required, and nothing missing is filled in."""
    action = "child.create"
    facility_id = _uuid(body.facility_id)
    membership = _membership_for(db, staff, facility_id, action, "Facility", facility_id)
    _require_capability(staff, membership, Capability.REGISTER_MOTHER, action, "Facility", facility_id)
    facility = db.get(Facility, facility_id)
    if facility is None or not facility.active:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)
    mother_id = None
    if body.mother_person_id is not None:
        mother = db.get(Person, _uuid(body.mother_person_id))
        if mother is None or mother.registering_facility_id != facility_id:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Choose a mother registered at this facility.")
        mother_id = mother.id
    episode_id = None
    if body.episode_id is not None:
        episode = db.get(PregnancyEpisode, _uuid(body.episode_id))
        if episode is None or episode.facility_id != facility_id or (mother_id is not None and episode.mother_person_id != mother_id):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="That pregnancy record does not match.")
        episode_id = episode.id
        mother_id = mother_id or episode.mother_person_id
    person = Person(
        full_name=body.full_name,
        registering_facility_id=facility_id,
        created_by_staff_user_id=staff.id,
        **_person_age_fields(body.birth_date, body.birth_date_precision),
    )
    db.add(person)
    db.flush()
    child = Child(
        person_id=person.id,
        facility_id=facility_id,
        mother_person_id=mother_id,
        episode_id=episode_id,
        birth_date=body.birth_date,
        birth_date_precision=body.birth_date_precision,
        source=body.source,
        created_by_staff_user_id=staff.id,
    )
    db.add(child)
    _commit(db)
    _audit(staff, action, "Child", child.id, with_mother=mother_id is not None, with_episode=episode_id is not None)
    return _child_out(db, child)


@router.get("/children", response_model=list[ChildSummary])
def list_children(
    facility_id: str = Query(...),
    q: str | None = Query(default=None, max_length=100),
    db: Session = Depends(get_db),
    staff: StaffUser = Depends(get_current_staff),
) -> list[ChildSummary]:
    action = "child.list"
    fid = _uuid(facility_id)
    _membership_for(db, staff, fid, action, "Facility", fid)
    query = select(Child).join(Person, Person.id == Child.person_id).where(Child.facility_id == fid)
    if q and q.strip():
        query = query.where(Person.full_name.ilike(f"%{q.strip()}%"))
    rows = db.execute(query.order_by(Child.created_at.desc()).limit(100)).scalars().all()
    _audit(staff, action, "Facility", fid, count=len(rows), searched=bool(q))
    return [_child_out(db, c) for c in rows]


def _discharges(db: Session, **where: uuid.UUID | None) -> list[DischargeOut]:
    query = select(Discharge)
    for k, v in where.items():
        query = query.where(getattr(Discharge, k) == v) if v is not None else query.where(getattr(Discharge, k).is_(None))
    return [_discharge_out(db, d) for d in db.execute(query.order_by(Discharge.created_at.desc())).scalars()]


def _readmissions(db: Session, **where: uuid.UUID | None) -> list[ReadmissionOut]:
    query = select(Readmission)
    for k, v in where.items():
        query = query.where(getattr(Readmission, k) == v) if v is not None else query.where(getattr(Readmission, k).is_(None))
    return [
        ReadmissionOut(
            id=str(r.id), kind=r.kind.value, admitted_on=r.admitted_on, date_precision=r.date_precision.value,
            care_facility_name=r.care_facility_name, source=r.source.value, summary=r.summary,
            recorded_by_name=_name(db, r.recorded_by_staff_user_id), recorded_at=r.created_at,
        )
        for r in db.execute(query.order_by(Readmission.created_at.desc())).scalars()
    ]


def _losses(db: Session, **where: uuid.UUID | None) -> list[LossReportOut]:
    query = select(LossReport)
    for k, v in where.items():
        query = query.where(getattr(LossReport, k) == v) if v is not None else query.where(getattr(LossReport, k).is_(None))
    return [_loss_out(db, r) for r in db.execute(query.order_by(LossReport.created_at.desc())).scalars()]


def _transfers(db: Session, **where: uuid.UUID | None) -> list[TransferOut]:
    query = select(Transfer)
    for k, v in where.items():
        query = query.where(getattr(Transfer, k) == v) if v is not None else query.where(getattr(Transfer, k).is_(None))
    return [_transfer_out(db, t) for t in db.execute(query.order_by(Transfer.created_at.desc())).scalars()]


def _contacts(db: Session, **where: uuid.UUID | None) -> list[ContactOut]:
    query = select(FollowUpContact)
    for k, v in where.items():
        query = (
            query.where(getattr(FollowUpContact, k) == v) if v is not None else query.where(getattr(FollowUpContact, k).is_(None))
        )
    return [_contact_out(db, c) for c in db.execute(query.order_by(FollowUpContact.planned_on)).scalars()]


@router.get("/children/{child_id}", response_model=ChildDetailOut)
def get_child(child_id: str, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)) -> ChildDetailOut:
    s = _child_subject(db, staff, child_id, "child.read")
    child = s.child
    assert child is not None
    outcome = db.execute(select(BirthOutcomeRecord).where(BirthOutcomeRecord.child_id == child.id)).scalar_one_or_none()
    siblings: list[Child] = []
    if child.episode_id is not None:
        siblings = list(
            db.execute(
                select(Child).where(Child.episode_id == child.episode_id, Child.id != child.id).order_by(Child.birth_order)
            ).scalars()
        )
    pause = message_pause.active_pause(db, child_id=child.id)
    _audit(staff, "child.read", "Child", child.id)
    return ChildDetailOut(
        child=_child_out(db, child),
        birth_outcome=outcome.outcome.value if outcome else None,
        # A sibling at another facility (after a separate transfer) is named
        # only if the caller can open it.
        siblings=[_child_out(db, c) for c in siblings if find_active_membership(db, staff.id, c.facility_id) is not None],
        discharges=_discharges(db, child_id=child.id),
        readmissions=_readmissions(db, child_id=child.id),
        losses=_losses(db, child_id=child.id),
        active_pause=_pause_out(pause) if pause else None,
        transfers=_transfers(db, child_id=child.id),
        contacts=_contacts(db, child_id=child.id),
        can_record_discharge=_can(s, Capability.RECORD_DISCHARGE),
        can_confirm_outcome=_can(s, Capability.CONFIRM_OUTCOME),
        can_transfer=_can(s, Capability.REQUEST_TRANSFER),
    )


@router.put("/children/{child_id}", response_model=ChildSummary, dependencies=_CSRF)
def update_child(
    child_id: str, body: ChildUpdateIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> ChildSummary:
    """Changes one child only; a twin's record is never touched (AT15)."""
    action = "child.update"
    s = _child_subject(db, staff, child_id, action)
    _require(staff, s, Capability.RECORD_BIRTH, action)
    child = s.child
    assert child is not None
    _version(child.version, body.expected_version)
    person = db.get(Person, child.person_id)
    assert person is not None
    person.full_name = body.full_name
    for k, v in _person_age_fields(body.birth_date, body.birth_date_precision).items():
        setattr(person, k, v)
    child.birth_date, child.birth_date_precision = body.birth_date, body.birth_date_precision
    child.birth_time, child.source = body.birth_time, body.source
    _commit(db)
    _audit(staff, action, "Child", child.id)
    return _child_out(db, child)


@router.get("/pregnancy-episodes/{episode_id}/postpartum", response_model=MotherEventsOut)
def mother_events(episode_id: str, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)) -> MotherEventsOut:
    s = _episode_subject(db, staff, episode_id, "postpartum.read")
    episode = s.episode
    assert episode is not None
    children = db.execute(select(Child).where(Child.episode_id == episode.id).order_by(Child.birth_order)).scalars().all()
    pause = message_pause.active_pause(db, episode_id=episode.id)
    _audit(staff, "postpartum.read", "PregnancyEpisode", episode.id)
    return MotherEventsOut(
        episode_id=str(episode.id),
        discharges=_discharges(db, episode_id=episode.id),
        readmissions=_readmissions(db, episode_id=episode.id),
        losses=_losses(db, episode_id=episode.id),
        active_pause=_pause_out(pause) if pause else None,
        transfers=_transfers(db, episode_id=episode.id),
        contacts=_contacts(db, episode_id=episode.id),
        children=[_child_out(db, c) for c in children if find_active_membership(db, staff.id, c.facility_id) is not None],
        can_record_birth=_can(s, Capability.RECORD_BIRTH),
        can_record_discharge=_can(s, Capability.RECORD_DISCHARGE),
        can_confirm_outcome=_can(s, Capability.CONFIRM_OUTCOME),
        can_transfer=_can(s, Capability.REQUEST_TRANSFER),
        can_record_family_planning=_can(s, Capability.RECORD_FAMILY_PLANNING_NOTE),
    )


# --- discharge -------------------------------------------------------------------------------


def _discharge_out(db: Session, d: Discharge) -> DischargeOut:
    return DischargeOut(
        id=str(d.id),
        subject="CHILD" if d.child_id else "MOTHER",
        episode_id=str(d.episode_id) if d.episode_id else None,
        child_id=str(d.child_id) if d.child_id else None,
        discharged_on=d.discharged_on,
        approved_by_name=_name(db, d.approved_by_staff_user_id),
        responsible_clinician_name=_name(db, d.responsible_clinician_staff_user_id),
        instructions=d.instructions,
        instructions_version=d.instructions_version,
        summary=d.summary,
        outstanding_results=d.outstanding_results,
        teaching_acknowledged=d.teaching_acknowledged.value,
        follow_up_note=d.follow_up_note,
        recorded_at=d.created_at,
        superseded_at=d.superseded_at,
        correction_reason=d.correction_reason,
        version=d.version,
    )


def _new_discharge(db: Session, staff: StaffUser, s: Subject, body: DischargeIn) -> Discharge:
    return Discharge(
        **s.ids(),
        facility_id=s.facility_id,
        discharged_on=body.discharged_on,
        approved_by_staff_user_id=staff.id,
        responsible_clinician_staff_user_id=_staff_at(db, body.responsible_clinician_staff_user_id, s.facility_id, "clinician"),
        instructions=body.instructions,
        instructions_version=body.instructions_version,
        summary=body.summary,
        outstanding_results=body.outstanding_results,
        teaching_acknowledged=body.teaching_acknowledged,
        follow_up_note=body.follow_up_note,
    )


def _record_discharge(db: Session, staff: StaffUser, s: Subject, body: DischargeIn) -> DischargeOut:
    action = "discharge.record"
    _require(staff, s, Capability.RECORD_DISCHARGE, action)
    d = _new_discharge(db, staff, s, body)
    db.add(d)
    _commit(db)
    _audit(staff, action, "Discharge", d.id, subject=s.kind)
    return _discharge_out(db, d)


@router.post(
    "/pregnancy-episodes/{episode_id}/discharges", response_model=DischargeOut, status_code=status.HTTP_201_CREATED, dependencies=_CSRF
)
def discharge_mother(
    episode_id: str, body: DischargeIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> DischargeOut:
    """The mother's own discharge. It never discharges a baby."""
    return _record_discharge(db, staff, _episode_subject(db, staff, episode_id, "discharge.record"), body)


@router.post("/children/{child_id}/discharges", response_model=DischargeOut, status_code=status.HTTP_201_CREATED, dependencies=_CSRF)
def discharge_child(
    child_id: str, body: DischargeIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> DischargeOut:
    """One child's discharge. It never discharges the mother or a twin."""
    return _record_discharge(db, staff, _child_subject(db, staff, child_id, "discharge.record"), body)


@router.post("/discharges/{discharge_id}/correct", response_model=DischargeOut, status_code=status.HTTP_201_CREATED, dependencies=_CSRF)
def correct_discharge(
    discharge_id: str, body: DischargeCorrectIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> DischargeOut:
    action = "discharge.correct"
    old = db.get(Discharge, _uuid(discharge_id))
    if old is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)
    s = _subject_of(db, staff, old, action)
    _require(staff, s, Capability.RECORD_DISCHARGE, action)
    if old.superseded_at is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="This discharge was already corrected.")
    _version(old.version, body.expected_version)
    new = _new_discharge(db, staff, s, body)
    new.correction_reason = body.correction_reason
    db.add(new)
    db.flush()
    old.superseded_at = _now()
    old.superseded_by_id = new.id
    _commit(db)
    _audit(staff, action, "Discharge", new.id, corrects=str(old.id), subject=s.kind)
    return _discharge_out(db, new)


# --- readmission ------------------------------------------------------------------------------


def _record_readmission(db: Session, staff: StaffUser, s: Subject, body: ReadmissionIn) -> ReadmissionOut:
    action = "readmission.record"
    _require(staff, s, Capability.RECORD_READMISSION, action)
    r = Readmission(
        **s.ids(),
        facility_id=s.facility_id,
        kind=body.kind,
        admitted_on=body.admitted_on,
        date_precision=body.date_precision,
        care_facility_name=body.care_facility_name,
        source=body.source,
        summary=body.summary,
        recorded_by_staff_user_id=staff.id,
    )
    db.add(r)
    _commit(db)
    _audit(staff, action, "Readmission", r.id, subject=s.kind, kind=body.kind)
    return ReadmissionOut(
        id=str(r.id), kind=r.kind.value, admitted_on=r.admitted_on, date_precision=r.date_precision.value,
        care_facility_name=r.care_facility_name, source=r.source.value, summary=r.summary,
        recorded_by_name=_name(db, r.recorded_by_staff_user_id), recorded_at=r.created_at,
    )


@router.post(
    "/pregnancy-episodes/{episode_id}/readmissions", response_model=ReadmissionOut, status_code=status.HTTP_201_CREATED, dependencies=_CSRF
)
def readmit_mother(
    episode_id: str, body: ReadmissionIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> ReadmissionOut:
    return _record_readmission(db, staff, _episode_subject(db, staff, episode_id, "readmission.record"), body)


@router.post("/children/{child_id}/readmissions", response_model=ReadmissionOut, status_code=status.HTTP_201_CREATED, dependencies=_CSRF)
def readmit_child(
    child_id: str, body: ReadmissionIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> ReadmissionOut:
    return _record_readmission(db, staff, _child_subject(db, staff, child_id, "readmission.record"), body)


# --- reported loss and message pause -----------------------------------------------------------


def _pause_out(p: MessagePause) -> PauseOut:
    return PauseOut(
        id=str(p.id),
        subject_kind=p.subject_kind.value,
        active=p.lifted_at is None,
        paused_count=p.paused_count,
        in_flight_count=p.in_flight_count,
        created_at=p.created_at,
        lifted_at=p.lifted_at,
        lift_reason=p.lift_reason,
        version=p.version,
    )


def _loss_out(db: Session, r: LossReport) -> LossReportOut:
    pause = db.execute(
        select(MessagePause).where(MessagePause.loss_report_id == r.id).order_by(MessagePause.created_at.desc())
    ).scalars().first()
    return LossReportOut(
        id=str(r.id),
        subject="CHILD" if r.child_id else "PREGNANCY",
        episode_id=str(r.episode_id) if r.episode_id else None,
        child_id=str(r.child_id) if r.child_id else None,
        reported_kind=r.reported_kind.value,
        report_source=r.report_source.value,
        reported_by_name=_name(db, r.reported_by_staff_user_id),
        reported_at=r.reported_at,
        status=r.status.value,
        confirmed_kind=r.confirmed_kind.value if r.confirmed_kind else None,
        confirmation_source=r.confirmation_source.value if r.confirmation_source else None,
        confirmed_by_name=_name(db, r.confirmed_by_staff_user_id),
        confirmed_at=r.confirmed_at,
        pause=_pause_out(pause) if pause else None,
        version=r.version,
    )


def _report_loss(db: Session, staff: StaffUser, s: Subject, body: LossReportIn, response: Response) -> LossReportOut:
    """Pauses incompatible messages at once, before any confirmation. A
    repeated report for the same subject returns the open report (200) and
    re-applies the pause, so a retry can never leave anything unpaused."""
    action = "loss.report"
    _require(staff, s, Capability.REPORT_LOSS, action)
    ids = s.ids()
    open_query = select(LossReport).where(
        LossReport.status == LossStatus.REPORTED,
        (LossReport.child_id == ids["child_id"]) if ids["child_id"] else (LossReport.episode_id == ids["episode_id"]),
    )
    open_report = db.execute(open_query).scalar_one_or_none()
    report = open_report or LossReport(
        **ids,
        facility_id=s.facility_id,
        reported_kind=body.reported_kind,
        report_source=body.report_source,
        reported_by_staff_user_id=staff.id,
        reported_at=_now(),
        status=LossStatus.REPORTED,
    )
    if open_report is None:
        # A concurrent report for the same subject may win the unique index
        # (verification campaign D-04): then this request returns that open
        # report like any repeated report, never a 500.
        try:
            with db.begin_nested():
                db.add(report)
                db.flush()
        except IntegrityError:
            open_report = db.execute(open_query).scalar_one_or_none()
            if open_report is None:
                raise HTTPException(status.HTTP_409_CONFLICT, detail="A loss was just reported for this record. Reload.") from None
            report = open_report
    pause = message_pause.start_pause(
        db,
        subject_kind=PauseSubject.CHILD if s.child is not None else PauseSubject.PREGNANCY,
        episode_id=ids["episode_id"],
        child_id=ids["child_id"],
        facility_id=s.facility_id,
        loss_report_id=report.id,
        staff_user_id=staff.id,
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, detail="A loss was just reported for this record. Reload.") from None
    if open_report is not None:
        response.status_code = status.HTTP_200_OK
    _audit(
        staff, action, "LossReport", report.id, subject=s.kind, repeated=open_report is not None,
        paused=pause.paused_count, in_flight=pause.in_flight_count,
    )
    return _loss_out(db, report)


@router.post(
    "/pregnancy-episodes/{episode_id}/loss-reports", response_model=LossReportOut, status_code=status.HTTP_201_CREATED, dependencies=_CSRF
)
def report_pregnancy_loss(
    episode_id: str, body: LossReportIn, response: Response, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> LossReportOut:
    return _report_loss(db, staff, _episode_subject(db, staff, episode_id, "loss.report"), body, response)


@router.post("/children/{child_id}/loss-reports", response_model=LossReportOut, status_code=status.HTTP_201_CREATED, dependencies=_CSRF)
def report_child_loss(
    child_id: str, body: LossReportIn, response: Response, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> LossReportOut:
    return _report_loss(db, staff, _child_subject(db, staff, child_id, "loss.report"), body, response)


@router.post("/loss-reports/{report_id}/confirm", response_model=LossReportOut, dependencies=_CSRF)
def confirm_loss(
    report_id: str, body: LossConfirmIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> LossReportOut:
    """A clinician confirms (or does not confirm) the outcome and its source.
    The pause is not lifted here: resuming messages is a separate decision."""
    action = "loss.confirm"
    report = db.get(LossReport, _uuid(report_id))
    if report is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)
    s = _subject_of(db, staff, report, action)
    _require(staff, s, Capability.CONFIRM_OUTCOME, action)
    _version(report.version, body.expected_version)
    if report.status is not LossStatus.REPORTED:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="This report was already reviewed.")
    report.status = LossStatus.CONFIRMED if body.confirmed else LossStatus.NOT_CONFIRMED
    report.confirmed_kind = body.confirmed_kind
    report.confirmation_source = body.confirmation_source
    report.confirmed_by_staff_user_id = staff.id
    report.confirmed_at = _now()
    _commit(db)
    _audit(staff, action, "LossReport", report.id, confirmed=body.confirmed)
    return _loss_out(db, report)


@router.post("/message-pauses/{pause_id}/lift", response_model=PauseOut, dependencies=_CSRF)
def lift_pause(
    pause_id: str, body: PauseLiftIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> PauseOut:
    """Ends the pause for future messages. Messages paused earlier stay
    BLOCKED: nothing is re-queued automatically."""
    action = "message_pause.lift"
    pause = db.get(MessagePause, _uuid(pause_id))
    if pause is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)
    s = _subject_of(db, staff, pause, action)
    _require(staff, s, Capability.LIFT_MESSAGE_PAUSE, action)
    _version(pause.version, body.expected_version)
    if pause.lifted_at is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Messages were already resumed.")
    pause.lifted_at = _now()
    pause.lifted_by_staff_user_id = staff.id
    pause.lift_reason = body.reason
    _commit(db)
    _audit(staff, action, "MessagePause", pause.id, reason=body.reason)
    return _pause_out(pause)


# --- transfer with an accept step --------------------------------------------------------------


def _open_tasks_query(t: Transfer):  # type: ignore[no-untyped-def]
    subject = CareTask.child_id == t.child_id if t.child_id else CareTask.episode_id == t.episode_id
    return select(CareTask).where(subject, CareTask.status.in_(OPEN_TASK_STATES))


def _transfer_out(db: Session, t: Transfer) -> TransferOut:
    open_tasks = len(db.execute(_open_tasks_query(t)).scalars().all())
    return TransferOut(
        id=str(t.id),
        subject="CHILD" if t.child_id else "MOTHER",
        episode_id=str(t.episode_id) if t.episode_id else None,
        child_id=str(t.child_id) if t.child_id else None,
        subject_name=_subject_name(db, t.episode_id, t.child_id),
        from_facility_id=str(t.from_facility_id),
        from_facility_name=_facility_name(db, t.from_facility_id),
        to_facility_id=str(t.to_facility_id),
        to_facility_name=_facility_name(db, t.to_facility_id),
        receiving_owner_staff_user_id=str(t.receiving_owner_staff_user_id),
        receiving_owner_name=_name(db, t.receiving_owner_staff_user_id),
        status=t.status.value,
        requested_by_name=_name(db, t.requested_by_staff_user_id),
        requested_at=t.created_at,
        moved_on=t.moved_on,
        moved_on_source=t.moved_on_source.value,
        handover_note=t.handover_note,
        responded_by_name=_name(db, t.responded_by_staff_user_id),
        responded_at=t.responded_at,
        decline_reason=t.decline_reason,
        open_task_count=open_tasks,
        moved_task_count=t.moved_task_count,
        moved_contact_count=t.moved_contact_count,
        version=t.version,
    )


@router.get("/transfer-destinations", response_model=list[DestinationOut])
def transfer_destinations(
    from_facility_id: str = Query(...), db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> list[DestinationOut]:
    """Other active facilities of the same organisation and their active
    staff: the only places a record can be handed to (cross-organisation
    transfer is not supported; it would need a sharing policy)."""
    action = "transfer.destinations"
    fid = _uuid(from_facility_id)
    membership = _membership_for(db, staff, fid, action, "Facility", fid)
    _require_capability(staff, membership, Capability.REQUEST_TRANSFER, action, "Facility", fid)
    origin = db.get(Facility, fid)
    assert origin is not None
    facilities = db.execute(
        select(Facility)
        .where(Facility.organization_id == origin.organization_id, Facility.id != fid, Facility.active.is_(True))
        .order_by(Facility.name)
    ).scalars().all()
    out = []
    for f in facilities:
        rows = db.execute(
            select(StaffUser, StaffMembership.role)
            .join(StaffMembership, StaffMembership.staff_user_id == StaffUser.id)
            .where(
                StaffMembership.facility_id == f.id,
                StaffMembership.active.is_(True),
                StaffMembership.revoked_at.is_(None),
                StaffUser.active.is_(True),
            )
            .order_by(StaffUser.full_name)
        ).all()
        out.append(
            DestinationOut(
                facility_id=str(f.id),
                facility_name=f.name,
                staff=[DestinationStaff(staff_user_id=str(u.id), full_name=u.full_name, role=r.value) for u, r in rows],
            )
        )
    _audit(staff, action, "Facility", fid, count=len(out))
    return out


def _request_transfer(db: Session, staff: StaffUser, s: Subject, body: TransferIn) -> TransferOut:
    action = "transfer.request"
    _require(staff, s, Capability.REQUEST_TRANSFER, action)
    to_id = _uuid(body.to_facility_id)
    origin = db.get(Facility, s.facility_id)
    destination = db.get(Facility, to_id)
    if destination is None or not destination.active or origin is None or destination.organization_id != origin.organization_id:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Choose another facility of your organisation."
        )
    if destination.id == origin.id:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Choose another facility.")
    owner = _staff_at(db, body.receiving_owner_staff_user_id, destination.id, "receiving owner")
    assert owner is not None
    t = Transfer(
        **s.ids(),
        from_facility_id=origin.id,
        to_facility_id=destination.id,
        receiving_owner_staff_user_id=owner,
        status=TransferStatus.REQUESTED,
        requested_by_staff_user_id=staff.id,
        moved_on=body.moved_on,
        moved_on_source=body.moved_on_source,
        handover_note=body.handover_note,
    )
    db.add(t)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, detail="A transfer is already waiting for acceptance.") from None
    _audit(staff, action, "Transfer", t.id, subject=s.kind, to_facility=str(destination.id))
    return _transfer_out(db, t)


@router.post(
    "/pregnancy-episodes/{episode_id}/transfers", response_model=TransferOut, status_code=status.HTTP_201_CREATED, dependencies=_CSRF
)
def transfer_mother(
    episode_id: str, body: TransferIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> TransferOut:
    return _request_transfer(db, staff, _episode_subject(db, staff, episode_id, "transfer.request"), body)


@router.post("/children/{child_id}/transfers", response_model=TransferOut, status_code=status.HTTP_201_CREATED, dependencies=_CSRF)
def transfer_child(
    child_id: str, body: TransferIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> TransferOut:
    return _request_transfer(db, staff, _child_subject(db, staff, child_id, "transfer.request"), body)


def _receiving_side(db: Session, staff: StaffUser, t: Transfer, action: str) -> None:
    """The named receiving owner, or someone who may handle transfers at the
    receiving facility. Membership there is checked live."""
    membership = _membership_for(db, staff, t.to_facility_id, action, "Transfer", t.id)
    if staff.id != t.receiving_owner_staff_user_id:
        _require_capability(staff, membership, Capability.REQUEST_TRANSFER, action, "Transfer", t.id)


@router.get("/transfers/incoming", response_model=list[TransferOut])
def incoming_transfers(db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)) -> list[TransferOut]:
    """Handovers waiting at the caller's facilities: those named to them, and
    all of them for people who handle transfers there. Shows the subject's
    name and counts only; the record opens after acceptance."""
    memberships = db.execute(
        select(StaffMembership).where(
            StaffMembership.staff_user_id == staff.id,
            StaffMembership.active.is_(True),
            StaffMembership.revoked_at.is_(None),
        )
    ).scalars().all()
    handling = [m.facility_id for m in memberships if has_capability([m.role.value], Capability.REQUEST_TRANSFER)]
    member_of = [m.facility_id for m in memberships]
    rows = db.execute(
        select(Transfer)
        .where(
            Transfer.status == TransferStatus.REQUESTED,
            or_(
                Transfer.to_facility_id.in_(handling),
                (Transfer.receiving_owner_staff_user_id == staff.id) & Transfer.to_facility_id.in_(member_of),
            ),
        )
        .order_by(Transfer.created_at)
    ).scalars().all()
    from app.core.deps import note_scope_for_facilities

    note_scope_for_facilities(db, member_of)
    _audit(staff, "transfer.list_incoming", "Transfer", None, count=len(rows))
    return [_transfer_out(db, t) for t in rows]


def _locked_transfer(db: Session, transfer_id: str) -> Transfer:
    t = db.execute(select(Transfer).where(Transfer.id == _uuid(transfer_id)).with_for_update()).scalar_one_or_none()
    if t is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)
    return t


@router.post("/transfers/{transfer_id}/accept", response_model=TransferOut, dependencies=_CSRF)
def accept_transfer(
    transfer_id: str, body: TransferRespondIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> TransferOut:
    """Acceptance moves the record and its unresolved work to the receiving
    facility and owner in one transaction. Dates, sources and history are
    not changed; closed work stays as it was. Accepting again is a no-op."""
    action = "transfer.accept"
    t = _locked_transfer(db, transfer_id)
    _receiving_side(db, staff, t, action)
    if t.status is TransferStatus.ACCEPTED:
        db.rollback()
        return _transfer_out(db, t)
    if t.status is not TransferStatus.REQUESTED:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="This transfer is no longer waiting.")
    _version(t.version, body.expected_version)
    to_id, owner = t.to_facility_id, t.receiving_owner_staff_user_id
    # The receiving owner must still be able to take the work.
    owner_user = db.get(StaffUser, owner)
    if owner_user is None or not owner_user.active or find_active_membership(db, owner, to_id) is None:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="The receiving owner can no longer take this work.")
    tasks = db.execute(_open_tasks_query(t).with_for_update()).scalars().all()
    for task in tasks:
        task.facility_id, task.owner_staff_user_id, task.backup_staff_user_id = to_id, owner, None
        if task.status is TaskStatus.NEW:
            task.status = TaskStatus.ASSIGNED
    subject = FollowUpContact.child_id == t.child_id if t.child_id else FollowUpContact.episode_id == t.episode_id
    contacts = db.execute(
        select(FollowUpContact).where(subject, FollowUpContact.status == ContactStatus.PLANNED).with_for_update()
    ).scalars().all()
    for c in contacts:
        c.facility_id, c.owner_staff_user_id, c.backup_staff_user_id = to_id, owner, None
    if t.child_id is not None:
        child = db.get(Child, t.child_id)
        assert child is not None
        child.facility_id = to_id
        person = db.get(Person, child.person_id)
    else:
        episode = db.get(PregnancyEpisode, t.episode_id)
        assert episode is not None
        episode.facility_id = to_id
        for appt in db.execute(
            select(Appointment).where(Appointment.episode_id == episode.id, Appointment.status.in_(OPEN_APPOINTMENT_STATES))
        ).scalars():
            appt.facility_id, appt.owner_staff_user_id = to_id, owner
        for ref in db.execute(
            select(Referral).where(
                Referral.episode_id == episode.id,
                Referral.status.notin_((ReferralStatus.FOLLOW_UP_COMPLETED, ReferralStatus.CLOSED)),
            )
        ).scalars():
            ref.facility_id, ref.owner_staff_user_id = to_id, owner
        person = db.get(Person, episode.mother_person_id)
    if person is not None:
        person.registering_facility_id = to_id
    t.status = TransferStatus.ACCEPTED
    t.responded_by_staff_user_id, t.responded_at = staff.id, _now()
    t.moved_task_count, t.moved_contact_count = len(tasks), len(contacts)
    _commit(db)
    _audit(staff, action, "Transfer", t.id, moved_tasks=len(tasks), moved_contacts=len(contacts))
    return _transfer_out(db, t)


@router.post("/transfers/{transfer_id}/decline", response_model=TransferOut, dependencies=_CSRF)
def decline_transfer(
    transfer_id: str, body: TransferRespondIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> TransferOut:
    """Declining leaves everything with the sending facility (no silent closure)."""
    action = "transfer.decline"
    t = _locked_transfer(db, transfer_id)
    _receiving_side(db, staff, t, action)
    if t.status is not TransferStatus.REQUESTED:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="This transfer is no longer waiting.")
    if body.decline_reason is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Choose a reason for declining.")
    _version(t.version, body.expected_version)
    t.status, t.decline_reason = TransferStatus.DECLINED, body.decline_reason
    t.responded_by_staff_user_id, t.responded_at = staff.id, _now()
    _commit(db)
    _audit(staff, action, "Transfer", t.id, reason=body.decline_reason)
    return _transfer_out(db, t)


@router.post("/transfers/{transfer_id}/cancel", response_model=TransferOut, dependencies=_CSRF)
def cancel_transfer(
    transfer_id: str, body: TransferRespondIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> TransferOut:
    action = "transfer.cancel"
    t = _locked_transfer(db, transfer_id)
    membership = _membership_for(db, staff, t.from_facility_id, action, "Transfer", t.id)
    _require_capability(staff, membership, Capability.REQUEST_TRANSFER, action, "Transfer", t.id)
    if t.status is not TransferStatus.REQUESTED:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="This transfer is no longer waiting.")
    _version(t.version, body.expected_version)
    t.status = TransferStatus.CANCELLED
    t.responded_by_staff_user_id, t.responded_at = staff.id, _now()
    _commit(db)
    _audit(staff, action, "Transfer", t.id)
    return _transfer_out(db, t)


# --- follow-up contacts ------------------------------------------------------------------------


def _contact_task(db: Session, c: FollowUpContact) -> CareTask | None:
    return db.execute(
        select(CareTask).where(CareTask.kind == TaskKind.MISSED_CONTACT, CareTask.source_record_id == c.id)
    ).scalar_one_or_none()


def _contact_out(db: Session, c: FollowUpContact) -> ContactOut:
    task = _contact_task(db, c)
    return ContactOut(
        id=str(c.id),
        subject="CHILD" if c.child_id else "MOTHER",
        episode_id=str(c.episode_id) if c.episode_id else None,
        child_id=str(c.child_id) if c.child_id else None,
        subject_name=_subject_name(db, c.episode_id, c.child_id),
        facility_id=str(c.facility_id),
        label=c.label,
        contact_type=c.contact_type.value,
        planned_on=c.planned_on,
        owner_staff_user_id=str(c.owner_staff_user_id),
        owner_name=_name(db, c.owner_staff_user_id),
        backup_staff_user_id=str(c.backup_staff_user_id) if c.backup_staff_user_id else None,
        backup_name=_name(db, c.backup_staff_user_id),
        status=c.status.value,
        # Administrative only: planned and the day has passed.
        overdue=c.status is ContactStatus.PLANNED and c.planned_on < _now().date(),
        completed_on=c.completed_on,
        completion_source=c.completion_source.value if c.completion_source else None,
        outcome_note=c.outcome_note,
        status_reason=c.status_reason,
        follow_up_task_id=str(task.id) if task else None,
        version=c.version,
    )


def _owners(db: Session, body: ContactIn, facility_id: uuid.UUID) -> tuple[uuid.UUID, uuid.UUID | None]:
    owner = _staff_at(db, body.owner_staff_user_id, facility_id, "responsible worker")
    backup = _staff_at(db, body.backup_staff_user_id, facility_id, "backup")
    assert owner is not None
    if backup is not None and backup == owner:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="The backup must be a different person.")
    return owner, backup


def _create_contact(
    db: Session, staff: StaffUser, s: Subject, body: ContactIn, response: Response, idempotency_key: str | None
) -> ContactOut:
    action = "follow_up.create"
    _require(staff, s, Capability.MANAGE_FOLLOW_UP, action)
    claimed: uuid.UUID | None = None
    if idempotency_key:
        result = idempotency_service.claim(
            db,
            staff_user_id=staff.id,
            endpoint="POST follow-up-contacts",
            key=idempotency_key,
            payload_hash=idempotency_service.hash_payload({**{k: str(v) for k, v in s.ids().items()}, **body.model_dump(mode="json")}),
        )
        if result.payload_mismatch:
            raise HTTPException(status.HTTP_409_CONFLICT, detail="Idempotency key already used with a different request")
        if not result.won:
            existing = db.get(FollowUpContact, result.response_entity_id)
            if existing is None:
                raise HTTPException(status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)
            response.status_code = status.HTTP_200_OK
            return _contact_out(db, existing)
        claimed = result.idempotency_row_id
    owner, backup = _owners(db, body, s.facility_id)
    c = FollowUpContact(
        **s.ids(),
        facility_id=s.facility_id,
        label=body.label,
        contact_type=body.contact_type,
        planned_on=body.planned_on,
        owner_staff_user_id=owner,
        backup_staff_user_id=backup,
        status=ContactStatus.PLANNED,
        created_by_staff_user_id=staff.id,
    )
    db.add(c)
    db.flush()
    if claimed is not None:
        idempotency_service.attach_result(db, idempotency_row_id=claimed, entity_id=c.id)
    _commit(db)
    _audit(staff, action, "FollowUpContact", c.id, subject=s.kind, contact_type=body.contact_type)
    return _contact_out(db, c)


@router.post(
    "/pregnancy-episodes/{episode_id}/follow-up-contacts", response_model=ContactOut, status_code=status.HTTP_201_CREATED, dependencies=_CSRF
)
def create_mother_contact(
    episode_id: str,
    body: ContactIn,
    response: Response,
    db: Session = Depends(get_db),
    staff: StaffUser = Depends(get_current_staff),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> ContactOut:
    s = _episode_subject(db, staff, episode_id, "follow_up.create")
    return _create_contact(db, staff, s, body, response, idempotency_key)


@router.post("/children/{child_id}/follow-up-contacts", response_model=ContactOut, status_code=status.HTTP_201_CREATED, dependencies=_CSRF)
def create_child_contact(
    child_id: str,
    body: ContactIn,
    response: Response,
    db: Session = Depends(get_db),
    staff: StaffUser = Depends(get_current_staff),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> ContactOut:
    s = _child_subject(db, staff, child_id, "follow_up.create")
    return _create_contact(db, staff, s, body, response, idempotency_key)


@router.get("/follow-up-contacts", response_model=list[ContactOut])
def my_contacts(
    include_done: bool = Query(default=False), db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> list[ContactOut]:
    """The caller's own caseload (owner or backup) at facilities where they
    still work: the list a field worker drafts visits from."""
    facility_ids = list(
        db.execute(
            select(StaffMembership.facility_id).where(
                StaffMembership.staff_user_id == staff.id,
                StaffMembership.active.is_(True),
                StaffMembership.revoked_at.is_(None),
            )
        ).scalars()
    )
    query = select(FollowUpContact).where(
        FollowUpContact.facility_id.in_(facility_ids),
        or_(FollowUpContact.owner_staff_user_id == staff.id, FollowUpContact.backup_staff_user_id == staff.id),
    )
    if not include_done:
        query = query.where(FollowUpContact.status.in_((ContactStatus.PLANNED, ContactStatus.MISSED)))
    rows = db.execute(query.order_by(FollowUpContact.planned_on).limit(200)).scalars().all()
    from app.core.deps import note_scope_for_facilities

    note_scope_for_facilities(db, facility_ids)
    _audit(staff, "follow_up.list", "FollowUpContact", None, count=len(rows))
    return [_contact_out(db, c) for c in rows]


def _contact(db: Session, staff: StaffUser, contact_id: str, action: str) -> tuple[FollowUpContact, Subject]:
    c = db.get(FollowUpContact, _uuid(contact_id))
    if c is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)
    # The contact's own facility is the access boundary (it moves on transfer).
    membership = _membership_for(db, staff, c.facility_id, action, "FollowUpContact", c.id)
    s = Subject(
        "CHILD" if c.child_id else "MOTHER",
        db.get(PregnancyEpisode, c.episode_id) if c.episode_id else None,
        db.get(Child, c.child_id) if c.child_id else None,
        membership,
    )
    _require_capability(staff, membership, Capability.MANAGE_FOLLOW_UP, action, "FollowUpContact", c.id)
    return c, s


@router.put("/follow-up-contacts/{contact_id}", response_model=ContactOut, dependencies=_CSRF)
def update_contact(
    contact_id: str, body: ContactUpdateIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> ContactOut:
    action = "follow_up.update"
    c, _s = _contact(db, staff, contact_id, action)
    _version(c.version, body.expected_version)
    if c.status is not ContactStatus.PLANNED:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Only a planned contact can be changed.")
    owner, backup = _owners(db, body, c.facility_id)
    c.label, c.contact_type, c.planned_on = body.label, body.contact_type, body.planned_on
    c.owner_staff_user_id, c.backup_staff_user_id, c.updated_by_staff_user_id = owner, backup, staff.id
    _commit(db)
    _audit(staff, action, "FollowUpContact", c.id)
    return _contact_out(db, c)


def complete_contact_row(c: FollowUpContact, staff_id: uuid.UUID, completed_on: date, source: object, note: str | None) -> None:
    """Shared by the online endpoint and offline-draft sync (SG5)."""
    c.status = ContactStatus.COMPLETED
    c.completed_on = completed_on
    c.completion_source = source  # type: ignore[assignment]
    c.outcome_note = note
    c.updated_by_staff_user_id = staff_id


@router.post("/follow-up-contacts/{contact_id}/complete", response_model=ContactOut, dependencies=_CSRF)
def complete_contact(
    contact_id: str, body: ContactCompleteIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> ContactOut:
    action = "follow_up.complete"
    c, _s = _contact(db, staff, contact_id, action)
    _version(c.version, body.expected_version)
    if c.status not in (ContactStatus.PLANNED, ContactStatus.MISSED):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="This contact is already closed.")
    complete_contact_row(c, staff.id, body.completed_on, body.completion_source, body.outcome_note)
    _commit(db)
    _audit(staff, action, "FollowUpContact", c.id, source=body.completion_source)
    return _contact_out(db, c)


@router.post("/follow-up-contacts/{contact_id}/missed", response_model=ContactOut, dependencies=_CSRF)
def miss_contact(
    contact_id: str, body: ContactStatusIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> ContactOut:
    """A missed contact creates exactly one follow-up task for its owner
    (with the backup), on the same subject only."""
    action = "follow_up.missed"
    c, _s = _contact(db, staff, contact_id, action)
    if c.status is ContactStatus.MISSED:
        return _contact_out(db, c)
    _version(c.version, body.expected_version)
    if c.status is not ContactStatus.PLANNED:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Only a planned contact can be marked missed.")
    c.status, c.updated_by_staff_user_id = ContactStatus.MISSED, staff.id
    if _contact_task(db, c) is None:
        db.add(
            CareTask(
                episode_id=c.episode_id,
                child_id=c.child_id,
                facility_id=c.facility_id,
                kind=TaskKind.MISSED_CONTACT,
                status=TaskStatus.ASSIGNED,
                owner_staff_user_id=c.owner_staff_user_id,
                backup_staff_user_id=c.backup_staff_user_id,
                due_at=_now() + timedelta(days=1),
                source_record_type="follow_up_contact",
                source_record_id=c.id,
            )
        )
    _commit(db)
    _audit(staff, action, "FollowUpContact", c.id)
    return _contact_out(db, c)


@router.post("/follow-up-contacts/{contact_id}/cancel", response_model=ContactOut, dependencies=_CSRF)
def cancel_contact(
    contact_id: str, body: ContactStatusIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> ContactOut:
    action = "follow_up.cancel"
    c, _s = _contact(db, staff, contact_id, action)
    _version(c.version, body.expected_version)
    if body.reason is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Choose a reason.")
    if c.status not in (ContactStatus.PLANNED, ContactStatus.MISSED):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="This contact is already closed.")
    c.status, c.status_reason, c.updated_by_staff_user_id = ContactStatus.CANCELLED, body.reason, staff.id
    _commit(db)
    _audit(staff, action, "FollowUpContact", c.id, reason=body.reason)
    return _contact_out(db, c)


@router.post("/follow-up-contacts/{contact_id}/reminders", status_code=status.HTTP_201_CREATED, dependencies=_CSRF)
def queue_contact_reminder(
    contact_id: str, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> dict[str, str]:
    """Queues an approved FOLLOW_UP template about this contact, tagged with
    its subject (the mother, or the child) so a loss pause applies to it."""
    from app.api.routers.messaging import _org_of, primary_contact
    from app.services.messaging import outbox

    action = "follow_up.reminder"
    c = db.get(FollowUpContact, _uuid(contact_id))
    if c is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)
    membership = _membership_for(db, staff, c.facility_id, action, "FollowUpContact", c.id)
    _require_capability(staff, membership, Capability.SEND_MESSAGES, action, "FollowUpContact", c.id)
    if c.status is not ContactStatus.PLANNED:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Only a planned contact can have a reminder.")
    if c.child_id is not None:
        child = db.get(Child, c.child_id)
        recipient_id = child.mother_person_id if child else None
        subject_kind, ep_id, ch_id = MessageSubject.CHILD, None, c.child_id
    else:
        episode = db.get(PregnancyEpisode, c.episode_id)
        recipient_id = episode.mother_person_id if episode else None
        subject_kind, ep_id, ch_id = MessageSubject.MOTHER, c.episode_id, None
    person = db.get(Person, recipient_id) if recipient_id else None
    phone = primary_contact(db, person.id) if person else None
    if person is None or phone is None:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="There is no phone number to send a reminder to.")
    place = _facility_name(db, c.facility_id)
    try:
        msg = outbox.enqueue_template(
            db,
            staff=staff,
            facility_id=c.facility_id,
            organization_id=_org_of(db, c.facility_id),
            person=person,
            contact=phone,
            purpose=MessagePurpose.FOLLOW_UP,
            variables={
                "appointment_date": c.planned_on.strftime("%d %b %Y"),
                "appointment_time": "",
                "facility_name": place,
                "place": place,
            },
            subject_kind=subject_kind,
            subject_episode_id=ep_id,
            subject_child_id=ch_id,
        )
    except outbox.EnqueueRefused as err:
        _audit(staff, action, "FollowUpContact", c.id, AuditOutcome.DENIED, reason="refused")
        raise HTTPException(status.HTTP_409_CONFLICT, detail=str(err)) from None
    _commit(db)
    _audit(staff, action, "OutboxMessage", msg.id, contact_id=str(c.id), subject=subject_kind)
    return {"message_id": str(msg.id), "status": msg.status.value}


# --- private concerns -----------------------------------------------------------------------------


def _concern_out(db: Session, c: PrivateConcern) -> ConcernOut:
    return ConcernOut(
        id=str(c.id),
        episode_id=str(c.episode_id) if c.episode_id else None,
        category=c.category.value,
        text=c.text,
        safe_contact=c.safe_contact.value,
        owner_staff_user_id=str(c.owner_staff_user_id),
        owner_name=_name(db, c.owner_staff_user_id),
        status=c.status.value,
        outcome=c.outcome,
        recorded_by_name=_name(db, c.recorded_by_staff_user_id),
        recorded_at=c.created_at,
        closed_at=c.closed_at,
        version=c.version,
    )


def _may_open_concern(staff: StaffUser, membership: StaffMembership, c: PrivateConcern) -> bool:
    return c.owner_staff_user_id == staff.id or has_capability([membership.role.value], Capability.VIEW_PRIVATE_CONCERNS)


@router.post(
    "/pregnancy-episodes/{episode_id}/concerns", response_model=ConcernOut, status_code=status.HTTP_201_CREATED, dependencies=_CSRF
)
def record_concern(
    episode_id: str, body: ConcernIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> ConcernOut:
    """Routes a private concern to one named person who may handle it (a
    coordinator or clinician at the facility). The audit records that a
    concern was routed, never its category or text."""
    action = "concern.record"
    s = _episode_subject(db, staff, episode_id, action)
    _require(staff, s, Capability.RECORD_CONCERN, action)
    assert s.episode is not None
    owner = _staff_at(db, body.owner_staff_user_id, s.facility_id, "coordinator or clinician")
    assert owner is not None
    owner_roles = [
        m.role.value
        for m in db.execute(
            select(StaffMembership).where(
                StaffMembership.staff_user_id == owner,
                StaffMembership.facility_id == s.facility_id,
                StaffMembership.active.is_(True),
                StaffMembership.revoked_at.is_(None),
            )
        ).scalars()
    ]
    if not has_capability(owner_roles, Capability.VIEW_PRIVATE_CONCERNS):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Choose a coordinator or clinician at this facility.")
    c = PrivateConcern(
        person_id=s.episode.mother_person_id,
        episode_id=s.episode.id,
        facility_id=s.facility_id,
        category=body.category,
        text=body.text,
        safe_contact=body.safe_contact,
        owner_staff_user_id=owner,
        status=ConcernStatus.OPEN,
        recorded_by_staff_user_id=staff.id,
    )
    db.add(c)
    _commit(db)
    _audit(staff, action, "PrivateConcern", c.id, owner=str(owner))
    return _concern_out(db, c)


@router.get("/pregnancy-episodes/{episode_id}/concerns", response_model=ConcernListOut)
def list_concerns(episode_id: str, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)) -> ConcernListOut:
    action = "concern.list"
    s = _episode_subject(db, staff, episode_id, action)
    assert s.episode is not None
    rows = db.execute(
        select(PrivateConcern).where(PrivateConcern.episode_id == s.episode.id).order_by(PrivateConcern.created_at.desc())
    ).scalars().all()
    visible = [c for c in rows if _may_open_concern(staff, s.membership, c)]
    _audit(staff, action, "PregnancyEpisode", s.episode.id, shown=len(visible), hidden=len(rows) - len(visible))
    return ConcernListOut(concerns=[_concern_out(db, c) for c in visible], hidden_count=len(rows) - len(visible))


@router.get("/concerns/mine", response_model=list[ConcernOut])
def my_concerns(db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)) -> list[ConcernOut]:
    facility_ids = [
        m.facility_id
        for m in db.execute(
            select(StaffMembership).where(
                StaffMembership.staff_user_id == staff.id,
                StaffMembership.active.is_(True),
                StaffMembership.revoked_at.is_(None),
            )
        ).scalars()
    ]
    rows = db.execute(
        select(PrivateConcern)
        .where(
            PrivateConcern.owner_staff_user_id == staff.id,
            PrivateConcern.status == ConcernStatus.OPEN,
            PrivateConcern.facility_id.in_(facility_ids),
        )
        .order_by(PrivateConcern.created_at)
    ).scalars().all()
    from app.core.deps import note_scope_for_facilities

    note_scope_for_facilities(db, facility_ids)
    _audit(staff, "concern.list_mine", "PrivateConcern", None, count=len(rows))
    return [_concern_out(db, c) for c in rows]


@router.post("/concerns/{concern_id}/close", response_model=ConcernOut, dependencies=_CSRF)
def close_concern(
    concern_id: str, body: ConcernCloseIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> ConcernOut:
    action = "concern.close"
    c = db.get(PrivateConcern, _uuid(concern_id))
    if c is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)
    membership = _membership_for(db, staff, c.facility_id, action, "PrivateConcern", c.id)
    if not _may_open_concern(staff, membership, c):
        _audit(staff, action, "PrivateConcern", c.id, AuditOutcome.DENIED, reason="not_routed_to_caller")
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=NOT_FOUND)
    _version(c.version, body.expected_version)
    if c.status is ConcernStatus.CLOSED:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Already closed.")
    c.status, c.outcome, c.closed_at = ConcernStatus.CLOSED, body.outcome, _now()
    _commit(db)
    _audit(staff, action, "PrivateConcern", c.id, outcome=body.outcome)
    return _concern_out(db, c)


# --- family-planning notes -------------------------------------------------------------------------


def _fp_out(db: Session, n: FamilyPlanningNote) -> FamilyPlanningOut:
    return FamilyPlanningOut(
        id=str(n.id), discussed_on=n.discussed_on, note=n.note,
        recorded_by_name=_name(db, n.recorded_by_staff_user_id), recorded_at=n.created_at,
    )


@router.get("/pregnancy-episodes/{episode_id}/family-planning-notes", response_model=list[FamilyPlanningOut])
def list_fp_notes(episode_id: str, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)) -> list[FamilyPlanningOut]:
    action = "family_planning.read"
    s = _episode_subject(db, staff, episode_id, action)
    _require(staff, s, Capability.RECORD_FAMILY_PLANNING_NOTE, action)
    assert s.episode is not None
    rows = db.execute(
        select(FamilyPlanningNote).where(FamilyPlanningNote.episode_id == s.episode.id).order_by(FamilyPlanningNote.created_at.desc())
    ).scalars().all()
    _audit(staff, action, "PregnancyEpisode", s.episode.id, count=len(rows))
    return [_fp_out(db, n) for n in rows]


@router.post(
    "/pregnancy-episodes/{episode_id}/family-planning-notes",
    response_model=FamilyPlanningOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=_CSRF,
)
def record_fp_note(
    episode_id: str, body: FamilyPlanningIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> FamilyPlanningOut:
    action = "family_planning.record"
    s = _episode_subject(db, staff, episode_id, action)
    _require(staff, s, Capability.RECORD_FAMILY_PLANNING_NOTE, action)
    assert s.episode is not None
    if body.discussed_on is not None and body.discussed_on > _now().date():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="The date cannot be in the future.")
    n = FamilyPlanningNote(
        episode_id=s.episode.id, facility_id=s.facility_id, discussed_on=body.discussed_on, note=body.note,
        recorded_by_staff_user_id=staff.id,
    )
    db.add(n)
    _commit(db)
    _audit(staff, action, "FamilyPlanningNote", n.id)
    return _fp_out(db, n)


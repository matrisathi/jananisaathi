"""Structured maternal registration (redesign, 15 Nov 2026).

POST /registrations creates, in one transaction:
- the mother's profile (or reuses one already on record),
- her pregnancy episode (never a second ACTIVE one),
- the provisional dating entry (EDD = LMP + 280 days when only an exact LMP
  is known; labelled CALCULATED_FROM_LMP until a clinician confirms),
- the obstetric summary, previous pregnancies, medical and family history,
- optionally the initial clinical assessment, vitals (as F012 observations),
  tests and the doctor's risk status,
- the care team.

Role rules (server-side, as everywhere):
- registering needs REGISTER_MOTHER at the facility;
- the clinical assessment and lifestyle need RECORD_INITIAL_ASSESSMENT
  (doctor, nurse, ANM): a coordinator who sends them gets 403, never a
  silent drop;
- a risk status other than "not assessed" needs SET_RISK_STATUS (doctor);
- a clinically recorded EDD needs CONFIRM_DATING (doctor);
- sensitive results and lifestyle are withheld from roles without
  VIEW_SENSITIVE_RESULTS; reported history from roles without
  VIEW_REPORTED_HISTORY.

Nothing is computed into a clinical judgement. Phone numbers never identify
or merge anyone.
"""

import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.routers.care import STALE, _commit, _today, resolve_edd
from app.core.db import get_db
from app.core.deps import (
    find_active_membership,
    get_current_staff,
    note_same_organization_denial,
    require_active_facility,
    require_csrf_header,
    require_facility_membership,
    roles_at_facility,
)
from app.domain.dating_math import gestational_age
from app.domain.permissions import DENIED_MESSAGE, Capability, has_capability
from app.models.audit import AuditOutcome
from app.models.facility import Facility
from app.models.dating import DatingPrecision, DatingState, EpisodeDating
from app.models.identity import ContactMethod, ContactType, Person
from app.models.pregnancy import DatingSource, PregnancyEpisode, PregnancyEpisodeStatus
from app.models.records import Observation, ObservationKind
from app.models.registration import (
    SENSITIVE_TESTS,
    AllergyRecord,
    CareAssignment,
    ClinicalAssessment,
    DraftStatus,
    FamilyHistoryEntry,
    LabTest,
    LifestyleRecord,
    MedicalCondition,
    MedicalHistorySummary,
    MedicationRecord,
    ObstetricSummary,
    PreviousPregnancy,
    RegistrationDraft,
    RiskStatus,
    RiskStatusEntry,
    SurgicalHistory,
)
from app.models.staff import StaffRole, StaffUser
from app.schemas.registration import (
    MAX_DRAFT_BYTES,
    AssessmentIn,
    AssessmentUpdateIn,
    AssignmentIn,
    AssignmentUpdateIn,
    DraftIn,
    DraftListItem,
    DraftOut,
    DraftUpdateIn,
    LabTestOut,
    LabUpdateIn,
    PendingItem,
    RegistrationIn,
    RegistrationOut,
    RegistrationSummaryOut,
    RiskIn,
    RiskOut,
)
from app.services import audit_service, idempotency_service

router = APIRouter(tags=["registration"])
_ENDPOINT = "POST /registrations"


# --- helpers ---------------------------------------------------------------------


def _id(value: str | None) -> uuid.UUID:
    try:
        return uuid.UUID(str(value))
    except ValueError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found") from None


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _audit(staff: StaffUser, action: str, entity_type: str, entity_id: object, outcome: AuditOutcome = AuditOutcome.SUCCESS, **meta: object) -> None:
    audit_service.record_event(
        actor_staff_user_id=staff.id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        outcome=outcome,
        metadata=meta,
    )


def _name(db: Session, staff_id: uuid.UUID | None) -> str | None:
    if staff_id is None:
        return None
    user = db.get(StaffUser, staff_id)
    return user.full_name if user else None


def maternal_record_id(person_id: uuid.UUID) -> str:
    """A short, stable, readable reference for staff (not an identity)."""
    return "MS-" + person_id.hex[:8].upper()


def _require(staff: StaffUser, roles: list[str], capability: Capability, action: str, entity_id: object = None) -> None:
    if not has_capability(roles, capability):
        _audit(staff, action, "Registration", entity_id, AuditOutcome.DENIED, reason=f"missing_{capability.value.lower()}")
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=DENIED_MESSAGE[capability])


ASSIGNABLE_ROLES: dict[str, tuple[StaffRole, ...]] = {
    "coordinator_staff_user_id": (StaffRole.COORDINATOR,),
    "doctor_staff_user_id": (StaffRole.DOCTOR,),
    "nurse_staff_user_id": (StaffRole.NURSE, StaffRole.ANM),
    "asha_staff_user_id": (StaffRole.ASHA,),
}


def _assignment_ids(db: Session, body: AssignmentIn, facility_id: uuid.UUID) -> dict[str, uuid.UUID | None]:
    """Each assigned person must be an active account that works at the
    facility (live membership) in a fitting role. A disabled account is
    refused like any other unsuitable choice (pre-Week-4 F3): the message
    does not say why, so it does not disclose the account's state."""
    out: dict[str, uuid.UUID | None] = {}
    for field, roles in ASSIGNABLE_ROLES.items():
        raw = getattr(body, field)
        if raw is None:
            out[field] = None
            continue
        staff_id = _id(raw)
        member = db.get(StaffUser, staff_id)
        membership = find_active_membership(db, staff_id, facility_id) if member is not None and member.active else None
        if membership is None or membership.role not in roles:
            label = field.removesuffix("_staff_user_id").replace("_", " ")
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Choose a {label} who works at this facility."
            )
        out[field] = staff_id
    return out


# --- writing the parts (shared by registration and later completion) -------------


def _add_vitals(db: Session, staff: StaffUser, episode: PregnancyEpisode, a: AssessmentIn) -> int:
    v = a.vitals
    if v is None:
        return 0
    when = v.measured_on or a.assessed_on or _today()
    rows: list[tuple[str, str | None, str | None]] = [
        ("Height", None if v.height_cm is None else f"{v.height_cm:g}", "cm"),
        ("Weight", None if v.weight_kg is None else f"{v.weight_kg:g}", "kg"),
        ("Blood pressure", None if v.systolic is None else f"{v.systolic}/{v.diastolic}", "mmHg"),
        ("Pulse", None if v.pulse is None else str(v.pulse), "beats/min"),
        ("Respiratory rate", None if v.respiratory_rate is None else str(v.respiratory_rate), "breaths/min"),
        ("Temperature", None if v.temperature_c is None else f"{v.temperature_c:g}", "°C"),
    ]
    count = 0
    for name, value, unit in rows:
        if value is None:
            continue
        db.add(
            Observation(
                episode_id=episode.id,
                facility_id=episode.facility_id,
                kind=ObservationKind.MEASUREMENT,
                name=name,
                value_text=value,
                unit=unit,
                observed_on=when,
                source=v.source,
                recorded_by_staff_user_id=staff.id,
            )
        )
        count += 1
    return count


def _write_assessment(
    db: Session, staff: StaffUser, episode: PregnancyEpisode, a: AssessmentIn, existing: ClinicalAssessment | None
) -> ClinicalAssessment:
    fields = a.model_dump(exclude={"vitals", "labs", "risk_status", "risk_note", "expected_version"})
    row = existing or ClinicalAssessment(episode_id=episode.id, recorded_by_staff_user_id=staff.id)
    for key, value in fields.items():
        setattr(row, key, value)
    row.recorded_by_staff_user_id = staff.id
    if existing is None:
        db.add(row)
    _add_vitals(db, staff, episode, a)
    for t in a.labs:
        db.add(
            LabTest(
                episode_id=episode.id,
                facility_id=episode.facility_id,
                test=t.test,
                test_name=t.test_name,
                test_date=t.test_date,
                status=t.status,
                result_text=t.result_text,
                unit=t.unit,
                entered_by_staff_user_id=staff.id,
            )
        )
    return row


def _add_risk(db: Session, staff: StaffUser, episode_id: uuid.UUID, status_: RiskStatus, note: str | None) -> None:
    db.add(
        RiskStatusEntry(
            episode_id=episode_id, status=status_, note=note, recorded_by_staff_user_id=staff.id, recorded_at=_now()
        )
    )


def _write_assignment(
    db: Session, staff: StaffUser, episode: PregnancyEpisode, body: AssignmentIn, existing: CareAssignment | None
) -> CareAssignment:
    ids = _assignment_ids(db, body, episode.facility_id)
    row = existing or CareAssignment(episode_id=episode.id, updated_by_staff_user_id=staff.id)
    for field, value in ids.items():
        setattr(row, field, value)
    row.anganwadi_worker_name = body.anganwadi_worker_name
    row.preferred_delivery_facility = body.preferred_delivery_facility
    row.referral_facility = body.referral_facility
    row.updated_by_staff_user_id = staff.id
    if existing is None:
        db.add(row)
    return row


# --- pending items ------------------------------------------------------------------


def pending_items(db: Session, person: Person, episode: PregnancyEpisode) -> list[PendingItem]:
    items: list[PendingItem] = []
    dating = db.execute(
        select(EpisodeDating).where(EpisodeDating.episode_id == episode.id, EpisodeDating.superseded_at.is_(None))
    ).scalar_one_or_none()
    if dating is None:
        items.append(PendingItem(code="DATING_UNKNOWN", label="Pregnancy dating not recorded (LMP and EDD unknown)"))
    elif dating.state is DatingState.PROVISIONAL:
        items.append(PendingItem(code="DATING_PROVISIONAL", label="Pregnancy dating awaits a clinician's confirmation"))
    contact = db.execute(
        select(ContactMethod).where(ContactMethod.person_id == person.id).order_by(ContactMethod.created_at)
    ).scalars().first()
    if contact is None:
        items.append(PendingItem(code="NO_PHONE", label="No phone number recorded"))
    elif contact.verified_at is None:
        items.append(PendingItem(code="PHONE_NOT_CONFIRMED", label="Phone number not yet confirmed with the family"))
    if db.execute(select(ObstetricSummary).where(ObstetricSummary.episode_id == episode.id)).first() is None:
        items.append(PendingItem(code="OBSTETRIC_NOT_ASSESSED", label="Obstetric history not yet recorded"))
    if db.execute(select(ClinicalAssessment).where(ClinicalAssessment.episode_id == episode.id)).first() is None:
        items.append(PendingItem(code="ASSESSMENT_PENDING", label="Initial clinical assessment by a doctor, nurse or ANM"))
    risk = _latest_risk(db, episode.id)
    if risk is None or risk.status is RiskStatus.NOT_ASSESSED:
        items.append(PendingItem(code="RISK_NOT_ASSESSED", label="Risk status not yet recorded by a doctor"))
    open_labs = db.execute(
        select(LabTest).where(LabTest.episode_id == episode.id, LabTest.status.in_(("PENDING", "UNKNOWN")))
    ).scalars().all()
    if open_labs:
        items.append(PendingItem(code="TESTS_PENDING", label=f"{len(open_labs)} test(s) pending or unknown"))
    unverified = db.execute(
        select(LabTest).where(
            LabTest.episode_id == episode.id, LabTest.status == "COMPLETED", LabTest.verified_at.is_(None)
        )
    ).scalars().all()
    if unverified:
        items.append(PendingItem(code="RESULTS_UNVERIFIED", label=f"{len(unverified)} test result(s) await verification"))
    assignment = db.execute(select(CareAssignment).where(CareAssignment.episode_id == episode.id)).scalar_one_or_none()
    if assignment is None or not (assignment.doctor_staff_user_id and assignment.nurse_staff_user_id):
        items.append(PendingItem(code="CARE_TEAM_INCOMPLETE", label="Care team not fully assigned"))
    return items


def _latest_risk(db: Session, episode_id: uuid.UUID) -> RiskStatusEntry | None:
    return db.execute(
        select(RiskStatusEntry)
        .where(RiskStatusEntry.episode_id == episode_id)
        .order_by(RiskStatusEntry.recorded_at.desc())
        .limit(1)
    ).scalar_one_or_none()


# --- POST /registrations ---------------------------------------------------------------


@router.post(
    "/registrations",
    response_model=RegistrationOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf_header)],
)
def register(
    body: RegistrationIn,
    db: Session = Depends(get_db),
    staff: StaffUser = Depends(get_current_staff),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> RegistrationOut:
    action = "registration.create"
    claimed: uuid.UUID | None = None
    if idempotency_key:
        result = idempotency_service.claim(
            db,
            staff_user_id=staff.id,
            endpoint=_ENDPOINT,
            key=idempotency_key,
            payload_hash=idempotency_service.hash_payload(body.model_dump(mode="json")),
        )
        if result.payload_mismatch:
            raise HTTPException(status.HTTP_409_CONFLICT, detail="Idempotency key already used with a different request")
        if not result.won:
            episode = db.get(PregnancyEpisode, result.response_entity_id)
            if episode is None:
                raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
            require_facility_membership(db, staff, episode.facility_id)
            person = db.get(Person, episode.mother_person_id)
            assert person is not None
            return RegistrationOut(
                person_id=str(person.id),
                episode_id=str(episode.id),
                maternal_record_id=maternal_record_id(person.id),
                episode_status=episode.status.value,
                pending=pending_items(db, person, episode),
            )
        claimed = result.idempotency_row_id

    facility_id = _id(body.facility_id)
    try:
        require_facility_membership(db, staff, facility_id)
        require_active_facility(db, facility_id)
    except HTTPException:
        _audit(staff, action, "Registration", None, AuditOutcome.DENIED, reason="not_authorized")
        raise
    roles = roles_at_facility(db, staff, facility_id)
    _require(staff, roles, Capability.REGISTER_MOTHER, action)
    clinical_sent = (body.assessment is not None and body.assessment.has_content()) or (
        body.lifestyle is not None and not body.lifestyle.is_empty()
    )
    if clinical_sent:
        _require(staff, roles, Capability.RECORD_INITIAL_ASSESSMENT, action)
    risk = body.assessment.risk_status if body.assessment else None
    if risk is not None and risk is not RiskStatus.NOT_ASSESSED:
        _require(staff, roles, Capability.SET_RISK_STATUS, action)
    p = body.pregnancy
    if p.edd is not None and p.edd_evidence.value in ("SCAN_REPORT", "CLINICIAN_ASSESSMENT"):
        _require(staff, roles, Capability.CONFIRM_DATING, action)

    # --- the mother ---
    if body.existing_person_id is not None:
        person = db.get(Person, _id(body.existing_person_id))
        if person is None or person.registering_facility_id != facility_id:
            _audit(staff, action, "Registration", None, AuditOutcome.DENIED, reason="person_not_accessible")
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
        active = db.execute(
            select(PregnancyEpisode).where(
                PregnancyEpisode.mother_person_id == person.id,
                PregnancyEpisode.status == PregnancyEpisodeStatus.ACTIVE,
            )
        ).scalar_one_or_none()
        if active is not None:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                detail={"message": "She already has an active pregnancy record.", "episode_id": str(active.id)},
            )
    else:
        i = body.identity
        assert i is not None
        language = i.preferred_language_other if i.preferred_language == "other" else i.preferred_language
        person = Person(
            full_name=i.full_name,
            age_precision=i.age_precision,
            date_of_birth=i.date_of_birth,
            birth_year=i.birth_year,
            reported_age_years=i.reported_age_years,
            preferred_language=language,
            registering_facility_id=facility_id,
            created_by_staff_user_id=staff.id,
            address_line=i.address_line,
            state=i.state,
            district=i.district,
            block=i.block,
            village=i.village,
            pin_code=i.pin_code,
            emergency_contact_name=i.emergency_contact_name,
            emergency_contact_relationship=i.emergency_contact_relationship,
            emergency_contact_phone=i.emergency_contact_phone,
            rch_mcts_id=i.rch_mcts_id,
            abha_id=i.abha_id,
            mcp_card=i.mcp_card.value if i.mcp_card else None,
            hospital_registration_number=i.hospital_registration_number,
        )
        db.add(person)
        db.flush()
        for number, label in ((i.phone, "PRIMARY"), (i.alternate_phone, "ALTERNATE")):
            if number:
                db.add(ContactMethod(person_id=person.id, type=ContactType.PHONE, value=number, label=label))

    # --- the pregnancy episode ---
    episode = PregnancyEpisode(
        mother_person_id=person.id,
        facility_id=facility_id,
        status=PregnancyEpisodeStatus.ACTIVE,
        dating_source=DatingSource.UNKNOWN,
        created_by_staff_user_id=staff.id,
        pregnancy_status=p.pregnancy_status.value,
        confirmation_date=p.confirmation_date,
        confirmation_source=p.confirmation_source.value if p.confirmation_source else None,
        pregnancy_type=p.pregnancy_type.value,
        fetus_count=p.fetus_count,
        previously_registered=p.previously_registered.value if p.previously_registered else None,
        registration_source=p.registration_source.value,
        registration_source_other=p.registration_source_other,
    )
    db.add(episode)
    db.flush()
    edd, basis = resolve_edd(p.lmp_date, p.edd, DatingPrecision.EXACT, p.edd_evidence)
    if p.lmp_date is not None or edd is not None:
        dating = EpisodeDating(
            id=uuid.uuid4(),
            episode_id=episode.id,
            facility_id=facility_id,
            lmp_date=p.lmp_date,
            edd=edd,
            edd_basis=basis,
            precision=DatingPrecision.EXACT,
            evidence=p.edd_evidence,
            state=DatingState.PROVISIONAL,
            recorded_by_staff_user_id=staff.id,
        )
        db.add(dating)
        episode.dating_estimate = edd
        episode.dating_source = DatingSource.SELF_REPORTED

    # --- history ---
    if body.obstetric is not None:
        o = body.obstetric
        db.add(
            ObstetricSummary(
                episode_id=episode.id,
                gravida=o.gravida,
                para=o.para,
                living_children=o.living_children,
                abortions=o.abortions,
                gpla_unknown=o.gpla_unknown,
                complications=[c.value for c in o.complications],
                complications_other=o.complications_other,
                previous_csection=o.previous_csection,
                csection_count=o.csection_count,
                last_csection_year=o.last_csection_year,
                csection_notes=o.csection_notes,
                recorded_by_staff_user_id=staff.id,
            )
        )
    for pp in body.previous_pregnancies:
        db.add(PreviousPregnancy(person_id=person.id, recorded_in_episode_id=episode.id, recorded_by_staff_user_id=staff.id, **pp.model_dump()))
    if body.medical is not None:
        m = body.medical
        summary = db.execute(
            select(MedicalHistorySummary).where(MedicalHistorySummary.person_id == person.id)
        ).scalar_one_or_none() or MedicalHistorySummary(person_id=person.id, recorded_by_staff_user_id=staff.id)
        summary.previous_surgery = m.previous_surgery
        summary.previous_transfusion = m.previous_transfusion
        summary.transfusion_when = m.transfusion_when
        summary.transfusion_reason = m.transfusion_reason
        summary.known_allergies = m.known_allergies
        summary.family_history = m.family_history
        summary.recorded_by_staff_user_id = staff.id
        db.add(summary)
        for c in m.conditions:
            db.add(MedicalCondition(person_id=person.id, recorded_by_staff_user_id=staff.id, **c.model_dump()))
        for s in m.surgeries:
            db.add(SurgicalHistory(person_id=person.id, recorded_by_staff_user_id=staff.id, **s.model_dump()))
        for med in m.medications:
            db.add(MedicationRecord(person_id=person.id, recorded_by_staff_user_id=staff.id, **med.model_dump()))
        for a in m.allergies:
            db.add(AllergyRecord(person_id=person.id, recorded_by_staff_user_id=staff.id, **a.model_dump()))
        for f in m.family:
            db.add(FamilyHistoryEntry(person_id=person.id, recorded_by_staff_user_id=staff.id, **f.model_dump()))
    if body.lifestyle is not None and not body.lifestyle.is_empty():
        row = db.execute(select(LifestyleRecord).where(LifestyleRecord.person_id == person.id)).scalar_one_or_none()
        row = row or LifestyleRecord(person_id=person.id, recorded_by_staff_user_id=staff.id)
        for key, value in body.lifestyle.model_dump().items():
            setattr(row, key, value)
        row.recorded_by_staff_user_id = staff.id
        db.add(row)

    # --- clinical assessment, risk, care team ---
    if body.assessment is not None and body.assessment.has_content():
        _write_assessment(db, staff, episode, body.assessment, None)
    if risk is not None and risk is not RiskStatus.NOT_ASSESSED:
        assert body.assessment is not None
        _add_risk(db, staff, episode.id, risk, body.assessment.risk_note)
    if body.assignment is not None:
        _write_assignment(db, staff, episode, body.assignment, None)

    if body.draft_id is not None:
        draft = db.get(RegistrationDraft, _id(body.draft_id))
        if draft is not None and draft.created_by_staff_user_id == staff.id and draft.status is DraftStatus.OPEN:
            draft.status = DraftStatus.COMPLETED
            draft.data = {}
            draft.completed_episode_id = episode.id
    if claimed is not None:
        idempotency_service.attach_result(db, idempotency_row_id=claimed, entity_id=episode.id)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail="She already has an active pregnancy record, or the data changed. Reload."
        ) from None
    _audit(
        staff,
        action,
        "PregnancyEpisode",
        episode.id,
        person_id=str(person.id),
        new_person=body.existing_person_id is None,
        with_assessment=clinical_sent,
        risk_recorded=risk is not None and risk is not RiskStatus.NOT_ASSESSED,
    )
    return RegistrationOut(
        person_id=str(person.id),
        episode_id=str(episode.id),
        maternal_record_id=maternal_record_id(person.id),
        episode_status=episode.status.value,
        pending=pending_items(db, person, episode),
    )


# --- read: everything recorded for one pregnancy ------------------------------------


def _row(obj: Any, *, exclude: tuple[str, ...] = ()) -> dict[str, Any]:
    skip = {"person_id", "episode_id", "created_at", "updated_at", *exclude}
    out: dict[str, Any] = {}
    for col in obj.__table__.columns:
        if col.key in skip:
            continue
        value = getattr(obj, col.key)
        out[col.key] = value.value if hasattr(value, "value") else (str(value) if isinstance(value, uuid.UUID) else value)
    return out


def _attributed(db: Session, obj: Any, field: str = "recorded_by_staff_user_id") -> dict[str, Any]:
    data = _row(obj)
    data["recorded_by_name"] = _name(db, getattr(obj, field))
    data["recorded_at"] = obj.created_at if hasattr(obj, "created_at") else None
    return data


def _episode_for(db: Session, staff: StaffUser, episode_id: str, action: str) -> tuple[PregnancyEpisode, Person, list[str]]:
    episode = db.get(PregnancyEpisode, _id(episode_id))
    if episode is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    try:
        require_facility_membership(db, staff, episode.facility_id)
    except HTTPException:
        _audit(staff, action, "PregnancyEpisode", episode.id, AuditOutcome.DENIED, reason="not_authorized")
        raise
    person = db.get(Person, episode.mother_person_id)
    assert person is not None
    return episode, person, roles_at_facility(db, staff, episode.facility_id)


def _risk_out(db: Session, r: RiskStatusEntry) -> RiskOut:
    return RiskOut(status=r.status, note=r.note, recorded_by_name=_name(db, r.recorded_by_staff_user_id), recorded_at=r.recorded_at)


def _lab_out(db: Session, t: LabTest, may_see_sensitive: bool) -> LabTestOut:
    sensitive = t.test in SENSITIVE_TESTS
    withheld = sensitive and not may_see_sensitive
    return LabTestOut(
        id=str(t.id),
        test=t.test,
        test_name=t.test_name,
        test_date=None if withheld else t.test_date,
        status=t.status,
        result_text=None if withheld else t.result_text,
        unit=None if withheld else t.unit,
        sensitive=sensitive,
        withheld=withheld,
        entered_by_name=_name(db, t.entered_by_staff_user_id),
        verified_by_name=_name(db, t.verified_by_staff_user_id),
        verified_at=t.verified_at,
        version=t.version,
    )


@router.get("/pregnancy-episodes/{episode_id}/registration", response_model=RegistrationSummaryOut)
def registration_summary(
    episode_id: str, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> RegistrationSummaryOut:
    episode, person, roles = _episode_for(db, staff, episode_id, "registration.read")
    show_history = has_capability(roles, Capability.VIEW_REPORTED_HISTORY)
    show_sensitive = has_capability(roles, Capability.VIEW_SENSITIVE_RESULTS)
    contacts = db.execute(
        select(ContactMethod).where(ContactMethod.person_id == person.id).order_by(ContactMethod.created_at)
    ).scalars().all()
    identity = _row(
        person,
        exclude=("reported_medical_history", "known_allergies_medicines", "created_by_staff_user_id"),
    )
    identity["phones"] = [
        {"value": c.value, "label": c.label or "PRIMARY", "verified_at": c.verified_at} for c in contacts
    ]
    identity["maternal_record_id"] = maternal_record_id(person.id)

    dating = db.execute(
        select(EpisodeDating).where(EpisodeDating.episode_id == episode.id, EpisodeDating.superseded_at.is_(None))
    ).scalar_one_or_none()
    ga = gestational_age(_today(), dating.lmp_date, dating.edd) if dating else None
    pregnancy = _row(episode, exclude=("dating_estimate", "dating_source", "mother_person_id"))
    pregnancy.update(
        registered_at=episode.created_at,
        registered_by_name=_name(db, episode.created_by_staff_user_id),
        lmp_date=dating.lmp_date if dating else None,
        edd=dating.edd if dating else None,
        edd_basis=dating.edd_basis if dating else None,
        dating_state=dating.state.value if dating else None,
        gestational_weeks=ga.weeks if ga else None,
        gestational_days=ga.days if ga else None,
        trimester=ga.trimester if ga else None,
    )

    obstetric = db.execute(select(ObstetricSummary).where(ObstetricSummary.episode_id == episode.id)).scalar_one_or_none()

    def live(model: Any) -> list[Any]:
        return list(
            db.execute(
                select(model).where(model.person_id == person.id, model.entered_in_error_at.is_(None)).order_by(model.created_at)
            ).scalars()
        )

    medical: dict[str, Any] | None = None
    previous: list[dict[str, Any]] = []
    if show_history:
        summary = db.execute(select(MedicalHistorySummary).where(MedicalHistorySummary.person_id == person.id)).scalar_one_or_none()
        medical = {
            "summary": _attributed(db, summary) if summary else None,
            "conditions": [_attributed(db, c) for c in live(MedicalCondition)],
            "surgeries": [_attributed(db, s) for s in live(SurgicalHistory)],
            "medications": [_attributed(db, m) for m in live(MedicationRecord)],
            "allergies": [_attributed(db, a) for a in live(AllergyRecord)],
            "family": [_attributed(db, f) for f in live(FamilyHistoryEntry)],
            "legacy_reported_history": person.reported_medical_history,
            "legacy_allergies_medicines": person.known_allergies_medicines,
        }
        previous = [_attributed(db, pp) for pp in live(PreviousPregnancy)]
    lifestyle_row = db.execute(select(LifestyleRecord).where(LifestyleRecord.person_id == person.id)).scalar_one_or_none()
    assessment = db.execute(select(ClinicalAssessment).where(ClinicalAssessment.episode_id == episode.id)).scalar_one_or_none()
    vitals = db.execute(
        select(Observation)
        .where(
            Observation.episode_id == episode.id,
            Observation.kind == ObservationKind.MEASUREMENT,
            Observation.superseded_at.is_(None),
        )
        .order_by(Observation.created_at)
    ).scalars().all()
    labs = db.execute(select(LabTest).where(LabTest.episode_id == episode.id).order_by(LabTest.created_at)).scalars().all()
    risks = db.execute(
        select(RiskStatusEntry).where(RiskStatusEntry.episode_id == episode.id).order_by(RiskStatusEntry.recorded_at.desc())
    ).scalars().all()
    assignment = db.execute(select(CareAssignment).where(CareAssignment.episode_id == episode.id)).scalar_one_or_none()
    assignment_out: dict[str, Any] | None = None
    if assignment is not None:
        assignment_out = _row(assignment)
        for field in ASSIGNABLE_ROLES:
            assignment_out[field.replace("_staff_user_id", "_name")] = _name(db, getattr(assignment, field))
        assignment_out["updated_by_name"] = _name(db, assignment.updated_by_staff_user_id)

    _audit(staff, "registration.read", "PregnancyEpisode", episode.id)
    return RegistrationSummaryOut(
        person_id=str(person.id),
        episode_id=str(episode.id),
        maternal_record_id=maternal_record_id(person.id),
        identity=identity,
        pregnancy=pregnancy,
        obstetric=_attributed(db, obstetric) if obstetric and show_history else None,
        previous_pregnancies=previous,
        medical=medical,
        history_withheld=not show_history,
        lifestyle=_attributed(db, lifestyle_row) if lifestyle_row and show_sensitive else None,
        lifestyle_withheld=lifestyle_row is not None and not show_sensitive,
        assessment=_attributed(db, assessment) if assessment else None,
        vitals=[
            {
                "name": o.name,
                "value": o.value_text,
                "unit": o.unit,
                "observed_on": o.observed_on,
                "source": o.source.value,
                "recorded_by_name": _name(db, o.recorded_by_staff_user_id),
            }
            for o in vitals
        ],
        labs=[_lab_out(db, t, show_sensitive) for t in labs],
        risk=_risk_out(db, risks[0]) if risks else None,
        risk_history=[_risk_out(db, r) for r in risks],
        assignment=assignment_out,
        pending=pending_items(db, person, episode),
        can_record_assessment=has_capability(roles, Capability.RECORD_INITIAL_ASSESSMENT),
        can_set_risk=has_capability(roles, Capability.SET_RISK_STATUS),
    )


# --- completing pending parts later --------------------------------------------------


@router.put(
    "/pregnancy-episodes/{episode_id}/initial-assessment",
    response_model=RegistrationSummaryOut,
    dependencies=[Depends(require_csrf_header)],
)
def put_assessment(
    episode_id: str, body: AssessmentUpdateIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> RegistrationSummaryOut:
    action = "registration.assessment"
    episode, _person, roles = _episode_for(db, staff, episode_id, action)
    _require(staff, roles, Capability.RECORD_INITIAL_ASSESSMENT, action, episode.id)
    if body.risk_status is not None and body.risk_status is not RiskStatus.NOT_ASSESSED:
        _require(staff, roles, Capability.SET_RISK_STATUS, action, episode.id)
    existing = db.execute(select(ClinicalAssessment).where(ClinicalAssessment.episode_id == episode.id)).scalar_one_or_none()
    if existing is not None and body.expected_version != existing.version:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=STALE)
    existing_tests = {t.test for t in db.execute(select(LabTest).where(LabTest.episode_id == episode.id)).scalars()}
    if any(t.test in existing_tests and t.test.value != "OTHER" for t in body.labs):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="That test is already recorded: update it instead.")
    _write_assessment(db, staff, episode, body, existing)
    if body.risk_status is not None and body.risk_status is not RiskStatus.NOT_ASSESSED:
        _add_risk(db, staff, episode.id, body.risk_status, body.risk_note)
    _commit(db)
    _audit(staff, action, "PregnancyEpisode", episode.id, created=existing is None)
    return registration_summary(episode_id, db, staff)


@router.post(
    "/pregnancy-episodes/{episode_id}/risk-status",
    response_model=RegistrationSummaryOut,
    dependencies=[Depends(require_csrf_header)],
)
def post_risk(
    episode_id: str, body: RiskIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> RegistrationSummaryOut:
    action = "registration.risk_status"
    episode, _person, roles = _episode_for(db, staff, episode_id, action)
    _require(staff, roles, Capability.SET_RISK_STATUS, action, episode.id)
    _add_risk(db, staff, episode.id, body.status, body.note)
    _commit(db)
    _audit(staff, action, "PregnancyEpisode", episode.id, status=body.status.value)
    return registration_summary(episode_id, db, staff)


@router.put(
    "/pregnancy-episodes/{episode_id}/care-assignment",
    response_model=RegistrationSummaryOut,
    dependencies=[Depends(require_csrf_header)],
)
def put_assignment(
    episode_id: str, body: AssignmentUpdateIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> RegistrationSummaryOut:
    action = "registration.care_assignment"
    episode, _person, roles = _episode_for(db, staff, episode_id, action)
    _require(staff, roles, Capability.REGISTER_MOTHER, action, episode.id)
    existing = db.execute(select(CareAssignment).where(CareAssignment.episode_id == episode.id)).scalar_one_or_none()
    if existing is not None and body.expected_version != existing.version:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=STALE)
    _write_assignment(db, staff, episode, body, existing)
    _commit(db)
    _audit(staff, action, "PregnancyEpisode", episode.id)
    return registration_summary(episode_id, db, staff)


@router.post("/lab-tests/{test_id}/update", response_model=LabTestOut, dependencies=[Depends(require_csrf_header)])
def update_lab(
    test_id: str, body: LabUpdateIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> LabTestOut:
    action = "registration.lab_update"
    test = db.get(LabTest, _id(test_id))
    if test is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    _episode, _person, roles = _episode_for(db, staff, str(test.episode_id), action)
    _require(staff, roles, Capability.RECORD_INITIAL_ASSESSMENT, action, test.id)
    if body.expected_version != test.version:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=STALE)
    test.status, test.test_date, test.result_text, test.unit = body.status, body.test_date, body.result_text, body.unit
    if body.verify:
        if body.status.value != "COMPLETED":
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Only a completed test can be verified.")
        test.verified_by_staff_user_id, test.verified_at = staff.id, _now()
    else:
        test.verified_by_staff_user_id, test.verified_at = None, None
    _commit(db)
    _audit(staff, action, "LabTest", test.id, verified=body.verify)
    return _lab_out(db, test, True)


# --- drafts: private to their author -------------------------------------------------


def _draft_size_ok(data: dict[str, Any]) -> None:
    import json

    if len(json.dumps(data, default=str)) > MAX_DRAFT_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="This draft is too large to save.")


def _draft_out(d: RegistrationDraft) -> DraftOut:
    return DraftOut(
        id=str(d.id),
        facility_id=str(d.facility_id),
        label=d.label,
        current_step=d.current_step,
        status=d.status.value,
        data=d.data,
        created_at=d.created_at,
        updated_at=d.updated_at,
        version=d.version,
    )


def _draft_audit(staff: StaffUser, action: str, draft_id: object, outcome: AuditOutcome = AuditOutcome.SUCCESS, **meta: object) -> None:
    """Draft events (pre-Week-4 F2). Drafts hold unsaved identity and
    clinical answers, so the audit records who touched which draft and
    when: never the label, the answers or anything else from the draft."""
    _audit(staff, action, "RegistrationDraft", draft_id, outcome, **meta)


def _my_draft(db: Session, staff: StaffUser, draft_id: str, action: str) -> tuple[RegistrationDraft, list[str]]:
    """An open draft of the caller's own, at a facility where they still
    work. Anything else is 404 (no existence leak) and audited as denied.
    The scope comes from the draft's facility on the server, never from
    the request: refusals inside the draft's own organisation are scoped to
    it, refusals from another organisation stay unscoped (existing policy).
    """
    draft = db.get(RegistrationDraft, _id(draft_id))
    if draft is None or draft.status is not DraftStatus.OPEN:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    if draft.created_by_staff_user_id != staff.id:
        facility = db.get(Facility, draft.facility_id)
        if facility is not None:
            note_same_organization_denial(db, staff, facility.organization_id, facility.id)
        _draft_audit(staff, action, draft.id, AuditOutcome.DENIED, reason="not_author")
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not found")
    try:
        require_facility_membership(db, staff, draft.facility_id)
    except HTTPException:
        _draft_audit(staff, action, draft.id, AuditOutcome.DENIED, reason="not_authorized")
        raise
    return draft, roles_at_facility(db, staff, draft.facility_id)


@router.get("/registration-drafts", response_model=list[DraftListItem])
def list_drafts(
    facility_id: str = Query(...), db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> list[DraftListItem]:
    fid = _id(facility_id)
    try:
        require_facility_membership(db, staff, fid)
    except HTTPException:
        _draft_audit(staff, "registration.draft_list", None, AuditOutcome.DENIED, reason="not_authorized")
        raise
    rows = db.execute(
        select(RegistrationDraft)
        .where(
            RegistrationDraft.facility_id == fid,
            RegistrationDraft.created_by_staff_user_id == staff.id,
            RegistrationDraft.status == DraftStatus.OPEN,
        )
        .order_by(RegistrationDraft.updated_at.desc())
    ).scalars().all()
    _draft_audit(staff, "registration.draft_list", None, count=len(rows))
    return [
        DraftListItem(id=str(d.id), facility_id=str(d.facility_id), label=d.label, current_step=d.current_step, updated_at=d.updated_at)
        for d in rows
    ]


@router.post(
    "/registration-drafts",
    response_model=DraftOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf_header)],
)
def create_draft(body: DraftIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)) -> DraftOut:
    fid = _id(body.facility_id)
    require_facility_membership(db, staff, fid)
    _require(staff, roles_at_facility(db, staff, fid), Capability.REGISTER_MOTHER, "registration.draft")
    _draft_size_ok(body.data)
    draft = RegistrationDraft(
        facility_id=fid,
        created_by_staff_user_id=staff.id,
        status=DraftStatus.OPEN,
        label=body.label,
        current_step=body.current_step,
        data=body.data,
    )
    db.add(draft)
    _commit(db)
    _draft_audit(staff, "registration.draft_save", draft.id)
    return _draft_out(draft)


@router.get("/registration-drafts/{draft_id}", response_model=DraftOut)
def get_draft(draft_id: str, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)) -> DraftOut:
    action = "registration.draft_read"
    draft, _roles = _my_draft(db, staff, draft_id, action)
    _draft_audit(staff, action, draft.id)
    return _draft_out(draft)


@router.put("/registration-drafts/{draft_id}", response_model=DraftOut, dependencies=[Depends(require_csrf_header)])
def update_draft(
    draft_id: str, body: DraftUpdateIn, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)
) -> DraftOut:
    action = "registration.draft_update"
    draft, roles = _my_draft(db, staff, draft_id, action)
    # Saving registration answers needs the same capability as starting the
    # draft: a role removed since then stops further saves.
    if not has_capability(roles, Capability.REGISTER_MOTHER):
        _draft_audit(staff, action, draft.id, AuditOutcome.DENIED, reason="missing_register_mother")
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=DENIED_MESSAGE[Capability.REGISTER_MOTHER])
    if body.expected_version != draft.version:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=STALE)
    _draft_size_ok(body.data)
    draft.label, draft.current_step, draft.data = body.label, body.current_step, body.data
    _commit(db)
    _draft_audit(staff, action, draft.id)
    return _draft_out(draft)


@router.post("/registration-drafts/{draft_id}/discard", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_csrf_header)])
def discard_draft(draft_id: str, db: Session = Depends(get_db), staff: StaffUser = Depends(get_current_staff)) -> None:
    action = "registration.draft_discard"
    draft, _roles = _my_draft(db, staff, draft_id, action)
    draft.status, draft.data = DraftStatus.DISCARDED, {}
    _commit(db)
    _draft_audit(staff, action, draft.id)


"""SG5 part 1 (Week 5): child care independent of the mother's episode,
vaccine records, raw measurements, milestones, child referrals, guardians,
content governance and offline visit-draft sync (AT19, AT20, AT21, AT29;
F029-F034; T016, T017).

All data is synthetic. Requires the suite's disposable local test database.
"""

import uuid
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import app
from app.models.audit import AuditEvent
from app.models.child_care import ChildMeasurement, SyncOperation, VaccineDose
from app.models.birth import FollowUpContact
from app.models.messaging import OutboxMessage, OutboxStatus
from app.models.staff import StaffMembership, StaffRole
from app.services.messaging import outbox
from tests.conftest import CSRF_HEADERS
from tests.factories import make_membership, make_mother, make_staff, make_world
from tests.messaging_helpers import FakeProvider, app_sessions, consent, local_time, setup_channel

PASSWORD = "synthetic-password-123"
TODAY = date.today()
TOMORROW_11 = local_time(11) + timedelta(days=1)


def _client(username: str) -> TestClient:
    c = TestClient(app)
    r = c.post("/api/v1/auth/login", json={"username": username, "password": PASSWORD}, headers=CSRF_HEADERS)
    assert r.status_code == 200, r.text
    return c


def _post(c: TestClient, url: str, body: dict | None = None, **headers: str):  # type: ignore[no-untyped-def]
    return c.post(f"/api/v1{url}", json=body or {}, headers={**CSRF_HEADERS, **headers})


def _get(c: TestClient, url: str, **params: object):  # type: ignore[no-untyped-def]
    return c.get(f"/api/v1{url}", params=params)


class _W:
    def __init__(self, db) -> None:  # type: ignore[no-untyped-def]
        tag = uuid.uuid4().hex[:5]
        self.a = make_world(db, f"s5a{tag}")
        self.b = make_world(db, f"s5b{tag}")
        self.asha = make_staff(db, f"asha{tag}", full_name="Synthetic ASHA")
        self.asha2 = make_staff(db, f"ashb{tag}", full_name="Synthetic Other ASHA")
        make_membership(db, self.asha, self.a.facility, StaffRole.ASHA)
        make_membership(db, self.asha2, self.a.facility, StaffRole.ASHA)
        self.mother, self.episode = make_mother(db, self.a, "Synthetic Child Mother", "+919000055001")
        self.coord = _client(self.a.coordinator.username)
        self.doc = _client(self.a.doctor.username)
        self.nurse = _client(self.a.nurse.username)
        self.asha_c = _client(self.asha.username)
        birth = _post(self.nurse, f"/pregnancy-episodes/{self.episode.id}/birth", {
            "occurred_on": str(TODAY - timedelta(days=30)), "date_precision": "EXACT", "place": "THIS_FACILITY",
            "source": "FACILITY_RECORD",
            "babies": [{"outcome": "LIVE_BIRTH", "full_name": "Synthetic Twin A"}, {"outcome": "LIVE_BIRTH", "full_name": "Synthetic Twin B"}],
        })
        assert birth.status_code == 201, birth.text
        self.child_a, self.child_b = (b["child"]["id"] for b in birth.json()["babies"])

    def contact(self, child_id: str | None = None, owner=None) -> dict:  # type: ignore[no-untyped-def]
        url = f"/children/{child_id}/follow-up-contacts" if child_id else f"/pregnancy-episodes/{self.episode.id}/follow-up-contacts"
        r = _post(self.coord, url, {"label": "Synthetic newborn visit", "contact_type": "HOME_VISIT", "planned_on": str(TODAY),
                                    "owner_staff_user_id": str((owner or self.asha).id)})
        assert r.status_code == 201, r.text
        return r.json()


@pytest.fixture
def w(db_session) -> _W:  # type: ignore[no-untyped-def]
    return _W(db_session)


def _care(c: TestClient, child_id: str) -> dict:
    r = _get(c, f"/children/{child_id}/care")
    assert r.status_code == 200, r.text
    return r.json()


PLAN = {"schedule_reference": "Synthetic facility schedule ref v1 (placeholder)", "doses": [
    {"vaccine": "Synthetic Vaccine X", "dose_label": "1", "planned_on": str(TODAY + timedelta(days=10))},
    {"vaccine": "Synthetic Vaccine X", "dose_label": "2", "planned_on": str(TODAY + timedelta(days=40))},
    {"vaccine": "Synthetic Vaccine Y", "dose_label": "1", "planned_on": str(TODAY + timedelta(days=10))},
]}


# --- AT19: child plan, doses, measurements, continuity -------------------------------------------


def test_AT19_only_a_clinician_approves_the_plan_and_no_schedule_is_invented(w):
    assert _post(w.nurse, f"/children/{w.child_a}/plan", PLAN).status_code == 403
    assert _post(w.coord, f"/children/{w.child_a}/plan", PLAN).status_code == 403
    assert _care(w.coord, w.child_a)["doses"] == []  # nothing until a clinician approves
    r = _post(w.doc, f"/children/{w.child_a}/plan", PLAN)
    assert r.status_code == 201, r.text
    care = r.json()
    assert care["plan"]["version_no"] == 1 and len(care["doses"]) == 3
    assert all(d["status"] == "PLANNED" and d["verification"] == "NOT_APPLICABLE" for d in care["doses"])
    assert _care(w.coord, w.child_b)["doses"] == []  # the twin's record is separate


def test_AT19_outside_dose_then_verification_then_plan_change_without_duplicates(w, db_session):
    _post(w.doc, f"/children/{w.child_a}/plan", PLAN)
    outside = _post(w.asha_c, f"/children/{w.child_a}/doses", {
        "vaccine": "synthetic vaccine x", "dose_label": "1", "outcome": "REPORTED", "given_on": str(TODAY - timedelta(days=2)),
        "given_on_precision": "EXACT", "provider_name": "Synthetic outreach camp", "evidence": "MCP_CARD"})
    assert outside.status_code == 201, outside.text
    dose = outside.json()
    assert dose["status"] == "REPORTED" and dose["source"] == "OUTSIDE" and dose["verification"] == "UNVERIFIED"
    assert dose["planned_on"] == PLAN["doses"][0]["planned_on"]  # the planned row was updated, not duplicated
    # Recording it again is refused: no duplicate dose.
    assert _post(w.asha_c, f"/children/{w.child_a}/doses", {"vaccine": "Synthetic Vaccine X", "dose_label": "1", "outcome": "REPORTED",
                                                            "given_on": str(TODAY), "given_on_precision": "EXACT"}).status_code == 409
    # Verification: clinical-care roles only, with documentary evidence.
    assert _post(w.asha_c, f"/doses/{dose['id']}/verify", {"expected_version": dose["version"], "evidence": "MCP_CARD"}).status_code == 403
    assert _post(w.nurse, f"/doses/{dose['id']}/verify", {"expected_version": dose["version"], "evidence": "FAMILY_VERBAL"}).status_code == 422
    verified = _post(w.nurse, f"/doses/{dose['id']}/verify", {"expected_version": dose["version"], "evidence": "MCP_CARD"})
    assert verified.json()["verification"] == "VERIFIED"
    # The clinician changes the plan: X-2 moves, Y-1 is dropped, Z-1 added.
    new_plan = {"schedule_reference": "Synthetic facility schedule ref v2 (placeholder)", "doses": [
        {"vaccine": "Synthetic Vaccine X", "dose_label": "1", "planned_on": str(TODAY + timedelta(days=10))},
        {"vaccine": "Synthetic Vaccine X", "dose_label": "2", "planned_on": str(TODAY + timedelta(days=50))},
        {"vaccine": "Synthetic Vaccine Z", "dose_label": "1", "planned_on": str(TODAY + timedelta(days=20))},
    ]}
    care = _post(w.doc, f"/children/{w.child_a}/plan", new_plan).json()
    assert care["plan"]["version_no"] == 2 and [p["version_no"] for p in care["plan_history"]] == [1]
    by_key = {(d["vaccine"], d["dose_label"]): d for d in care["doses"]}
    assert set(by_key) == {("Synthetic Vaccine X", "1"), ("Synthetic Vaccine X", "2"), ("Synthetic Vaccine Z", "1")}
    assert by_key[("Synthetic Vaccine X", "1")]["status"] == "REPORTED"  # recorded dose untouched
    assert by_key[("Synthetic Vaccine X", "2")]["planned_on"] == str(TODAY + timedelta(days=50))
    db_session.expire_all()
    rows = db_session.execute(select(VaccineDose).where(VaccineDose.child_id == uuid.UUID(w.child_a))).scalars().all()
    live_x = [r for r in rows if r.vaccine.lower() == "synthetic vaccine x" and r.status.value != "CANCELLED"]
    assert len(live_x) == 2  # one row per dose, never two


def test_AT19_unknown_dose_stays_unknown_and_given_here_is_verified_by_the_vaccinator(w):
    unknown = _post(w.asha_c, f"/children/{w.child_a}/doses", {"vaccine": "Synthetic Vaccine Y", "dose_label": "1", "outcome": "UNKNOWN"}).json()
    assert unknown["status"] == "UNKNOWN" and unknown["given_on"] is None and unknown["verification"] == "NOT_APPLICABLE"
    body = {"vaccine": "Synthetic Vaccine W", "dose_label": "1", "outcome": "ADMINISTERED", "given_on": str(TODAY), "given_on_precision": "EXACT",
            "evidence": "OFFICIAL_RECORD"}
    assert _post(w.asha_c, f"/children/{w.child_a}/doses", body).status_code == 403  # ASHA does not administer here
    given = _post(w.nurse, f"/children/{w.child_a}/doses", body, **{"Idempotency-Key": "dose-1"})
    again = _post(w.nurse, f"/children/{w.child_a}/doses", body, **{"Idempotency-Key": "dose-1"})
    assert given.status_code == 201 and again.status_code == 200 and given.json()["id"] == again.json()["id"]
    assert given.json()["source"] == "GIVEN_HERE" and given.json()["verification"] == "VERIFIED"


def test_AT19_measurements_are_raw_with_unit_and_source_and_corrections_keep_the_original(w):
    r = _post(w.asha_c, f"/children/{w.child_a}/measurements", {"kind": "WEIGHT", "value": "3.450", "unit": "kg",
                                                                 "measured_on": str(TODAY), "source": "ANGANWADI"})
    assert r.status_code == 201, r.text
    m = r.json()
    assert m["value"] == "3.45" and m["unit"] == "kg" and m["interpretation"] == "NONE"
    assert set(m) == {"id", "kind", "other_name", "value", "unit", "measured_on", "source", "recorded_by_name", "recorded_at",
                      "superseded_at", "correction_reason", "interpretation"}  # no percentile, z-score or label
    assert _post(w.asha_c, f"/children/{w.child_a}/measurements", {"kind": "WEIGHT", "value": "3.4", "unit": "cm",
                                                                    "measured_on": str(TODAY), "source": "ANGANWADI"}).status_code == 422
    fixed = _post(w.asha_c, f"/measurements/{m['id']}/correct", {"kind": "WEIGHT", "value": "3.540", "unit": "kg", "measured_on": str(TODAY),
                                                                   "source": "ANGANWADI", "correction_reason": "TYPING_ERROR"})
    assert fixed.status_code == 201
    history = _care(w.coord, w.child_a)["measurements"]
    assert [h["value"] for h in history if h["superseded_at"] is None] == ["3.54"]
    assert any(h["value"] == "3.45" and h["superseded_at"] for h in history)


def test_AT19_child_work_continues_after_the_mother_episode_closes(w):
    _post(w.doc, f"/children/{w.child_a}/plan", PLAN)
    contact = w.contact(w.child_a)
    assert _post(w.nurse, f"/pregnancy-episodes/{w.episode.id}/close", {"reason": "CARE_COMPLETED"}).status_code == 403
    closed = _post(w.doc, f"/pregnancy-episodes/{w.episode.id}/close", {"reason": "CARE_COMPLETED"})
    assert closed.status_code == 200 and closed.json()["children_unaffected"] == 2
    # Everything about the child still works.
    assert len(_care(w.coord, w.child_a)["doses"]) == 3
    assert _post(w.asha_c, f"/children/{w.child_a}/measurements", {"kind": "LENGTH_HEIGHT", "value": "52", "unit": "cm",
                                                                    "measured_on": str(TODAY), "source": "MEASURED_HERE"}).status_code == 201
    done = _post(w.asha_c, f"/follow-up-contacts/{contact['id']}/complete",
                 {"expected_version": contact["version"], "completed_on": str(TODAY), "completion_source": "IN_PERSON"})
    assert done.status_code == 200
    assert _post(w.doc, f"/children/{w.child_a}/referrals", {"destination_name": "Synthetic paediatric clinic",
                                                              "owner_staff_user_id": str(w.a.nurse.id)}).status_code == 201


def test_milestones_are_recorded_as_reported_and_referrals_track_to_closure(w):
    m = _post(w.asha_c, f"/children/{w.child_a}/milestones", {"milestone": "Synthetic milestone (approved list item)", "observation": "REPORTED_NOT_YET",
                                                               "reported_on": str(TODAY), "source": "FAMILY_REPORT"})
    assert m.status_code == 201 and m.json()["observation"] == "REPORTED_NOT_YET" and "delayed" not in str(m.json()).lower()
    assert _post(w.asha_c, f"/children/{w.child_a}/referrals", {"destination_name": "x", "owner_staff_user_id": str(w.asha.id)}).status_code == 403
    body = {"destination_name": "Synthetic district hospital", "clinician_instruction": "Synthetic instruction", "owner_staff_user_id": str(w.asha.id)}
    r1 = _post(w.doc, f"/children/{w.child_a}/referrals", body, **{"Idempotency-Key": "ref-1"})
    r2 = _post(w.doc, f"/children/{w.child_a}/referrals", body, **{"Idempotency-Key": "ref-1"})
    assert r1.status_code == 201 and r2.status_code == 200 and r1.json()["id"] == r2.json()["id"]
    ref = r1.json()
    assert _post(w.asha_c, f"/child-referrals/{ref['id']}/step", {"expected_version": ref["version"], "to": "CLOSED"}).status_code == 422
    step = _post(w.asha_c, f"/child-referrals/{ref['id']}/step", {"expected_version": ref["version"], "to": "CONTACTED"})
    assert step.json()["status"] == "CONTACTED"


def test_other_organisations_cannot_open_or_write_the_child_record(w):
    other = _client(w.b.coordinator.username)
    assert _get(other, f"/children/{w.child_a}/care").status_code == 404
    assert _post(other, f"/children/{w.child_a}/measurements", {"kind": "WEIGHT", "value": "3", "unit": "kg", "measured_on": str(TODAY),
                                                                 "source": "MEASURED_HERE"}).status_code == 404


# --- AT29 / F032: guardians ----------------------------------------------------------------------


def test_AT29_unverified_guardian_gets_nothing_until_verified_and_loses_it_on_revoke(w, db_session):
    g = _post(w.asha_c, f"/children/{w.child_a}/guardians", {"full_name": "Synthetic Grandmother", "relationship": "GRANDPARENT",
                                                              "scopes": ["REMINDERS", "CHILD_RECORD"]})
    assert g.status_code == 201, g.text
    link = g.json()
    assert link["status"] == "UNVERIFIED"
    check = _get(w.asha_c, f"/guardian-links/{link['id']}/check", scope="CHILD_RECORD").json()
    assert check == {"allowed": False, "reason": "UNVERIFIED"}
    assert _post(w.asha_c, f"/guardian-links/{link['id']}/verify", {"expected_version": link["version"], "evidence": "ID_DOCUMENT"}).status_code == 403
    verified = _post(w.coord, f"/guardian-links/{link['id']}/verify", {"expected_version": link["version"], "evidence": "ID_DOCUMENT"}).json()
    assert verified["status"] == "VERIFIED"
    assert _get(w.coord, f"/guardian-links/{link['id']}/check", scope="CHILD_RECORD").json()["allowed"] is True
    assert _get(w.coord, f"/guardian-links/{link['id']}/check", scope="NEXT_STEP").json() == {"allowed": False, "reason": "SCOPE_NOT_GRANTED"}
    revoked = _post(w.coord, f"/guardian-links/{link['id']}/revoke", {"expected_version": verified["version"], "reason": "RELATIONSHIP_CHANGED"})
    assert revoked.json()["status"] == "REVOKED"
    assert _get(w.coord, f"/guardian-links/{link['id']}/check", scope="CHILD_RECORD").json()["allowed"] is False
    # The guardian is a separate person; no phone was taken.
    assert "phone" not in str(link).lower()


# --- AT20: offline drafts and sync ----------------------------------------------------------------


def _draft(contact: dict, op: str | None = None, **extra: object) -> dict:
    return {"operation_id": op or str(uuid.uuid4()), "contact_id": contact["id"], "base_version": contact["version"],
            "completed_on": str(TODAY), "completion_source": "IN_PERSON", "outcome_note": "Synthetic visit note",
            "measurements": [{"kind": "WEIGHT", "value": "3.9", "unit": "kg"}], **extra}


def test_AT20_replaying_the_same_draft_creates_one_visit_and_one_measurement(w, db_session):
    contact = w.contact(w.child_a)
    body = _draft(contact)
    first = _post(w.asha_c, "/sync/visit-drafts", body)
    second = _post(w.asha_c, "/sync/visit-drafts", body)
    third = _post(w.asha_c, "/sync/visit-drafts", body)
    assert first.status_code == second.status_code == third.status_code == 200, first.text
    assert first.json()["result"] == "APPLIED" and not first.json()["replayed"]
    assert second.json()["result"] == "APPLIED" and second.json()["replayed"] and third.json()["replayed"]
    db_session.expire_all()
    c = db_session.get(FollowUpContact, uuid.UUID(contact["id"]))
    assert c.status.value == "COMPLETED" and c.outcome_note == "Synthetic visit note"
    measurements = db_session.execute(select(ChildMeasurement).where(ChildMeasurement.child_id == uuid.UUID(w.child_a))).scalars().all()
    assert len(measurements) == 1 and measurements[0].sync_operation_id == uuid.UUID(body["operation_id"])
    assert len(db_session.execute(select(SyncOperation).where(SyncOperation.contact_id == c.id)).scalars().all()) == 1
    # The same operation ID with different content is refused, not applied.
    changed = _post(w.asha_c, "/sync/visit-drafts", {**body, "outcome_note": "Different"})
    assert changed.status_code == 409


def test_AT20_a_stale_draft_is_a_conflict_and_never_overwrites_the_newer_plan(w, db_session):
    contact = w.contact(w.child_a)
    draft = _draft(contact)
    # Online, a coordinator changes the visit (new date) after the draft began.
    moved = w.coord.put(f"/api/v1/follow-up-contacts/{contact['id']}", json={
        "expected_version": contact["version"], "label": "Synthetic newborn visit (moved)", "contact_type": "CLINIC_VISIT",
        "planned_on": str(TODAY + timedelta(days=1)), "owner_staff_user_id": str(w.asha.id)}, headers=CSRF_HEADERS)
    assert moved.status_code == 200
    r = _post(w.asha_c, "/sync/visit-drafts", draft)
    assert r.json()["result"] == "CONFLICT" and r.json()["reason"] == "RECORD_CHANGED" and r.json()["conflict_id"]
    again = _post(w.asha_c, "/sync/visit-drafts", draft)
    assert again.json()["result"] == "CONFLICT" and again.json()["conflict_id"] == r.json()["conflict_id"]
    db_session.expire_all()
    c = db_session.get(FollowUpContact, uuid.UUID(contact["id"]))
    assert c.status.value == "PLANNED" and c.contact_type.value == "CLINIC_VISIT"  # the newer plan stands
    assert db_session.execute(select(ChildMeasurement).where(ChildMeasurement.child_id == uuid.UUID(w.child_a))).scalars().all() == []
    # Visible to an authorised person, who decides.
    assert _get(w.asha_c, "/sync/conflicts", facility_id=str(w.a.facility.id)).status_code == 403
    conflicts = _get(w.coord, "/sync/conflicts", facility_id=str(w.a.facility.id)).json()
    assert [x["id"] for x in conflicts] == [r.json()["conflict_id"]] and conflicts[0]["draft"]["outcome_note"] == "Synthetic visit note"
    resolved = _post(w.coord, f"/sync/conflicts/{conflicts[0]['id']}/resolve", {"expected_version": conflicts[0]["version"], "action": "APPLY_TO_CURRENT"})
    assert resolved.status_code == 200 and resolved.json()["status"] == "APPLIED"
    db_session.expire_all()
    assert db_session.get(FollowUpContact, uuid.UUID(contact["id"])).status.value == "COMPLETED"


def test_AT20_only_the_assigned_worker_and_current_members_can_sync(w, db_session):
    contact = w.contact(w.child_a)  # owned by w.asha
    other = _post(_client(w.asha2.username), "/sync/visit-drafts", _draft(contact))
    assert other.status_code == 200 and other.json()["result"] == "REJECTED" and other.json()["reason"] == "NOT_ASSIGNED"
    # Membership revoked while offline: the draft is rejected at sync.
    m = db_session.execute(select(StaffMembership).where(StaffMembership.staff_user_id == w.asha.id)).scalar_one()
    m.active = False
    db_session.commit()
    gone = _post(w.asha_c, "/sync/visit-drafts", _draft(contact))
    assert gone.json()["result"] == "REJECTED" and gone.json()["reason"] == "NOT_A_MEMBER"
    db_session.expire_all()
    assert db_session.get(FollowUpContact, uuid.UUID(contact["id"])).status.value == "PLANNED"
    events = db_session.execute(select(AuditEvent).where(AuditEvent.action == "sync.visit_draft")).scalars().all()
    assert all("Synthetic visit note" not in str(e.metadata_json) for e in events)


def test_AT20_mother_visits_cannot_carry_child_measurements(w):
    contact = w.contact()
    assert _post(w.asha_c, "/sync/visit-drafts", _draft(contact)).status_code == 422
    ok = _post(w.asha_c, "/sync/visit-drafts", _draft(contact, measurements=[]))
    assert ok.json()["result"] == "APPLIED"


# --- AT21: content governance ---------------------------------------------------------------------


def _content(w: _W, **extra: object) -> dict:
    r = _post(w.coord, "/content-versions", {"facility_id": str(w.a.facility.id), "topic": "Synthetic topic: newborn warmth", "stage": "Newborn",
                                              "language": "en", "version_label": "v1", "body_text": "Synthetic approved text (placeholder)",
                                              "audio_reference": "synthetic/warmth-en-v1.mp3", "audio_language": "en", "source": "Synthetic source", **extra})
    assert r.status_code == 201, r.text
    return r.json()


def test_AT21_only_approved_matching_versions_are_published_and_withdrawal_stops_distribution(w, db_session):
    assert _post(w.coord, "/content-versions", {"facility_id": str(w.a.facility.id), "topic": "t", "stage": "s", "language": "en",
                                                 "version_label": "v1", "body_text": "x", "audio_reference": "a.mp3", "audio_language": "hi",
                                                 "source": "s"}).status_code == 422  # audio language must match
    c = _content(w)
    assert _post(w.doc, f"/content-versions/{c['id']}/publish", {"expected_version": c["version"]}).status_code == 409  # unapproved
    assert _post(w.doc, f"/content-versions/{c['id']}/approve", {"expected_version": c["version"]}).status_code == 409  # no language review
    c = _post(w.coord, f"/content-versions/{c['id']}/language-review", {"expected_version": c["version"]}).json()
    assert _post(w.coord, f"/content-versions/{c['id']}/approve", {"expected_version": c["version"]}).status_code == 403  # clinician only
    c = _post(w.doc, f"/content-versions/{c['id']}/approve", {"expected_version": c["version"]}).json()
    assert TestClient(app).get(f"/api/v1/public/content/{c['id']}").status_code == 404  # approved but not published
    c = _post(w.doc, f"/content-versions/{c['id']}/publish", {"expected_version": c["version"]}).json()
    assert c["status"] == "PUBLISHED"
    public = TestClient(app).get(f"/api/v1/public/content/{c['id']}")
    assert public.status_code == 200 and public.headers["cache-control"] == "public, max-age=3600"

    # A queued message carrying this version, then a withdrawal.
    setup_channel(w.a.org.id)
    consent(db_session, w.mother.id, w.a.coordinator.id)
    contact = w.contact()
    queued = _post(w.coord, f"/follow-up-contacts/{contact['id']}/reminders").json()
    row = db_session.get(OutboxMessage, uuid.UUID(queued["message_id"]))
    row.content_version_id = uuid.UUID(c["id"])
    db_session.commit()
    withdrawn = _post(w.coord, f"/content-versions/{c['id']}/withdraw", {"expected_version": c["version"], "withdraw_reason": "CLINICAL_RECALL"})
    assert withdrawn.status_code == 200 and withdrawn.json()["status"] == "WITHDRAWN"
    db_session.expire_all()
    assert db_session.get(OutboxMessage, row.id).status_reason == "CONTENT_WITHDRAWN"
    gone = TestClient(app).get(f"/api/v1/public/content/{c['id']}")
    assert gone.status_code == 410 and gone.headers["cache-control"] == "no-store"
    assert _post(w.doc, f"/content-versions/{c['id']}/publish", {"expected_version": withdrawn.json()["version"]}).status_code == 409


def test_AT21_final_send_rechecks_content_status(w, db_session):
    c = _content(w)
    c = _post(w.coord, f"/content-versions/{c['id']}/language-review", {"expected_version": c["version"]}).json()
    c = _post(w.doc, f"/content-versions/{c['id']}/approve", {"expected_version": c["version"]}).json()
    c = _post(w.doc, f"/content-versions/{c['id']}/publish", {"expected_version": c["version"]}).json()
    setup_channel(w.a.org.id)
    consent(db_session, w.mother.id, w.a.coordinator.id)
    contact = w.contact()
    queued = _post(w.coord, f"/follow-up-contacts/{contact['id']}/reminders").json()
    _post(w.coord, f"/content-versions/{c['id']}/withdraw", {"expected_version": c["version"], "withdraw_reason": "WORDING_ERROR"})
    # The message is linked (and re-queued) after the withdrawal, as in a race.
    row = db_session.get(OutboxMessage, uuid.UUID(queued["message_id"]))
    row.content_version_id, row.status = uuid.UUID(c["id"]), OutboxStatus.QUEUED
    db_session.commit()
    provider = FakeProvider()
    outbox.run_once(app_sessions(), lambda _: provider, "w5", now=TOMORROW_11)
    db_session.expire_all()
    assert db_session.get(OutboxMessage, row.id).status_reason == "CONTENT_WITHDRAWN" and provider.sent == []


def test_publishing_a_new_version_supersedes_the_old_one(w):
    def publish(label: str) -> dict:
        c = _content(w, version_label=label)
        c = _post(w.coord, f"/content-versions/{c['id']}/language-review", {"expected_version": c["version"]}).json()
        c = _post(w.doc, f"/content-versions/{c['id']}/approve", {"expected_version": c["version"]}).json()
        return _post(w.doc, f"/content-versions/{c['id']}/publish", {"expected_version": c["version"]}).json()

    v1, v2 = publish("v1"), publish("v2")
    statuses = {x["version_label"]: x["status"] for x in _get(w.coord, "/content-versions", facility_id=str(w.a.facility.id)).json()}
    assert statuses == {"v1": "SUPERSEDED", "v2": "PUBLISHED"}
    assert TestClient(app).get(f"/api/v1/public/content/{v1['id']}").status_code == 404
    assert TestClient(app).get(f"/api/v1/public/content/{v2['id']}").status_code == 200
    assert _get(_client(w.b.coordinator.username), "/content-versions", facility_id=str(w.a.facility.id)).status_code == 404

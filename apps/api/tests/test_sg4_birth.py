"""SG4 (Week 4): birth, twins, separate discharge, loss pause, transfer,
readmission, postnatal/newborn follow-up, private concerns, family-planning
notes (AT15-AT18, AT29; F021-F028; T014, T015).

All data is synthetic. Requires the suite's disposable local test database.
Messages are sent only to the in-test FakeProvider.
"""

import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import app
from app.models.audit import AuditEvent
from app.models.birth import Child, MessagePause
from app.models.care import CareTask, TaskKind, TaskStatus
from app.models.identity import AgePrecision, Person
from app.models.messaging import MessageSubject, OutboxMessage, OutboxStatus
from app.models.pregnancy import PregnancyEpisode
from app.models.staff import StaffRole, StaffUser
from app.services.messaging import outbox
from tests.conftest import CSRF_HEADERS
from tests.factories import make_facility, make_membership, make_mother, make_staff, make_world
from tests.messaging_helpers import FakeProvider, app_sessions, appointment, consent, local_time, setup_channel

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


def _put(c: TestClient, url: str, body: dict):  # type: ignore[no-untyped-def]
    return c.put(f"/api/v1{url}", json=body, headers=CSRF_HEADERS)


def _get(c: TestClient, url: str, **params: object):  # type: ignore[no-untyped-def]
    return c.get(f"/api/v1{url}", params=params)


class _W:
    """Facility A (coordinator, doctor, nurse, ASHA), facility A2 in the same
    organisation (coordinator, nurse), and another organisation B."""

    def __init__(self, db) -> None:  # type: ignore[no-untyped-def]
        tag = uuid.uuid4().hex[:5]
        self.db = db
        self.a = make_world(db, f"s4a{tag}")
        self.b = make_world(db, f"s4b{tag}")
        self.asha = make_staff(db, f"asha{tag}", full_name="Synthetic ASHA")
        make_membership(db, self.asha, self.a.facility, StaffRole.ASHA)
        self.a2 = make_facility(db, self.a.org, f"Synthetic Facility A2 {tag}")
        self.a2_coord = make_staff(db, f"a2c{tag}", full_name="Synthetic A2 Coordinator")
        self.a2_nurse = make_staff(db, f"a2n{tag}", full_name="Synthetic A2 Nurse")
        self.a2_asha = make_staff(db, f"a2a{tag}", full_name="Synthetic A2 ASHA")
        make_membership(db, self.a2_coord, self.a2, StaffRole.COORDINATOR)
        make_membership(db, self.a2_nurse, self.a2, StaffRole.NURSE)
        make_membership(db, self.a2_asha, self.a2, StaffRole.ASHA)
        self.mother, self.episode = make_mother(db, self.a, "Synthetic Birth Mother", "+919000044001")
        self.coord = _client(self.a.coordinator.username)
        self.doc = _client(self.a.doctor.username)
        self.nurse = _client(self.a.nurse.username)
        self.asha_c = _client(self.asha.username)

    def twins(self, **extra: object) -> dict:
        body = {
            "occurred_on": str(TODAY - timedelta(days=2)),
            "date_precision": "EXACT",
            "occurred_time": "04:30:00",
            "place": "THIS_FACILITY",
            "source": "FACILITY_RECORD",
            "facility_summary": "Synthetic summary",
            "babies": [
                {"outcome": "LIVE_BIRTH", "full_name": "Synthetic Baby A"},
                {"outcome": "LIVE_BIRTH", "full_name": "Synthetic Baby B"},
            ],
            **extra,
        }
        r = _post(self.nurse, f"/pregnancy-episodes/{self.episode.id}/birth", body)
        assert r.status_code == 201, r.text
        return r.json()


@pytest.fixture
def w(db_session) -> _W:  # type: ignore[no-untyped-def]
    return _W(db_session)


def _events(db, action: str) -> list[AuditEvent]:  # type: ignore[no-untyped-def]
    db.expire_all()
    return list(db.execute(select(AuditEvent).where(AuditEvent.action == action)).scalars())


# --- AT15: birth and twins ----------------------------------------------------------------------


def test_AT15_twins_are_two_people_with_their_own_records(w, db_session):
    birth = w.twins()
    a, b = (x["child"] for x in birth["babies"])
    assert birth["current"]["baby_count"] == 2
    assert a["id"] != b["id"] and a["person_id"] != b["person_id"]
    for child, order in ((a, 1), (b, 2)):
        assert child["birth_order"] == order
        assert child["mother_person_id"] == str(w.mother.id)
        assert child["episode_id"] == str(w.episode.id)
        assert child["facility_id"] == str(w.a.facility.id)
    # Siblings link to each other through the birth, never through a phone.
    detail = _get(w.coord, f"/children/{a['id']}").json()
    assert [s["id"] for s in detail["siblings"]] == [b["id"]]
    assert detail["birth_outcome"] == "LIVE_BIRTH"


def test_AT15_updating_one_twin_leaves_the_sibling_and_mother_unchanged(w, db_session):
    a, b = (x["child"] for x in w.twins()["babies"])
    r = _put(
        w.nurse,
        f"/children/{a['id']}",
        {"expected_version": a["version"], "full_name": "Synthetic Named Girl", "birth_date": None,
         "birth_date_precision": "UNKNOWN", "birth_time": None, "source": "FAMILY_REPORT"},
    )
    assert r.status_code == 200, r.text
    assert r.json()["full_name"] == "Synthetic Named Girl" and r.json()["birth_date"] is None
    after_b = _get(w.coord, f"/children/{b['id']}").json()["child"]
    assert after_b == b  # identical, version included
    db_session.expire_all()
    assert db_session.get(Person, w.mother.id).full_name == "Synthetic Birth Mother"
    # Stale version on the same child is refused.
    stale = _put(w.nurse, f"/children/{a['id']}", {"expected_version": a["version"], "full_name": "x",
                                                   "birth_date_precision": "UNKNOWN", "source": "UNKNOWN"})
    assert stale.status_code == 409


def test_AT15_unknown_facts_stay_unknown(w, db_session):
    body = {"date_precision": "UNKNOWN", "place": "UNKNOWN", "source": "FAMILY_REPORT",
            "babies": [{"outcome": "LIVE_BIRTH", "full_name": "Synthetic Unknown Date Baby"}]}
    r = _post(w.nurse, f"/pregnancy-episodes/{w.episode.id}/birth", body)
    assert r.status_code == 201, r.text
    child = r.json()["babies"][0]["child"]
    assert child["birth_date"] is None and child["birth_time"] is None and child["birth_date_precision"] == "UNKNOWN"
    person = db_session.get(Person, uuid.UUID(child["person_id"]))
    assert person.date_of_birth is None and person.age_precision is AgePrecision.UNKNOWN
    # A time without an exact date, or a date with UNKNOWN precision, is refused.
    bad = _post(w.nurse, f"/pregnancy-episodes/{w.episode.id}/birth",
                {**body, "date_precision": "APPROXIMATE", "occurred_on": str(TODAY), "occurred_time": "01:00:00"})
    assert bad.status_code == 422


def test_birth_is_recorded_once_and_a_retry_with_the_same_key_returns_it(w, db_session):
    body = {"occurred_on": str(TODAY), "date_precision": "EXACT", "place": "HOME", "source": "FAMILY_REPORT",
            "babies": [{"outcome": "LIVE_BIRTH", "full_name": "Synthetic Single Baby"}]}
    url = f"/pregnancy-episodes/{w.episode.id}/birth"
    first = _post(w.nurse, url, body, **{"Idempotency-Key": "birth-key-1"})
    again = _post(w.nurse, url, body, **{"Idempotency-Key": "birth-key-1"})
    assert first.status_code == 201 and again.status_code == 200
    assert again.json()["babies"][0]["child"]["id"] == first.json()["babies"][0]["child"]["id"]
    assert _post(w.nurse, url, body).status_code == 409  # without the key: already recorded
    db_session.expire_all()
    assert len(db_session.execute(select(Child).where(Child.episode_id == w.episode.id)).scalars().all()) == 1


def test_birth_correction_keeps_the_earlier_record_and_the_children(w):
    birth = w.twins()
    r = _post(
        w.nurse, f"/pregnancy-episodes/{w.episode.id}/birth/correct",
        {"expected_version": birth["current"]["version"], "occurred_on": str(TODAY - timedelta(days=3)),
         "date_precision": "EXACT", "place": "THIS_FACILITY", "source": "FACILITY_RECORD", "correction_reason": "Wrong day"},
    )
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["current"]["occurred_on"] == str(TODAY - timedelta(days=3))
    assert len(out["history"]) == 1 and out["history"][0]["occurred_on"] == str(TODAY - timedelta(days=2))
    assert [b["child"]["id"] for b in out["babies"]] == [b["child"]["id"] for b in birth["babies"]]


def test_who_may_record_a_birth(w, db_session):
    body = {"date_precision": "UNKNOWN", "place": "UNKNOWN", "source": "UNKNOWN",
            "babies": [{"outcome": "LIVE_BIRTH", "full_name": "Synthetic Baby"}]}
    url = f"/pregnancy-episodes/{w.episode.id}/birth"
    assert _post(w.asha_c, url, body).status_code == 403  # ASHA: not this action
    assert _post(_client(w.b.coordinator.username), url, body).status_code == 404  # other organisation
    assert _post(_client(w.a2_coord.username), url, body).status_code == 404  # other facility
    denied = _events(db_session, "birth.record")
    assert any(e.outcome.value == "DENIED" for e in denied)


# --- AT29: a child with incomplete history ---------------------------------------------------------


def test_AT29_child_without_episode_or_dates_is_recorded_without_invention(w, db_session):
    r = _post(w.coord, "/children", {"facility_id": str(w.a.facility.id), "full_name": "Synthetic Older Child",
                                       "birth_date_precision": "UNKNOWN", "source": "FAMILY_REPORT"})
    assert r.status_code == 201, r.text
    child = r.json()
    assert child["episode_id"] is None and child["mother_person_id"] is None and child["birth_date"] is None
    person = db_session.get(Person, uuid.UUID(child["person_id"]))
    assert person.date_of_birth is None and person.age_precision is AgePrecision.UNKNOWN
    # An explicit mother link must be a mother of this facility.
    other_mother, other_ep = make_mother(db_session, w.b, "Synthetic Other Mother", "+919000044002")
    bad = _post(w.coord, "/children", {"facility_id": str(w.a.facility.id), "full_name": "Synthetic Child",
                                        "birth_date_precision": "UNKNOWN", "source": "UNKNOWN",
                                        "mother_person_id": str(other_mother.id)})
    assert bad.status_code == 422
    bad_ep = _post(w.coord, "/children", {"facility_id": str(w.a.facility.id), "full_name": "Synthetic Child",
                                           "birth_date_precision": "UNKNOWN", "source": "UNKNOWN",
                                           "episode_id": str(other_ep.id)})
    assert bad_ep.status_code == 422
    # A request naming another organisation's facility is refused (404).
    assert _post(w.coord, "/children", {"facility_id": str(w.b.facility.id), "full_name": "x",
                                         "birth_date_precision": "UNKNOWN", "source": "UNKNOWN"}).status_code == 404


# --- AT16: separate discharge ------------------------------------------------------------------------


def _discharge(c, url, day, **extra):  # type: ignore[no-untyped-def]
    return _post(c, url, {"discharged_on": str(day), "instructions": "Synthetic instructions",
                          "instructions_version": "placeholder-v0", "teaching_acknowledged": "YES", **extra})


def test_AT16_mother_and_each_twin_discharged_on_different_dates(w, db_session):
    a, b = (x["child"] for x in w.twins()["babies"])
    m = _discharge(w.doc, f"/pregnancy-episodes/{w.episode.id}/discharges", TODAY - timedelta(days=1))
    da = _discharge(w.doc, f"/children/{a['id']}/discharges", TODAY, follow_up_note="Synthetic newborn follow-up")
    assert m.status_code == 201 and da.status_code == 201, (m.text, da.text)
    assert m.json()["subject"] == "MOTHER" and da.json()["subject"] == "CHILD"
    # Twin B is not discharged by either.
    assert _get(w.coord, f"/children/{b['id']}").json()["discharges"] == []
    db_ = _discharge(w.doc, f"/children/{b['id']}/discharges", TODAY + timedelta(days=0))
    assert db_.status_code == 201
    mother = _get(w.coord, f"/pregnancy-episodes/{w.episode.id}/postpartum").json()
    assert [d["discharged_on"] for d in mother["discharges"]] == [str(TODAY - timedelta(days=1))]
    a_detail = _get(w.coord, f"/children/{a['id']}").json()
    assert len(a_detail["discharges"]) == 1 and a_detail["discharges"][0]["follow_up_note"] == "Synthetic newborn follow-up"


def test_AT16_only_a_clinician_records_a_discharge_and_no_metric_exists(w):
    a = w.twins()["babies"][0]["child"]
    for c in (w.nurse, w.coord, w.asha_c):
        assert _discharge(c, f"/children/{a['id']}/discharges", TODAY).status_code == 403
    # Metric-like fields are not part of the request: they are ignored, never used.
    r = _discharge(w.doc, f"/children/{a['id']}/discharges", TODAY, weight_kg=2.9, feeds_per_day=8)
    assert r.status_code == 201 and "weight_kg" not in r.json()


def test_discharge_correction_supersedes(w):
    a = w.twins()["babies"][0]["child"]
    d = _discharge(w.doc, f"/children/{a['id']}/discharges", TODAY).json()
    r = _post(w.doc, f"/discharges/{d['id']}/correct", {"expected_version": d["version"], "discharged_on": str(TODAY - timedelta(days=1)),
                                                        "teaching_acknowledged": "UNKNOWN", "correction_reason": "Date typo"})
    assert r.status_code == 201, r.text
    history = _get(w.coord, f"/children/{a['id']}").json()["discharges"]
    assert len(history) == 2 and sum(1 for h in history if h["superseded_at"] is None) == 1
    assert _post(w.doc, f"/discharges/{d['id']}/correct", {"expected_version": d["version"], "discharged_on": str(TODAY),
                                                           "correction_reason": "again"}).status_code == 409


# --- AT17: loss and message pause ----------------------------------------------------------------------


class _Msgs:
    """Queued messages about the pregnancy, the mother and each twin."""

    def __init__(self, w: _W, db) -> None:  # type: ignore[no-untyped-def]
        setup_channel(w.a.org.id)
        consent(db, w.mother.id, w.a.coordinator.id)
        birth = w.twins()
        self.a, self.b = (x["child"] for x in birth["babies"])
        appt = appointment(db, w.a, w.episode)
        self.pregnancy = self._ok(_post(w.coord, f"/appointments/{appt.id}/reminders", {}))
        self.mother = self._ok(self._contact_reminder(w, f"/pregnancy-episodes/{w.episode.id}/follow-up-contacts"))
        self.child_a = self._ok(self._contact_reminder(w, f"/children/{self.a['id']}/follow-up-contacts"))
        self.child_b = self._ok(self._contact_reminder(w, f"/children/{self.b['id']}/follow-up-contacts"))

    @staticmethod
    def _ok(r):  # type: ignore[no-untyped-def]
        assert r.status_code == 201, r.text
        body = r.json()
        return body.get("message_id") or body["id"]

    @staticmethod
    def _contact_reminder(w: _W, url: str):  # type: ignore[no-untyped-def]
        c = _post(w.coord, url, {"label": "Synthetic contact", "contact_type": "HOME_VISIT",
                                 "planned_on": str(TODAY + timedelta(days=2)), "owner_staff_user_id": str(w.asha.id)})
        assert c.status_code == 201, c.text
        return _post(w.coord, f"/follow-up-contacts/{c.json()['id']}/reminders")


def _status(db, msg_id: str) -> tuple[OutboxStatus, str | None]:  # type: ignore[no-untyped-def]
    db.expire_all()
    m = db.get(OutboxMessage, uuid.UUID(msg_id))
    return m.status, m.status_reason


def test_messages_carry_their_subject(w, db_session):
    msgs = _Msgs(w, db_session)
    kinds = {k: db_session.get(OutboxMessage, uuid.UUID(getattr(msgs, k))).subject_kind for k in ("pregnancy", "mother", "child_a", "child_b")}
    assert kinds == {"pregnancy": MessageSubject.PREGNANCY, "mother": MessageSubject.MOTHER,
                     "child_a": MessageSubject.CHILD, "child_b": MessageSubject.CHILD}


def test_AT17_one_twin_loss_pauses_only_that_twin_and_others_still_send(w, db_session):
    msgs = _Msgs(w, db_session)
    r = _post(w.asha_c, f"/children/{msgs.a['id']}/loss-reports", {"reported_kind": "NEONATAL_DEATH", "report_source": "FAMILY"})
    assert r.status_code == 201, r.text
    report = r.json()
    assert report["status"] == "REPORTED" and report["pause"]["active"] and report["pause"]["paused_count"] == 1
    # Immediately, before any confirmation:
    assert _status(db_session, msgs.child_a) == (OutboxStatus.BLOCKED, "PAUSED_AFTER_LOSS")
    for other in (msgs.child_b, msgs.mother, msgs.pregnancy):
        assert _status(db_session, other)[0] is OutboxStatus.QUEUED
    provider = FakeProvider()
    counts = outbox.run_once(app_sessions(), lambda _: provider, "w4", now=TOMORROW_11)
    assert counts == {"SUBMITTED": 3}  # sibling, mother and pregnancy messages go; twin A's never
    assert _status(db_session, msgs.child_a)[0] is OutboxStatus.BLOCKED
    # A paused message is not a failure to chase (no "call instead").
    failures = _get(w.coord, f"/facilities/{w.a.facility.id}/message-failures").json()
    assert msgs.child_a not in [f["id"] for f in failures]


def test_AT17_final_send_rechecks_the_pause_for_messages_queued_in_a_race(w, db_session):
    msgs = _Msgs(w, db_session)
    _post(w.coord, f"/children/{msgs.a['id']}/loss-reports", {"reported_kind": "NEONATAL_DEATH", "report_source": "STAFF"})
    # Simulate a message about twin A queued by a concurrent path after the
    # pause started (or a retry put back to QUEUED): the worker must block it.
    row = db_session.get(OutboxMessage, uuid.UUID(msgs.child_a))
    row.status, row.status_reason = OutboxStatus.QUEUED, "RETRYING"
    db_session.commit()
    provider = FakeProvider()
    outbox.run_once(app_sessions(), lambda _: provider, "w4", now=TOMORROW_11)
    assert _status(db_session, msgs.child_a) == (OutboxStatus.BLOCKED, "PAUSED_AFTER_LOSS")
    assert len(provider.sent) == 3  # twin B, mother, pregnancy: never twin A
    # Queueing anything new about twin A is refused; twin B is fine.
    contact = _get(w.coord, f"/children/{msgs.a['id']}").json()["contacts"][0]
    assert _post(w.coord, f"/follow-up-contacts/{contact['id']}/reminders").status_code == 409


def test_AT17_in_flight_messages_are_counted_not_hidden(w, db_session):
    msgs = _Msgs(w, db_session)
    row = db_session.get(OutboxMessage, uuid.UUID(msgs.child_a))
    row.status = OutboxStatus.SENDING  # a worker already handed it to the provider
    db_session.commit()
    report = _post(w.coord, f"/children/{msgs.a['id']}/loss-reports", {"reported_kind": "NEONATAL_DEATH", "report_source": "STAFF"}).json()
    assert report["pause"]["paused_count"] == 0 and report["pause"]["in_flight_count"] == 1


def test_AT17_repeated_report_is_one_report_and_one_pause(w, db_session):
    msgs = _Msgs(w, db_session)
    url = f"/children/{msgs.a['id']}/loss-reports"
    first = _post(w.coord, url, {"reported_kind": "NEONATAL_DEATH", "report_source": "STAFF"})
    second = _post(w.asha_c, url, {"reported_kind": "NEONATAL_DEATH", "report_source": "FAMILY"})
    assert first.status_code == 201 and second.status_code == 200
    assert first.json()["id"] == second.json()["id"]
    db_session.expire_all()
    assert len(db_session.execute(select(MessagePause).where(MessagePause.child_id == uuid.UUID(msgs.a["id"]))).scalars().all()) == 1


def test_AT17_pregnancy_loss_pauses_pregnancy_messages_but_maternal_support_continues(w, db_session):
    msgs = _Msgs(w, db_session)
    r = _post(w.coord, f"/pregnancy-episodes/{w.episode.id}/loss-reports", {"reported_kind": "UNKNOWN", "report_source": "FAMILY"})
    assert r.status_code == 201
    assert _status(db_session, msgs.pregnancy) == (OutboxStatus.BLOCKED, "PAUSED_AFTER_LOSS")
    assert _status(db_session, msgs.mother)[0] is OutboxStatus.QUEUED
    assert _status(db_session, msgs.child_b)[0] is OutboxStatus.QUEUED


def test_confirmation_is_clinician_only_and_does_not_lift_the_pause(w, db_session):
    msgs = _Msgs(w, db_session)
    report = _post(w.coord, f"/children/{msgs.a['id']}/loss-reports", {"reported_kind": "NEONATAL_DEATH", "report_source": "STAFF"}).json()
    body = {"expected_version": report["version"], "confirmed": True, "confirmed_kind": "NEONATAL_DEATH", "confirmation_source": "FACILITY_RECORD"}
    assert _post(w.nurse, f"/loss-reports/{report['id']}/confirm", body).status_code == 403
    confirmed = _post(w.doc, f"/loss-reports/{report['id']}/confirm", body)
    assert confirmed.status_code == 200 and confirmed.json()["status"] == "CONFIRMED"
    pause = confirmed.json()["pause"]
    assert pause["active"]
    # Lifting: clinician only; paused messages stay blocked (never re-queued).
    lift = {"expected_version": pause["version"], "reason": "CLINICIAN_DECISION"}
    assert _post(w.nurse, f"/message-pauses/{pause['id']}/lift", lift).status_code == 403
    lifted = _post(w.doc, f"/message-pauses/{pause['id']}/lift", lift)
    assert lifted.status_code == 200 and not lifted.json()["active"]
    assert _status(db_session, msgs.child_a)[0] is OutboxStatus.BLOCKED


def test_a_recorded_stillbirth_pauses_pregnancy_messages_and_the_live_twin_continues(w, db_session):
    setup_channel(w.a.org.id)
    consent(db_session, w.mother.id, w.a.coordinator.id)
    appt = appointment(db_session, w.a, w.episode)
    preg = _post(w.coord, f"/appointments/{appt.id}/reminders", {}).json()["id"]
    body = {"occurred_on": str(TODAY), "date_precision": "EXACT", "place": "THIS_FACILITY", "source": "FACILITY_RECORD",
            "babies": [{"outcome": "LIVE_BIRTH", "full_name": "Synthetic Live Twin"}, {"outcome": "STILLBIRTH"}]}
    birth = _post(w.nurse, f"/pregnancy-episodes/{w.episode.id}/birth", body).json()
    assert [b["outcome"] for b in birth["babies"]] == ["LIVE_BIRTH", "STILLBIRTH"] and birth["babies"][1]["child"] is None
    assert _status(db_session, preg) == (OutboxStatus.BLOCKED, "PAUSED_AFTER_LOSS")
    live = birth["babies"][0]["child"]
    c = _post(w.coord, f"/children/{live['id']}/follow-up-contacts", {"label": "Synthetic", "contact_type": "PHONE",
              "planned_on": str(TODAY + timedelta(days=1)), "owner_staff_user_id": str(w.asha.id)}).json()
    assert _post(w.coord, f"/follow-up-contacts/{c['id']}/reminders").status_code == 201


def test_loss_audit_has_no_names_or_narrative(w, db_session):
    a = w.twins()["babies"][0]["child"]
    _post(w.coord, f"/children/{a['id']}/loss-reports", {"reported_kind": "NEONATAL_DEATH", "report_source": "FAMILY"})
    (event,) = _events(db_session, "loss.report")
    assert "Synthetic" not in str(event.metadata_json) and event.organization_id == w.a.org.id


# --- AT18: transfer and readmission ------------------------------------------------------------------


def _open_task(db, episode_id=None, child_id=None, facility_id=None, owner=None, status=TaskStatus.ASSIGNED):  # type: ignore[no-untyped-def]
    due = datetime(2026, 12, 1, 9, tzinfo=timezone.utc)
    t = CareTask(episode_id=episode_id, child_id=child_id, facility_id=facility_id, kind=TaskKind.CONTACT, status=status,
                 owner_staff_user_id=owner, due_at=due)
    db.add(t)
    db.commit()
    return t


def _transfer(w: _W, url: str, owner: StaffUser, to=None):  # type: ignore[no-untyped-def]
    return _post(w.coord, url, {"to_facility_id": str((to or w.a2).id), "receiving_owner_staff_user_id": str(owner.id),
                                "moved_on": str(TODAY), "moved_on_source": "STAFF_OBSERVED", "handover_note": "Called A2"})


def test_AT18_transfer_needs_acceptance_and_then_moves_open_work_only(w, db_session):
    open_t = _open_task(db_session, episode_id=w.episode.id, facility_id=w.a.facility.id, owner=w.a.coordinator.id)
    new_t = _open_task(db_session, episode_id=w.episode.id, facility_id=w.a.facility.id, owner=None, status=TaskStatus.NEW)
    closed = CareTask(episode_id=w.episode.id, facility_id=w.a.facility.id, kind=TaskKind.CONTACT, status=TaskStatus.COMPLETED,
                      owner_staff_user_id=w.a.coordinator.id, outcome="DONE", closure_reason="DONE_AS_PLANNED",
                      closed_at=datetime.now(timezone.utc))
    db_session.add(closed)
    db_session.commit()
    r = _transfer(w, f"/pregnancy-episodes/{w.episode.id}/transfers", w.a2_nurse)
    assert r.status_code == 201, r.text
    t = r.json()
    assert t["status"] == "REQUESTED" and t["open_task_count"] == 2
    # Pending: the sender keeps the record; the receiver sees only the request.
    assert _get(w.coord, f"/pregnancy-episodes/{w.episode.id}/postpartum").status_code == 200
    nurse2 = _client(w.a2_nurse.username)
    assert _get(nurse2, f"/pregnancy-episodes/{w.episode.id}/postpartum").status_code == 404
    incoming = _get(nurse2, "/transfers/incoming").json()
    assert [i["id"] for i in incoming] == [t["id"]] and incoming[0]["subject_name"] == "Synthetic Birth Mother"
    # An ASHA at A2 who is not the named owner cannot accept.
    assert _post(_client(w.a2_asha.username), f"/transfers/{t['id']}/accept", {"expected_version": t["version"]}).status_code == 403
    accepted = _post(nurse2, f"/transfers/{t['id']}/accept", {"expected_version": t["version"]})
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["status"] == "ACCEPTED" and accepted.json()["moved_task_count"] == 2
    db_session.expire_all()
    for task in (db_session.get(CareTask, open_t.id), db_session.get(CareTask, new_t.id)):
        assert task.facility_id == w.a2.id and task.owner_staff_user_id == w.a2_nurse.id
        assert task.status is TaskStatus.ASSIGNED
        assert task.due_at == datetime(2026, 12, 1, 9, tzinfo=timezone.utc)  # original dates preserved
    old = db_session.get(CareTask, closed.id)
    assert old.facility_id == w.a.facility.id and old.status is TaskStatus.COMPLETED  # history untouched
    assert db_session.get(PregnancyEpisode, w.episode.id).facility_id == w.a2.id
    # Access follows the record; accepting again is a no-op.
    assert _get(nurse2, f"/pregnancy-episodes/{w.episode.id}/postpartum").status_code == 200
    assert _get(w.coord, f"/pregnancy-episodes/{w.episode.id}/postpartum").status_code == 404
    again = _post(nurse2, f"/transfers/{t['id']}/accept", {"expected_version": t["version"]})
    assert again.status_code == 200 and again.json()["moved_task_count"] == 2


def test_AT18_mother_and_child_transfer_separately(w, db_session):
    a = w.twins()["babies"][0]["child"]
    t = _transfer(w, f"/children/{a['id']}/transfers", w.a2_nurse).json()
    _post(_client(w.a2_nurse.username), f"/transfers/{t['id']}/accept", {"expected_version": t["version"]})
    db_session.expire_all()
    assert db_session.get(Child, uuid.UUID(a["id"])).facility_id == w.a2.id
    assert db_session.get(PregnancyEpisode, w.episode.id).facility_id == w.a.facility.id
    # The sibling stays, and the mother's page no longer lists the moved twin.
    kids = _get(w.coord, f"/pregnancy-episodes/{w.episode.id}/postpartum").json()["children"]
    assert a["id"] not in [k["id"] for k in kids] and len(kids) == 1


def test_AT18_transfer_rules(w, db_session):
    url = f"/pregnancy-episodes/{w.episode.id}/transfers"
    assert _transfer(w, url, w.b.nurse, to=w.b.facility).status_code == 422  # another organisation
    assert _transfer(w, url, w.a.nurse).status_code == 422  # owner does not work at the destination
    disabled = make_staff(db_session, f"dis{uuid.uuid4().hex[:5]}")
    make_membership(db_session, disabled, w.a2, StaffRole.NURSE)
    disabled.active = False
    db_session.commit()
    assert _transfer(w, url, disabled).status_code == 422
    assert _post(w.asha_c, url, {"to_facility_id": str(w.a2.id), "receiving_owner_staff_user_id": str(w.a2_nurse.id)}).status_code == 403
    first = _transfer(w, url, w.a2_nurse)
    assert first.status_code == 201 and _transfer(w, url, w.a2_nurse).status_code == 409  # one pending at a time
    t = first.json()
    declined = _post(_client(w.a2_nurse.username), f"/transfers/{t['id']}/decline", {"expected_version": t["version"], "decline_reason": "NO_CAPACITY"})
    assert declined.json()["status"] == "DECLINED"
    db_session.expire_all()
    assert db_session.get(PregnancyEpisode, w.episode.id).facility_id == w.a.facility.id  # nothing moved


def test_AT18_readmission_keeps_earlier_discharge_and_is_clinician_only(w):
    a = w.twins()["babies"][0]["child"]
    _discharge(w.doc, f"/children/{a['id']}/discharges", TODAY - timedelta(days=1))
    body = {"kind": "READMISSION", "admitted_on": str(TODAY), "date_precision": "EXACT", "care_facility_name": "Synthetic District Hospital",
            "source": "OTHER_RECORD"}
    assert _post(w.nurse, f"/children/{a['id']}/readmissions", body).status_code == 403
    assert _post(w.doc, f"/children/{a['id']}/readmissions", body).status_code == 201
    detail = _get(w.coord, f"/children/{a['id']}").json()
    assert len(detail["discharges"]) == 1 and detail["discharges"][0]["discharged_on"] == str(TODAY - timedelta(days=1))
    assert len(detail["readmissions"]) == 1


# --- F024: postnatal and newborn follow-up ---------------------------------------------------------


def _contact(w: _W, url: str, **extra):  # type: ignore[no-untyped-def]
    return _post(w.coord, url, {"label": "Synthetic contact", "contact_type": "HOME_VISIT", "planned_on": str(TODAY),
                                "owner_staff_user_id": str(w.asha.id), "backup_staff_user_id": str(w.a.nurse.id), **extra})


def test_missed_maternal_contact_while_newborn_contact_completes(w, db_session):
    a = w.twins()["babies"][0]["child"]
    m = _contact(w, f"/pregnancy-episodes/{w.episode.id}/follow-up-contacts").json()
    c = _contact(w, f"/children/{a['id']}/follow-up-contacts").json()
    missed = _post(w.asha_c, f"/follow-up-contacts/{m['id']}/missed", {"expected_version": m["version"]})
    assert missed.status_code == 200 and missed.json()["status"] == "MISSED" and missed.json()["follow_up_task_id"]
    again = _post(w.asha_c, f"/follow-up-contacts/{m['id']}/missed", {"expected_version": m["version"]})
    assert again.json()["follow_up_task_id"] == missed.json()["follow_up_task_id"]  # one task only
    done = _post(w.asha_c, f"/follow-up-contacts/{c['id']}/complete",
                 {"expected_version": c["version"], "completed_on": str(TODAY), "completion_source": "IN_PERSON"})
    assert done.status_code == 200 and done.json()["status"] == "COMPLETED"
    db_session.expire_all()
    task = db_session.get(CareTask, uuid.UUID(missed.json()["follow_up_task_id"]))
    assert task.episode_id == w.episode.id and task.child_id is None and task.owner_staff_user_id == w.asha.id
    assert task.backup_staff_user_id == w.a.nurse.id
    # The task is reassignable with the existing worklist action, and shows on /tasks.
    tasks = _get(w.nurse, "/tasks").json()
    assert any(t["id"] == str(task.id) and t["subject_name"] == "Synthetic Birth Mother" for t in tasks)


def test_child_tasks_show_the_child_as_their_subject(w, db_session):
    a = w.twins()["babies"][0]["child"]
    c = _contact(w, f"/children/{a['id']}/follow-up-contacts").json()
    _post(w.asha_c, f"/follow-up-contacts/{c['id']}/missed", {"expected_version": c["version"]})
    (task,) = [t for t in _get(w.asha_c, "/tasks", mine=True).json() if t["child_id"] == a["id"]]
    assert task["episode_id"] is None and task["subject_name"] == "Synthetic Baby A" and task["kind"] == "MISSED_CONTACT"


def test_contacts_are_idempotent_and_owners_must_work_here(w, db_session):
    url = f"/pregnancy-episodes/{w.episode.id}/follow-up-contacts"
    body = {"label": "Synthetic contact", "contact_type": "PHONE", "planned_on": str(TODAY), "owner_staff_user_id": str(w.asha.id)}
    first = _post(w.coord, url, body, **{"Idempotency-Key": "contact-1"})
    second = _post(w.coord, url, body, **{"Idempotency-Key": "contact-1"})
    assert first.status_code == 201 and second.status_code == 200 and first.json()["id"] == second.json()["id"]
    assert _post(w.coord, url, {**body, "owner_staff_user_id": str(w.b.nurse.id)}).status_code == 422
    disabled = make_staff(db_session, f"dis{uuid.uuid4().hex[:5]}")
    make_membership(db_session, disabled, w.a.facility, StaffRole.ASHA)
    disabled.active = False
    db_session.commit()
    assert _post(w.coord, url, {**body, "owner_staff_user_id": str(disabled.id)}).status_code == 422
    assert _post(_client(w.b.coordinator.username), url, body).status_code == 404


# --- F025 / W4-B3: private concerns and family-planning notes --------------------------------------


def test_private_concern_reaches_only_authorised_staff(w, db_session):
    url = f"/pregnancy-episodes/{w.episode.id}/concerns"
    secret = "Synthetic private worry text"
    to_asha = _post(w.asha_c, url, {"category": "SAFETY", "text": secret, "safe_contact": "IN_PERSON_ONLY",
                                     "owner_staff_user_id": str(w.asha.id)})
    assert to_asha.status_code == 422  # an ASHA cannot be the routed owner
    r = _post(w.asha_c, url, {"category": "SAFETY", "text": secret, "safe_contact": "IN_PERSON_ONLY",
                              "owner_staff_user_id": str(w.a.coordinator.id)})
    assert r.status_code == 201, r.text
    asha_view = _get(w.asha_c, url).json()
    assert asha_view["concerns"] == [] and asha_view["hidden_count"] == 1 and secret not in str(asha_view)
    coord_view = _get(w.coord, url).json()
    assert coord_view["concerns"][0]["text"] == secret
    assert [c["id"] for c in _get(w.coord, "/concerns/mine").json()] == [r.json()["id"]]
    closed = _post(w.coord, f"/concerns/{r.json()['id']}/close", {"expected_version": 1, "outcome": "CALLED_BACK"})
    assert closed.status_code == 200
    for action in ("concern.record", "concern.list", "concern.close"):
        for e in _events(db_session, action):
            assert secret not in str(e.metadata_json) and "SAFETY" not in str(e.metadata_json)


def test_family_planning_notes_are_for_clinical_care_roles(w):
    url = f"/pregnancy-episodes/{w.episode.id}/family-planning-notes"
    assert _post(w.asha_c, url, {"note": "Synthetic"}).status_code == 403
    assert _post(w.coord, url, {"note": "Synthetic"}).status_code == 403
    assert _post(w.nurse, url, {"note": "Synthetic note", "discussed_on": str(TODAY)}).status_code == 201
    assert [n["note"] for n in _get(w.doc, url).json()] == ["Synthetic note"]
    assert _get(w.asha_c, url).status_code == 403

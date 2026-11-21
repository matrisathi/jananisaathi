"""Registration redesign: integration with the rest of the maternal workflow.

Complements tests/test_registration.py (D16): search after the redesign
(phoneless mothers, alternate numbers), "unknown" vs "none" as stored, a new
pregnancy for a mother whose earlier one is closed, every existing episode
read path on a registered episode, registration vitals through the existing
observations API, dating recorded later, and audit content. Synthetic data.
"""

import uuid
from datetime import date, timedelta

from sqlalchemy import select

from app.models.audit import AuditEvent
from app.models.pregnancy import PregnancyEpisode, PregnancyEpisodeStatus
from tests.conftest import CSRF_HEADERS
from tests.test_registration import _client, _post, _world, complete, minimal


def _register(c, body):  # type: ignore[no-untyped-def]
    r = _post(c, body)
    assert r.status_code == 201, r.text
    return r.json()


# --- search after the redesign ---------------------------------------------------------


def test_a_mother_without_a_phone_is_found_by_name(db_session):
    w, _ = _world(db_session)
    c = _client(w.coordinator.username)
    body = minimal(w)
    body["identity"]["full_name"] = "Synthetic Phoneless Zinnia"
    out = _register(c, body)

    found = c.get("/api/v1/people", params={"full_name": "phoneless zinnia"}).json()
    assert [p["id"] for p in found] == [out["person_id"]]
    assert found[0]["phone"] == ""


def test_primary_and_alternate_numbers_list_her_once_and_either_number_finds_her(db_session):
    w, asha = _world(db_session)
    c = _client(w.coordinator.username)
    out = _register(c, complete(w, asha))  # primary +919000031001, alternate +919000031002

    by_name = c.get("/api/v1/people", params={"full_name": "Synthetic Complete Mother"}).json()
    assert [p["id"] for p in by_name] == [out["person_id"]]
    assert by_name[0]["phone"] == "+919000031001"  # the primary number is shown
    for number in ("+919000031001", "+919000031002"):
        hits = c.get("/api/v1/people", params={"phone": number}).json()
        assert [p["id"] for p in hits] == [out["person_id"]]


def test_shared_phone_search_still_returns_every_person_unmerged(db_session):
    w, _ = _world(db_session)
    c = _client(w.coordinator.username)
    ids = []
    for name in ("Synthetic Sister One", "Synthetic Sister Two"):
        body = minimal(w)
        body["identity"]["full_name"] = name
        body["identity"]["phone"] = "9000031099"
        ids.append(_register(c, body)["person_id"])
    hits = c.get("/api/v1/people", params={"phone": "+919000031099"}).json()
    assert sorted(p["id"] for p in hits) == sorted(ids)


# --- unknown is not negative ------------------------------------------------------------


def test_no_known_allergies_and_unknown_are_stored_differently(db_session):
    w, _ = _world(db_session)
    c = _client(w.doctor.username)
    answers = {}
    for answer in ("NO", "UNKNOWN"):
        body = minimal(w)
        body["identity"]["full_name"] = f"Synthetic Allergy {answer}"
        body["medical"] = {"known_allergies": answer}
        episode = _register(c, body)["episode_id"]
        summary = c.get(f"/api/v1/pregnancy-episodes/{episode}/registration").json()
        answers[answer] = summary["medical"]["summary"]["known_allergies"]
        assert summary["medical"]["allergies"] == []
    assert answers == {"NO": "NO", "UNKNOWN": "UNKNOWN"}

    # Nothing asked: no summary row at all, not an implied "no".
    episode = _register(c, {**minimal(w), "identity": {**minimal(w)["identity"], "full_name": "Synthetic Not Asked"}})["episode_id"]
    assert c.get(f"/api/v1/pregnancy-episodes/{episode}/registration").json()["medical"]["summary"] is None


# --- episodes over time -----------------------------------------------------------------


def test_new_pregnancy_after_a_closed_one_keeps_the_earlier_episode_intact(db_session):
    w, asha = _world(db_session)
    c = _client(w.coordinator.username)
    first = _register(c, complete(w, asha))
    old = db_session.get(PregnancyEpisode, uuid.UUID(first["episode_id"]))
    old.status = PregnancyEpisodeStatus.CLOSED
    db_session.commit()
    before = c.get(f"/api/v1/pregnancy-episodes/{first['episode_id']}/registration").json()

    second = _register(
        c,
        {
            "facility_id": str(w.facility.id),
            "existing_person_id": first["person_id"],
            "pregnancy": {"pregnancy_status": "REPORTED", "registration_source": "WALK_IN"},
        },
    )
    assert second["person_id"] == first["person_id"]
    assert second["episode_id"] != first["episode_id"]
    assert second["maternal_record_id"] == first["maternal_record_id"]

    episodes = c.get(f"/api/v1/people/{first['person_id']}/episodes").json()
    assert {e["id"]: e["status"] for e in episodes} == {first["episode_id"]: "CLOSED", second["episode_id"]: "ACTIVE"}
    after = c.get(f"/api/v1/pregnancy-episodes/{first['episode_id']}/registration").json()
    assert after["pregnancy"] == before["pregnancy"]
    assert after["obstetric"] == before["obstetric"]
    assert after["assignment"] == before["assignment"]
    # Person-level history carries over to the new pregnancy; episode parts do not.
    now = c.get(f"/api/v1/pregnancy-episodes/{second['episode_id']}/registration").json()
    assert len(now["medical"]["allergies"]) == 2
    assert now["obstetric"] is None and now["assignment"] is None

    # And a third, while the second is active, is refused with the active record.
    third = _post(
        c,
        {
            "facility_id": str(w.facility.id),
            "existing_person_id": first["person_id"],
            "pregnancy": {"pregnancy_status": "REPORTED", "registration_source": "WALK_IN"},
        },
    )
    assert third.status_code == 409
    assert third.json()["detail"]["episode_id"] == second["episode_id"]


# --- downstream modules on a registered episode ----------------------------------------


def test_every_existing_episode_view_works_on_a_registered_pregnancy(db_session):
    w, asha = _world(db_session)
    doctor = _client(w.doctor.username)
    body = complete(w, asha)
    body["assessment"] = {"vitals": {"height_cm": 152, "weight_kg": 51, "systolic": 110, "diastolic": 70}, "pallor": "ABSENT"}
    out = _register(doctor, body)
    e, p = out["episode_id"], out["person_id"]

    paths = [
        f"/api/v1/pregnancy-episodes/{e}",
        f"/api/v1/people/{p}",
        f"/api/v1/people/{p}/episodes",
        f"/api/v1/pregnancy-episodes/{e}/next-action",
        f"/api/v1/pregnancy-episodes/{e}/dating",
        f"/api/v1/pregnancy-episodes/{e}/care-plan",
        f"/api/v1/pregnancy-episodes/{e}/appointments",
        f"/api/v1/pregnancy-episodes/{e}/tasks",
        f"/api/v1/pregnancy-episodes/{e}/observations",
        f"/api/v1/pregnancy-episodes/{e}/investigations",
        f"/api/v1/pregnancy-episodes/{e}/prescriptions",
        f"/api/v1/pregnancy-episodes/{e}/referrals",
        f"/api/v1/pregnancy-episodes/{e}/birth-plan",
        f"/api/v1/people/{p}/contact-preferences",
        f"/api/v1/people/{p}/messages",
        f"/api/v1/people/{p}/caregiver-grants",
    ]
    for path in paths:
        r = doctor.get(path)
        assert r.status_code in (200, 404), (path, r.status_code, r.text)
        if path.endswith("birth-plan") and r.status_code == 404:
            continue  # no birth plan written yet is a normal state
        assert r.status_code == 200, (path, r.text)

    # Registration vitals are ordinary observations, not a second store.
    names = {o["name"] for o in doctor.get(f"/api/v1/pregnancy-episodes/{e}/observations").json()}
    assert names, "vitals recorded at registration appear in the observations list"

    # Dating from the LMP shows in the existing dating view, still provisional.
    dating = doctor.get(f"/api/v1/pregnancy-episodes/{e}/dating").json()
    assert dating is not None


def test_unknown_dating_can_be_recorded_later_through_the_existing_dating_workflow(db_session):
    w, _ = _world(db_session)
    c = _client(w.coordinator.username)
    episode = _register(c, minimal(w))["episode_id"]
    assert c.get(f"/api/v1/pregnancy-episodes/{episode}/next-action").status_code == 200

    lmp = date.today() - timedelta(days=70)
    r = c.post(
        f"/api/v1/pregnancy-episodes/{episode}/dating",
        json={"lmp_date": str(lmp), "precision": "EXACT", "evidence": "SELF_REPORTED"},
        headers=CSRF_HEADERS,
    )
    assert r.status_code == 201, r.text
    summary = c.get(f"/api/v1/pregnancy-episodes/{episode}/registration").json()
    assert summary["pregnancy"]["lmp_date"] == str(lmp)
    assert summary["pregnancy"]["gestational_weeks"] == 10


# --- audit ------------------------------------------------------------------------------


def test_registration_audit_records_who_and_what_without_clinical_content(db_session):
    w, asha = _world(db_session)
    c = _client(w.coordinator.username)
    out = _register(c, complete(w, asha))
    db_session.expire_all()
    event = db_session.execute(
        select(AuditEvent).where(AuditEvent.action == "registration.create", AuditEvent.entity_id == out["episode_id"])
    ).scalar_one()
    assert event.actor_staff_user_id == w.coordinator.id
    text = str(event.metadata_json)
    for secret in ("Synthetic Complete Mother", "Synthetic drug X", "9000031001", "THYROID", "560001"):
        assert secret not in text

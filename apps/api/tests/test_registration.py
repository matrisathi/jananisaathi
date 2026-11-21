"""Structured maternal registration (redesign): POST /registrations, the
summary read, completing pending parts later, drafts, and role rules.
Synthetic data only."""

import uuid
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import app
from app.models.dating import EpisodeDating
from app.models.pregnancy import PregnancyEpisode
from app.models.registration import RiskStatusEntry
from app.models.staff import StaffRole
from tests.conftest import CSRF_HEADERS
from tests.factories import make_membership, make_mother, make_staff, make_world

PASSWORD = "synthetic-password-123"
TODAY = date.today()


def _client(username: str) -> TestClient:
    c = TestClient(app)
    r = c.post("/api/v1/auth/login", json={"username": username, "password": PASSWORD}, headers=CSRF_HEADERS)
    assert r.status_code == 200, r.text
    return c


def _world(db):  # type: ignore[no-untyped-def]
    w = make_world(db, f"rg{uuid.uuid4().hex[:4]}")
    asha = make_staff(db, f"asha_{uuid.uuid4().hex[:5]}", full_name="Synthetic ASHA")
    make_membership(db, asha, w.facility, StaffRole.ASHA)
    return w, asha


def minimal(w) -> dict:  # type: ignore[no-untyped-def]
    return {
        "facility_id": str(w.facility.id),
        "identity": {"full_name": "  Synthetic Minimal Mother  ", "age_precision": "UNKNOWN"},
        "pregnancy": {"pregnancy_status": "REPORTED", "registration_source": "WALK_IN"},
    }


def complete(w, asha) -> dict:  # type: ignore[no-untyped-def]
    lmp = TODAY - timedelta(days=12 * 7 + 3)
    return {
        "facility_id": str(w.facility.id),
        "identity": {
            "full_name": "Synthetic Complete Mother",
            "age_precision": "APPROXIMATE_AGE",
            "reported_age_years": 26,
            "phone": "+91 90000 31001",
            "alternate_phone": "9000031002",
            "preferred_language": "kn",
            "address_line": "House 4, Synthetic Lane",
            "state": "Karnataka",
            "district": "Synthetic District",
            "block": "Synthetic Taluk",
            "village": "Synthetic Village",
            "pin_code": "560001",
            "emergency_contact_name": "Synthetic Husband",
            "emergency_contact_relationship": "Husband",
            "emergency_contact_phone": "9000031003",
            "rch_mcts_id": "RCH-SYN-0001",
            "abha_id": "12-3456-7890-1234",
            "mcp_card": "YES",
        },
        "pregnancy": {
            "pregnancy_status": "CONFIRMED",
            "confirmation_date": str(TODAY - timedelta(days=20)),
            "confirmation_source": "URINE_TEST",
            "lmp_date": str(lmp),
            "pregnancy_type": "SINGLETON",
            "previously_registered": "NO",
            "registration_source": "ASHA_REFERRAL",
        },
        "obstetric": {
            "gravida": 3, "para": 1, "living_children": 1, "abortions": 1,
            "complications": ["GESTATIONAL_DIABETES", "OTHER"], "complications_other": "Synthetic note",
            "previous_csection": "YES", "csection_count": 1, "last_csection_year": 2022,
        },
        "previous_pregnancies": [
            {"pregnancy_year": 2022, "outcome": "LIVE_BIRTH", "delivery_type": "CAESAREAN", "delivery_place": "GOVERNMENT_FACILITY", "weeks_at_delivery": 38},
            {"pregnancy_year": 2020, "outcome": "MISCARRIAGE"},
        ],
        "medical": {
            "conditions": [
                {"condition": "THYROID", "answer": "YES", "year_diagnosed": 2021, "treatment_status": "ONGOING"},
                {"condition": "DIABETES", "answer": "NO"},
                {"condition": "HEART_DISEASE", "answer": "UNKNOWN"},
            ],
            "previous_surgery": "NO",
            "previous_transfusion": "UNKNOWN",
            "medications": [
                {"medicine_name": "Synthetic medicine A", "dosage": "1 tablet", "frequency": "Daily"},
                {"medicine_name": "Synthetic medicine B"},
            ],
            "known_allergies": "YES",
            "allergies": [
                {"allergy_type": "MEDICATION", "allergen": "Synthetic drug X", "reaction": "Rash", "severity": "MILD"},
                {"allergy_type": "FOOD", "allergen": "Synthetic food Y"},
            ],
            "family_history": "YES",
            "family": [{"condition": "HYPERTENSION", "relationship": "Mother"}],
        },
        "assignment": {
            "coordinator_staff_user_id": str(w.coordinator.id),
            "doctor_staff_user_id": str(w.doctor.id),
            "nurse_staff_user_id": str(w.nurse.id),
            "asha_staff_user_id": str(asha.id),
            "anganwadi_worker_name": "Synthetic AWW",
            "preferred_delivery_facility": "Synthetic District Hospital",
        },
    }


def _post(c: TestClient, body: dict, **headers: str):  # type: ignore[no-untyped-def]
    return c.post("/api/v1/registrations", json=body, headers={**CSRF_HEADERS, **headers})


def _codes(out: dict) -> set[str]:
    return {p["code"] for p in out["pending"]}


# --- scenarios 1-7 ----------------------------------------------------------------------


def test_complete_registration_persists_every_part_and_shows_it_back(db_session):
    w, asha = _world(db_session)
    c = _client(w.coordinator.username)
    r = _post(c, complete(w, asha))
    assert r.status_code == 201, r.text
    out = r.json()
    assert out["maternal_record_id"].startswith("MS-") and out["episode_status"] == "ACTIVE"
    s = c.get(f"/api/v1/pregnancy-episodes/{out['episode_id']}/registration").json()
    ident = s["identity"]
    assert ident["district"] == "Synthetic District" and ident["pin_code"] == "560001" and ident["mcp_card"] == "YES"
    assert [p["label"] for p in ident["phones"]] == ["PRIMARY", "ALTERNATE"]
    assert ident["phones"][0]["value"] == "+919000031001"
    preg = s["pregnancy"]
    lmp = date.fromisoformat(complete(w, asha)["pregnancy"]["lmp_date"])
    assert preg["edd"] == str(lmp + timedelta(days=280)) and preg["edd_basis"] == "CALCULATED_FROM_LMP"
    assert (preg["gestational_weeks"], preg["gestational_days"], preg["trimester"]) == (12, 3, 1)
    assert preg["dating_state"] == "PROVISIONAL"
    assert s["obstetric"]["gravida"] == 3 and s["obstetric"]["csection_count"] == 1
    assert len(s["previous_pregnancies"]) == 2
    assert len(s["medical"]["medications"]) == 2 and len(s["medical"]["allergies"]) == 2
    assert {c["condition"]: c["answer"] for c in s["medical"]["conditions"]} == {
        "THYROID": "YES", "DIABETES": "NO", "HEART_DISEASE": "UNKNOWN"
    }
    assert s["assignment"]["asha_name"] == "Synthetic ASHA"
    codes = _codes(s)
    assert "ASSESSMENT_PENDING" in codes and "RISK_NOT_ASSESSED" in codes and "DATING_PROVISIONAL" in codes
    assert "CARE_TEAM_INCOMPLETE" not in codes


def test_minimal_registration_needs_only_name_age_status_and_source(db_session):
    w, _ = _world(db_session)
    r = _post(_client(w.coordinator.username), minimal(w))
    assert r.status_code == 201, r.text
    codes = _codes(r.json())
    assert {"DATING_UNKNOWN", "NO_PHONE", "OBSTETRIC_NOT_ASSESSED", "ASSESSMENT_PENDING"} <= codes


def test_name_is_trimmed_and_cannot_be_blank(db_session):
    w, _ = _world(db_session)
    c = _client(w.coordinator.username)
    body = minimal(w)
    body["identity"]["full_name"] = "   "
    assert _post(c, body).status_code == 422
    out = _post(c, minimal(w)).json()
    s = c.get(f"/api/v1/pregnancy-episodes/{out['episode_id']}/registration").json()
    assert s["identity"]["full_name"] == "Synthetic Minimal Mother"


@pytest.mark.parametrize(
    "change,needle",
    [
        ({"pregnancy": {"pregnancy_status": "REPORTED"}}, "registration_source"),
        ({"pregnancy": {"registration_source": "WALK_IN"}}, "pregnancy_status"),
        ({"identity": {"full_name": "X", "age_precision": "EXACT_DOB"}}, "date of birth"),
        ({"identity": {"full_name": "X", "age_precision": "UNKNOWN", "phone": "12345"}}, "10-digit"),
        ({"identity": {"full_name": "X", "age_precision": "UNKNOWN", "pin_code": "12"}}, "PIN"),
    ],
)
def test_mandatory_and_format_rules(db_session, change, needle):
    w, _ = _world(db_session)
    body = minimal(w)
    body.update(change)
    r = _post(_client(w.coordinator.username), body)
    assert r.status_code == 422 and needle in r.text


def test_unknown_lmp_creates_no_dating_and_a_future_lmp_is_refused(db_session):
    w, _ = _world(db_session)
    c = _client(w.coordinator.username)
    out = _post(c, minimal(w)).json()
    assert db_session.execute(select(EpisodeDating).where(EpisodeDating.episode_id == uuid.UUID(out["episode_id"]))).first() is None
    body = minimal(w)
    body["pregnancy"]["lmp_date"] = str(TODAY + timedelta(days=1))
    assert _post(c, body).status_code == 422


def test_a_reported_edd_is_kept_as_reported_not_recalculated(db_session):
    w, _ = _world(db_session)
    c = _client(w.coordinator.username)
    body = minimal(w)
    body["pregnancy"]["edd"] = str(TODAY + timedelta(days=100))
    out = _post(c, body).json()
    s = c.get(f"/api/v1/pregnancy-episodes/{out['episode_id']}/registration").json()
    assert s["pregnancy"]["edd_basis"] == "REPORTED" and s["pregnancy"]["edd"] == body["pregnancy"]["edd"]
    assert s["pregnancy"]["gestational_weeks"] == (280 - 100) // 7


def test_only_a_doctor_records_a_clinical_edd(db_session):
    w, _ = _world(db_session)
    body = minimal(w)
    body["pregnancy"]["edd"] = str(TODAY + timedelta(days=100))
    body["pregnancy"]["edd_evidence"] = "SCAN_REPORT"
    assert _post(_client(w.coordinator.username), body).status_code == 403
    assert _post(_client(w.doctor.username), body).status_code == 201


# --- scenario 8, conditional rules ---------------------------------------------------------


@pytest.mark.parametrize(
    "section,data,needle",
    [
        ("obstetric", {"previous_csection": "YES"}, "C-sections"),
        ("obstetric", {"previous_csection": "NO", "csection_count": 1}, "only when"),
        ("obstetric", {"gpla_unknown": True, "gravida": 2}, "not both"),
        ("medical", {"known_allergies": "YES"}, "at least one allergy"),
        ("medical", {"known_allergies": "NO", "allergies": [{"allergy_type": "FOOD", "allergen": "Y"}]}, "only when"),
        ("medical", {"conditions": [{"condition": "OTHER", "answer": "YES"}]}, "other condition"),
        ("medical", {"medications": [{"medicine_name": ""}]}, "medicine_name"),
    ],
)
def test_conditionally_mandatory_fields(db_session, section, data, needle):
    w, _ = _world(db_session)
    body = minimal(w)
    body[section] = data
    r = _post(_client(w.coordinator.username), body)
    assert r.status_code == 422 and needle in r.text


def test_multiple_pregnancy_needs_a_fetus_count(db_session):
    w, _ = _world(db_session)
    body = minimal(w)
    body["pregnancy"]["pregnancy_type"] = "MULTIPLE"
    c = _client(w.coordinator.username)
    assert _post(c, body).status_code == 422
    body["pregnancy"]["fetus_count"] = 2
    assert _post(c, body).status_code == 201


# --- scenarios 13-14: roles ------------------------------------------------------------------


ASSESSMENT = {
    "assessed_on": str(TODAY),
    "vitals": {"height_cm": 152, "weight_kg": 51.5, "systolic": 110, "diastolic": 70, "pulse": 82},
    "pallor": "ABSENT",
    "pedal_oedema": "NOT_EXAMINED",
    "labs": [
        {"test": "HAEMOGLOBIN", "status": "PENDING"},
        {"test": "HIV", "status": "COMPLETED", "result_text": "Synthetic result", "test_date": str(TODAY)},
        {"test": "BLOOD_GROUP", "status": "COMPLETED", "result_text": "B"},
    ],
    "ultrasound_done": "NO",
    "referral_required": "NO",
}


def test_a_coordinator_cannot_send_clinical_or_lifestyle_information(db_session):
    w, _ = _world(db_session)
    c = _client(w.coordinator.username)
    body = minimal(w)
    body["assessment"] = ASSESSMENT
    assert _post(c, body).status_code == 403
    body = minimal(w)
    body["lifestyle"] = {"tobacco_exposure": "NO"}
    assert _post(c, body).status_code == 403


def test_a_nurse_records_the_assessment_but_only_a_doctor_sets_risk(db_session):
    w, _ = _world(db_session)
    nurse = _client(w.nurse.username)
    body = minimal(w)
    body["assessment"] = {**ASSESSMENT, "risk_status": "HIGH_RISK"}
    assert _post(nurse, body).status_code == 403
    body["assessment"] = ASSESSMENT
    r = _post(nurse, body)
    assert r.status_code == 201, r.text
    s = nurse.get(f"/api/v1/pregnancy-episodes/{r.json()['episode_id']}/registration").json()
    assert {v["name"]: v["value"] for v in s["vitals"]}["Blood pressure"] == "110/70"
    assert "ASSESSMENT_PENDING" not in _codes(s) and "TESTS_PENDING" in _codes(s)
    assert s["can_record_assessment"] and not s["can_set_risk"]


def test_sensitive_results_and_lifestyle_are_withheld_from_non_clinical_roles(db_session):
    w, _ = _world(db_session)
    body = minimal(w)
    body["assessment"] = ASSESSMENT
    body["lifestyle"] = {"tobacco_exposure": "NO", "wellbeing_concern": "YES", "wellbeing_note": "Synthetic note"}
    episode_id = _post(_client(w.doctor.username), body).json()["episode_id"]
    coord = _client(w.coordinator.username).get(f"/api/v1/pregnancy-episodes/{episode_id}/registration").json()
    hiv = next(t for t in coord["labs"] if t["test"] == "HIV")
    assert hiv["withheld"] and hiv["result_text"] is None
    assert next(t for t in coord["labs"] if t["test"] == "BLOOD_GROUP")["result_text"] == "B"
    assert coord["lifestyle"] is None and coord["lifestyle_withheld"] is True
    doc = _client(w.doctor.username).get(f"/api/v1/pregnancy-episodes/{episode_id}/registration").json()
    assert next(t for t in doc["labs"] if t["test"] == "HIV")["result_text"] == "Synthetic result"
    assert doc["lifestyle"]["wellbeing_note"] == "Synthetic note"


def test_pending_parts_are_completed_later_by_clinical_staff(db_session):
    w, _ = _world(db_session)
    episode_id = _post(_client(w.coordinator.username), minimal(w)).json()["episode_id"]
    coord = _client(w.coordinator.username)
    assert coord.put(f"/api/v1/pregnancy-episodes/{episode_id}/initial-assessment", json=ASSESSMENT, headers=CSRF_HEADERS).status_code == 403
    nurse = _client(w.nurse.username)
    s = nurse.put(f"/api/v1/pregnancy-episodes/{episode_id}/initial-assessment", json=ASSESSMENT, headers=CSRF_HEADERS).json()
    hb = next(t for t in s["labs"] if t["test"] == "HAEMOGLOBIN")
    done = nurse.post(
        f"/api/v1/lab-tests/{hb['id']}/update",
        json={"expected_version": hb["version"], "status": "COMPLETED", "result_text": "11.2", "unit": "g/dL", "verify": True},
        headers=CSRF_HEADERS,
    )
    assert done.status_code == 200 and done.json()["verified_by_name"] == "Synthetic Nurse"
    # A second assessment save without the version is a conflict.
    again = nurse.put(f"/api/v1/pregnancy-episodes/{episode_id}/initial-assessment", json={"pallor": "PRESENT"}, headers=CSRF_HEADERS)
    assert again.status_code == 409
    assert coord.post(f"/api/v1/pregnancy-episodes/{episode_id}/risk-status", json={"status": "LOW_RISK"}, headers=CSRF_HEADERS).status_code == 403
    doc = _client(w.doctor.username)
    doc.post(f"/api/v1/pregnancy-episodes/{episode_id}/risk-status", json={"status": "FURTHER_EVALUATION", "note": "Synthetic"}, headers=CSRF_HEADERS)
    s = doc.post(f"/api/v1/pregnancy-episodes/{episode_id}/risk-status", json={"status": "LOW_RISK"}, headers=CSRF_HEADERS).json()
    assert s["risk"]["status"] == "LOW_RISK" and s["risk"]["recorded_by_name"] == "Synthetic Doctor"
    assert [r["status"] for r in s["risk_history"]] == ["LOW_RISK", "FURTHER_EVALUATION"]
    assert db_session.execute(select(RiskStatusEntry)).scalars().all().__len__() == 2


def test_care_team_members_must_work_here_in_a_fitting_role(db_session):
    w, _ = _world(db_session)
    body = minimal(w)
    body["assignment"] = {"doctor_staff_user_id": str(w.nurse.id)}
    assert _post(_client(w.coordinator.username), body).status_code == 422
    other = make_world(db_session, f"ox{uuid.uuid4().hex[:4]}")
    body["assignment"] = {"doctor_staff_user_id": str(other.doctor.id)}
    assert _post(_client(w.coordinator.username), body).status_code == 422


# --- scenario 15: no duplicate pregnancy; phones never merge people -------------------------


def test_an_existing_mother_with_an_active_pregnancy_gets_no_second_one(db_session):
    w, _ = _world(db_session)
    person, episode = make_mother(db_session, w, "Synthetic Existing Mother", "+919000031099")
    body = {k: v for k, v in minimal(w).items() if k != "identity"}
    body["existing_person_id"] = str(person.id)
    r = _post(_client(w.coordinator.username), body)
    assert r.status_code == 409 and r.json()["detail"]["episode_id"] == str(episode.id)
    assert len(db_session.execute(select(PregnancyEpisode).where(PregnancyEpisode.mother_person_id == person.id)).all()) == 1


def test_two_mothers_on_one_phone_stay_two_people(db_session):
    w, _ = _world(db_session)
    c = _client(w.coordinator.username)
    first, second = minimal(w), minimal(w)
    for body, name in ((first, "Synthetic Sister A"), (second, "Synthetic Sister B")):
        body["identity"].update(full_name=name, phone="9000031050")
    a, b = _post(c, first).json(), _post(c, second).json()
    assert a["person_id"] != b["person_id"]


def test_other_facilities_cannot_register_here_or_read_it(db_session):
    w, _ = _world(db_session)
    out = _post(_client(w.coordinator.username), minimal(w)).json()
    other = make_world(db_session, f"of{uuid.uuid4().hex[:4]}")
    o = _client(other.coordinator.username)
    assert _post(o, minimal(w)).status_code == 404
    assert o.get(f"/api/v1/pregnancy-episodes/{out['episode_id']}/registration").status_code == 404


def test_a_repeated_submission_with_the_same_key_creates_one_record(db_session):
    w, _ = _world(db_session)
    c = _client(w.coordinator.username)
    key = str(uuid.uuid4())
    a = _post(c, minimal(w), **{"Idempotency-Key": key}).json()
    b = _post(c, minimal(w), **{"Idempotency-Key": key}).json()
    assert a["episode_id"] == b["episode_id"]


# --- scenario 12: drafts ------------------------------------------------------------------------


def test_drafts_are_private_resumable_and_cleared_on_completion(db_session):
    w, _ = _world(db_session)
    c = _client(w.coordinator.username)
    data = {"identity": {"full_name": "Synthetic Draft Mother"}, "step": 2}
    d = c.post(
        "/api/v1/registration-drafts",
        json={"facility_id": str(w.facility.id), "label": "Synthetic Draft Mother", "current_step": 2, "data": data},
        headers=CSRF_HEADERS,
    ).json()
    assert [x["id"] for x in c.get("/api/v1/registration-drafts", params={"facility_id": str(w.facility.id)}).json()] == [d["id"]]
    assert c.get(f"/api/v1/registration-drafts/{d['id']}").json()["data"] == data
    # Another staff member at the same facility cannot see it.
    assert _client(w.nurse.username).get(f"/api/v1/registration-drafts/{d['id']}").status_code == 404
    upd = c.put(
        f"/api/v1/registration-drafts/{d['id']}",
        json={"expected_version": d["version"], "label": "Synthetic Draft Mother", "current_step": 3, "data": {**data, "step": 3}},
        headers=CSRF_HEADERS,
    )
    assert upd.status_code == 200
    stale = c.put(
        f"/api/v1/registration-drafts/{d['id']}",
        json={"expected_version": d["version"], "label": "x", "current_step": 3, "data": {}},
        headers=CSRF_HEADERS,
    )
    assert stale.status_code == 409
    body = minimal(w)
    body["draft_id"] = d["id"]
    assert _post(c, body).status_code == 201
    assert c.get(f"/api/v1/registration-drafts/{d['id']}").status_code == 404
    assert c.get("/api/v1/registration-drafts", params={"facility_id": str(w.facility.id)}).json() == []

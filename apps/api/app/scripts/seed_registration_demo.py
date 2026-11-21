"""Registers two SYNTHETIC mothers through the real registration API, to try
the redesigned workflow (registration redesign, section 8):

- "Synthetic Kavya Rao": complete profile (identity, pregnancy, previous
  pregnancies, conditions, medications, allergies, assessment with pending
  tests, care team), registered by doctor1;
- "Synthetic Meera Naik": only the mandatory fields, registered by
  coordinator1 (shows the pending-information list).

Runs in-process against the configured database, as the dev logins. Refused
unless ENV is development or staging; in development the database must be
provably local. Needs SEED_PASSWORD (the one seed_dev used). Every name and
number is invented.

Usage: uv run python -m app.scripts.seed_registration_demo
"""

import os
import uuid
from datetime import date, timedelta

from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.startup_checks import check_entry_point_settings, is_known_non_production

# The dev logins' password: whatever SEED_PASSWORD seed_dev was run with
# (integration with the security remediation: no committed default).
PASSWORD = os.environ.get("SEED_PASSWORD", "")
CSRF = {"X-MatriSathi-Client": "web"}


def _login(client: TestClient, username: str) -> dict:
    r = client.post("/api/v1/auth/login", json={"username": username, "password": PASSWORD}, headers=CSRF)
    r.raise_for_status()
    return r.json()


def main() -> None:
    # Fail closed: only an explicit development or staging ENV, and in
    # development only a provably local database (app.core.db_target).
    if not is_known_non_production(settings.env):
        raise SystemExit("Refusing to create demo registrations: ENV must be development or staging.")
    check_entry_point_settings(settings)
    if not PASSWORD:
        raise SystemExit("Set SEED_PASSWORD to the password seed_dev was run with.")
    from app.main import app

    today = date.today()
    doctor = TestClient(app)
    me = _login(doctor, "doctor1")
    facility_id = me["memberships"][0]["facility_id"]
    staff = doctor.get(f"/api/v1/facilities/{facility_id}/workload").json()["people"]
    by_role = {p["role"]: p["staff_user_id"] for p in staff if p.get("works_here")}

    complete = {
        "facility_id": facility_id,
        "identity": {
            "full_name": "Synthetic Kavya Rao",
            "age_precision": "APPROXIMATE_AGE",
            "reported_age_years": 27,
            "phone": "+91 90000 41001",
            "alternate_phone": "9000041002",
            "preferred_language": "kn",
            "address_line": "House 12, Synthetic Temple Street",
            "state": "Karnataka",
            "district": "Synthetic District",
            "block": "Synthetic Taluk",
            "village": "Synthetic Village",
            "pin_code": "560001",
            "emergency_contact_name": "Synthetic Ravi Rao",
            "emergency_contact_relationship": "Husband",
            "emergency_contact_phone": "9000041003",
            "rch_mcts_id": "RCH-SYN-4100",
            "mcp_card": "YES",
        },
        "pregnancy": {
            "pregnancy_status": "CONFIRMED",
            "confirmation_date": str(today - timedelta(days=30)),
            "confirmation_source": "URINE_TEST",
            "lmp_date": str(today - timedelta(days=16 * 7 + 2)),
            "pregnancy_type": "SINGLETON",
            "previously_registered": "NO",
            "registration_source": "ASHA_REFERRAL",
        },
        "obstetric": {
            "gravida": 3, "para": 1, "living_children": 1, "abortions": 1,
            "complications": ["SEVERE_ANAEMIA"],
            "previous_csection": "YES", "csection_count": 1, "last_csection_year": 2023,
            "csection_notes": "Synthetic note: details on her discharge card.",
        },
        "previous_pregnancies": [
            {"pregnancy_year": 2023, "outcome": "LIVE_BIRTH", "delivery_type": "CAESAREAN",
             "delivery_place": "GOVERNMENT_FACILITY", "weeks_at_delivery": 38},
            {"pregnancy_year": 2021, "outcome": "MISCARRIAGE", "notes": "Synthetic: early pregnancy."},
        ],
        "medical": {
            "conditions": [
                {"condition": "THYROID", "answer": "YES", "year_diagnosed": 2022, "treatment_status": "ONGOING",
                 "treating_provider": "Synthetic PHC"},
                {"condition": "DIABETES", "answer": "NO"},
                {"condition": "HYPERTENSION", "answer": "NO"},
                {"condition": "HEART_DISEASE", "answer": "UNKNOWN"},
            ],
            "previous_surgery": "YES",
            "surgeries": [{"surgery_name": "Caesarean section", "surgery_year": 2023}],
            "previous_transfusion": "NO",
            "medications": [
                {"medicine_name": "Synthetic thyroid tablet", "dosage": "1 tablet", "frequency": "Once daily"},
                {"medicine_name": "Synthetic iron tablet", "frequency": "Once daily"},
            ],
            "known_allergies": "YES",
            "allergies": [{"allergy_type": "MEDICATION", "allergen": "Synthetic drug X", "reaction": "Rash", "severity": "MILD"}],
            "family_history": "YES",
            "family": [{"condition": "DIABETES", "relationship": "Mother"}],
        },
        "lifestyle": {"dietary_preference": "VEGETARIAN", "tobacco_exposure": "NO", "occupation": "Synthetic tailor",
                      "household_support": "YES"},
        "assessment": {
            "assessed_on": str(today),
            "vitals": {"height_cm": 154, "weight_kg": 52, "systolic": 112, "diastolic": 72, "pulse": 84},
            "pallor": "ABSENT",
            "pedal_oedema": "ABSENT",
            "jaundice": "NOT_EXAMINED",
            "labs": [
                {"test": "HAEMOGLOBIN", "status": "PENDING"},
                {"test": "BLOOD_GROUP", "status": "COMPLETED", "result_text": "B", "test_date": str(today)},
                {"test": "HIV", "status": "PENDING"},
                {"test": "URINE_EXAMINATION", "status": "NOT_DONE"},
            ],
            "ultrasound_done": "UNKNOWN",
            "referral_required": "NO",
        },
        "assignment": {
            "coordinator_staff_user_id": by_role.get("COORDINATOR"),
            "doctor_staff_user_id": by_role.get("DOCTOR"),
            "nurse_staff_user_id": by_role.get("NURSE") or by_role.get("ANM"),
            "asha_staff_user_id": by_role.get("ASHA"),
            "anganwadi_worker_name": "Synthetic AWW Lakshmi",
            "preferred_delivery_facility": "Synthetic District Hospital",
        },
    }
    coordinator = TestClient(app)
    _login(coordinator, "coordinator1")
    minimal = {
        "facility_id": facility_id,
        "identity": {"full_name": "Synthetic Meera Naik", "age_precision": "UNKNOWN"},
        "pregnancy": {"pregnancy_status": "REPORTED", "registration_source": "WALK_IN"},
    }
    for client, body in ((doctor, complete), (coordinator, minimal)):
        r = client.post("/api/v1/registrations", json=body, headers={**CSRF, "Idempotency-Key": str(uuid.uuid4())})
        if r.status_code != 201:
            print(f"{body['identity']['full_name']}: {r.status_code} {r.text[:200]}")
            continue
        out = r.json()
        print(f"{body['identity']['full_name']}: {out['maternal_record_id']}, {len(out['pending'])} pending item(s)")


if __name__ == "__main__":
    main()

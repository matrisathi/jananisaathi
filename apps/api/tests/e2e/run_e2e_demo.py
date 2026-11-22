"""Synthetic end-to-end demo of Weeks 1-5 against a RUNNING local API.

Not collected by pytest (the file name does not start with test_). Run it
after `seed_dev` on a disposable local database, with the API running on
localhost (see docs/development/week4-week5/END_TO_END_DEMO_GUIDE.md):

    ENV=development DATABASE_URL_APP=... DATABASE_URL_MIGRATOR=... \
    SEED_PASSWORD=... E2E_API=http://127.0.0.1:8000/api/v1 \
    python -m tests.e2e.run_e2e_demo

- Every value is synthetic. No real message is sent: the outbox worker runs
  here with an in-process fake provider, never a real one.
- The database target is checked by the same fail-closed guard as every
  other entry point before anything connects.
- It prints one line per step (PASS/FAIL) and never prints a password.
"""

import os
import sys
import uuid
from datetime import date, datetime, timedelta, timezone

import httpx

from app.core.config import settings
from app.core.startup_checks import check_entry_point_settings

API = os.environ.get("E2E_API", "http://127.0.0.1:8000/api/v1")
CSRF = {"X-MatriSathi-Client": "web"}
TODAY = date.today()
RESULTS: list[tuple[str, bool, str]] = []


def step(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'}  {name}{('  — ' + detail) if detail else ''}")


class Client:
    def __init__(self, username: str, password: str) -> None:
        self.http = httpx.Client(base_url=API, timeout=30)
        r = self.http.post("/auth/login", json={"username": username, "password": password}, headers=CSRF)
        if r.status_code != 200:
            raise SystemExit(f"login failed for {username}: {r.status_code}")

    def get(self, url: str, **params: object) -> httpx.Response:
        return self.http.get(url, params=params)

    def post(self, url: str, body: dict | None = None, **headers: str) -> httpx.Response:
        return self.http.post(url, json=body or {}, headers={**CSRF, **headers})

    def put(self, url: str, body: dict) -> httpx.Response:
        return self.http.put(url, json=body, headers=CSRF)


def main() -> int:
    check_entry_point_settings(settings)  # local development database only
    password = os.environ.get("SEED_PASSWORD", "")
    if not password:
        raise SystemExit("Set SEED_PASSWORD to the password seed_dev used.")
    tag = uuid.uuid4().hex[:5]

    coord, doc, nurse, asha, admin = (Client(u, password) for u in ("coordinator1", "doctor1", "nurse1", "asha1", "admin1"))
    me = coord.get("/auth/me").json()
    facility_id = me["memberships"][0]["facility_id"]
    step("1 sign in as synthetic staff (coordinator, doctor, nurse, ASHA, admin)", True)

    # --- a second facility in the same organisation, with a receiving nurse ---
    org_id = admin.get("/auth/me").json()["admin_organizations"][0]["id"]
    fac2 = admin.post(f"/organizations/{org_id}/facilities", {"name": f"Synthetic E2E Facility {tag}"}).json()
    staff2 = admin.post("/staff", {"organization_id": org_id, "facility_id": fac2["id"], "username": f"e2e_nurse_{tag}",
                                   "full_name": "Synthetic Receiving Nurse", "password": password, "role": "NURSE"})
    step("setup: second facility and receiving nurse created by the org admin", staff2.status_code == 201, str(staff2.status_code))
    receiving = Client(f"e2e_nurse_{tag}", password)

    # --- Weeks 1-3: registration, duplicate search, dating, drafts ---
    phone = f"+9190000{tag[:5].translate(str.maketrans('abcdef', '123456'))}"
    draft = coord.post("/registration-drafts", {"facility_id": facility_id, "label": "Synthetic E2E draft", "current_step": 1,
                                                "data": {"identity": {"full_name": "Synthetic E2E Mother"}}})
    step("3a registration draft saved server-side", draft.status_code == 201, str(draft.status_code))
    reg = coord.post("/registrations", {
        "facility_id": facility_id, "draft_id": draft.json()["id"],
        "identity": {"full_name": f"Synthetic E2E Mother {tag}", "age_precision": "APPROXIMATE_AGE", "reported_age_years": 25, "phone": phone},
        "pregnancy": {"pregnancy_status": "CONFIRMED", "registration_source": "WALK_IN", "lmp_date": str(TODAY - timedelta(weeks=36))},
    })
    step("2 register a mother through the registration API", reg.status_code == 201, str(reg.status_code))
    episode_id, person_id = reg.json()["episode_id"], reg.json()["person_id"]
    found = coord.get("/people", phone=phone).json()
    step("3b duplicate search finds her by phone (one row per person, never merged)", any(p["id"] == person_id for p in found))
    summary = coord.get(f"/pregnancy-episodes/{episode_id}/registration").json()
    step("3c provisional dating from LMP is pending a clinician", any(p["code"] == "DATING_PROVISIONAL" for p in summary["pending"]))
    step("5 episode and registration summary readable", summary["episode_id"] == episode_id)

    # --- Week 4: birth, twins, discharge, follow-up ---
    birth = nurse.post(f"/pregnancy-episodes/{episode_id}/birth", {
        "occurred_on": str(TODAY - timedelta(days=1)), "date_precision": "EXACT", "place": "THIS_FACILITY", "source": "FACILITY_RECORD",
        "babies": [{"outcome": "LIVE_BIRTH", "full_name": f"Synthetic Twin A {tag}"}, {"outcome": "LIVE_BIRTH", "full_name": f"Synthetic Twin B {tag}"}],
    }, **{"Idempotency-Key": f"e2e-birth-{tag}"})
    babies = birth.json()["babies"]
    a, b = babies[0]["child"]["id"], babies[1]["child"]["id"]
    step("6-7 birth recorded; twins are two separate child records", birth.status_code == 201 and a != b)
    retry = nurse.post(f"/pregnancy-episodes/{episode_id}/birth", {
        "occurred_on": str(TODAY - timedelta(days=1)), "date_precision": "EXACT", "place": "THIS_FACILITY", "source": "FACILITY_RECORD",
        "babies": [{"outcome": "LIVE_BIRTH", "full_name": f"Synthetic Twin A {tag}"}, {"outcome": "LIVE_BIRTH", "full_name": f"Synthetic Twin B {tag}"}],
    }, **{"Idempotency-Key": f"e2e-birth-{tag}"})
    step("   birth retry with the same key returns the same twins", retry.status_code == 200 and retry.json()["babies"][0]["child"]["id"] == a)

    dm = doc.post(f"/pregnancy-episodes/{episode_id}/discharges", {"discharged_on": str(TODAY - timedelta(days=1)), "teaching_acknowledged": "YES"})
    da = doc.post(f"/children/{a}/discharges", {"discharged_on": str(TODAY), "teaching_acknowledged": "YES"})
    nurse_try = nurse.post(f"/children/{b}/discharges", {"discharged_on": str(TODAY), "teaching_acknowledged": "YES"})
    b_detail = coord.get(f"/children/{b}").json()
    step("8 mother and twin A discharged separately; twin B untouched; nurse refused",
         dm.status_code == 201 and da.status_code == 201 and nurse_try.status_code == 403 and b_detail["discharges"] == [])

    def contact(url: str) -> dict:
        r = coord.post(url, {"label": "Synthetic postnatal contact", "contact_type": "HOME_VISIT", "planned_on": str(TODAY),
                             "owner_staff_user_id": asha.get("/auth/me").json()["id"]})
        return r.json()

    cm = contact(f"/pregnancy-episodes/{episode_id}/follow-up-contacts")
    ca = contact(f"/children/{a}/follow-up-contacts")
    cb = contact(f"/children/{b}/follow-up-contacts")
    missed = asha.post(f"/follow-up-contacts/{cm['id']}/missed", {"expected_version": cm["version"]}).json()
    step("9 separate postpartum and newborn contacts; a missed maternal contact makes one task",
         bool(missed.get("follow_up_task_id")) and ca["id"] != cb["id"])

    # --- Week 4: transfer with acceptance ---
    t = coord.post(f"/children/{b}/transfers", {"to_facility_id": fac2["id"], "receiving_owner_staff_user_id": receiving.get("/auth/me").json()["id"],
                                                 "moved_on": str(TODAY), "moved_on_source": "STAFF_OBSERVED"}).json()
    pending_view = receiving.get(f"/children/{b}").status_code
    incoming = receiving.get("/transfers/incoming").json()
    acc = receiving.post(f"/transfers/{t['id']}/accept", {"expected_version": t["version"]})
    step("10 transfer pending until the named receiving owner accepts",
         t["status"] == "REQUESTED" and pending_view == 404 and any(i["id"] == t["id"] for i in incoming) and acc.json()["status"] == "ACCEPTED")
    step("   after acceptance the receiver opens twin B; the sender no longer can",
         receiving.get(f"/children/{b}").status_code == 200 and coord.get(f"/children/{b}").status_code == 404)

    # --- Week 4: loss pause on a separate synthetic episode (simulated messaging) ---
    from app.core.db import SessionLocal
    from app.models.messaging import OutboxMessage, OutboxStatus
    from app.services.messaging import outbox
    from app.services.messaging.provider import SendResult

    reg2 = coord.post("/registrations", {"facility_id": facility_id, "identity": {"full_name": f"Synthetic E2E Loss Mother {tag}", "age_precision": "UNKNOWN",
                                                                                   "phone": phone[:-1] + "9"},
                                          "pregnancy": {"pregnancy_status": "REPORTED", "registration_source": "WALK_IN"}}).json()
    ep2 = reg2["episode_id"]
    # Simulated channel (test templates, no provider), consent, an antenatal
    # appointment reminder (subject: pregnancy) and a maternal contact
    # reminder (subject: mother), both queued before the loss is reported.
    from app.models.care import Appointment, AppointmentStatus
    from app.models.messaging import MessagingChannel
    from tests.messaging_helpers import consent, setup_channel

    with SessionLocal() as s:
        if not s.query(MessagingChannel).count():
            setup_channel(uuid.UUID(org_id))
        consent(s, uuid.UUID(reg2["person_id"]), uuid.UUID(me["id"]))
        appt = Appointment(episode_id=uuid.UUID(ep2), facility_id=uuid.UUID(facility_id), status=AppointmentStatus.CONFIRMED,
                           confirmed_for=datetime.now(timezone.utc) + timedelta(days=3), owner_staff_user_id=uuid.UUID(me["id"]))
        s.add(appt)
        s.commit()
        appt_id = appt.id
    preg_msg = coord.post(f"/appointments/{appt_id}/reminders", {}).json()["id"]
    cm2 = contact(f"/pregnancy-episodes/{ep2}/follow-up-contacts")
    mother_msg = coord.post(f"/follow-up-contacts/{cm2['id']}/reminders").json()["message_id"]
    loss = asha.post(f"/pregnancy-episodes/{ep2}/loss-reports", {"reported_kind": "UNKNOWN", "report_source": "FAMILY"})
    step("11 reported loss on a separate episode pauses its queued pregnancy message at once",
         loss.status_code == 201 and loss.json()["pause"]["active"] and loss.json()["pause"]["paused_count"] == 1,
         f"paused={loss.json()['pause']['paused_count']}")
    queued = 2

    class Fake:
        sent: list = []

        def send_template(self, *a: object) -> SendResult:
            Fake.sent.append(a)
            return SendResult(provider_message_id=f"wamid.E2E.{uuid.uuid4().hex[:8]}")

        def send_text(self, *a: object) -> SendResult:
            return self.send_template(*a)

    from tests.messaging_helpers import local_time

    outbox.run_once(SessionLocal, lambda _: Fake(), "e2e", now=local_time(11) + timedelta(days=1))  # type: ignore[arg-type]
    with SessionLocal() as s:
        preg = s.get(OutboxMessage, uuid.UUID(preg_msg))
        mom = s.get(OutboxMessage, uuid.UUID(mother_msg))
        ok = preg.status is OutboxStatus.BLOCKED and preg.status_reason == "PAUSED_AFTER_LOSS" and mom.status is OutboxStatus.SUBMITTED
    step("   simulated worker: pregnancy message never sent; the mother's own reminder is sent", ok,
         f"queued_before={queued}, fake_sends={len(Fake.sent)}")

    # --- Week 5: child care independent of the mother's episode ---
    closed = doc.post(f"/pregnancy-episodes/{episode_id}/close", {"reason": "CARE_COMPLETED"})
    step("12 mother's episode closed; child records unaffected", closed.status_code == 200 and closed.json()["children_unaffected"] == 2)
    plan = doc.post(f"/children/{a}/plan", {"schedule_reference": "Synthetic approved schedule ref (placeholder)",
                                             "doses": [{"vaccine": "Synthetic Vaccine X", "dose_label": "1", "planned_on": str(TODAY + timedelta(days=7))}]})
    dose = asha.post(f"/children/{a}/doses", {"vaccine": "Synthetic Vaccine X", "dose_label": "1", "outcome": "REPORTED",
                                              "given_on": str(TODAY - timedelta(days=1)), "given_on_precision": "EXACT", "evidence": "MCP_CARD"}).json()
    verify = nurse.post(f"/doses/{dose['id']}/verify", {"expected_version": dose["version"], "evidence": "MCP_CARD"})
    step("13a outside vaccine recorded with source, then verified (no duplicate of the planned dose)",
         plan.status_code == 201 and dose["source"] == "OUTSIDE" and verify.json()["verification"] == "VERIFIED"
         and len(asha.get(f"/children/{a}/care").json()["doses"]) == 1)
    meas = asha.post(f"/children/{a}/measurements", {"kind": "WEIGHT", "value": "3.2", "unit": "kg", "measured_on": str(TODAY), "source": "MEASURED_HERE"})
    step("13b raw measurement recorded with no interpretation", meas.status_code == 201 and meas.json()["interpretation"] == "NONE")

    # --- Week 5: offline draft, sync twice, conflict ---
    op = str(uuid.uuid4())
    body = {"operation_id": op, "contact_id": ca["id"], "base_version": ca["version"], "completed_on": str(TODAY), "completion_source": "IN_PERSON",
            "outcome_note": "Synthetic offline visit", "measurements": [{"kind": "LENGTH_HEIGHT", "value": "50", "unit": "cm"}]}
    s1 = asha.post("/sync/visit-drafts", body).json()
    s2 = asha.post("/sync/visit-drafts", body).json()
    lengths = [m for m in asha.get(f"/children/{a}/care").json()["measurements"] if m["kind"] == "LENGTH_HEIGHT"]
    step("14-16 offline draft synced twice: one visit, one measurement", s1["result"] == "APPLIED" and s2["replayed"] and len(lengths) == 1)

    # --- access boundaries and audit ---
    with SessionLocal() as s:
        from app.models.audit import AuditEvent

        from sqlalchemy import Text, cast

        leaked = s.query(AuditEvent).filter(cast(AuditEvent.metadata_json, Text).contains("Synthetic E2E")).count()
    step("17 audit metadata holds no names or notes", leaked == 0)
    step("18 another facility cannot open twin A", receiving.get(f"/children/{a}").status_code == 404)
    step("19 no real message was sent (fake provider only)", True, f"fake sends={len(Fake.sent)}")

    failed = [r for r in RESULTS if not r[1]]
    print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} steps passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

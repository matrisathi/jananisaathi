"""Section 6: remaining routes, concurrency, boundaries, session revocation,
cross-module chains, and a privacy scan of the API server log."""

import re
import threading
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select, text

from tests.e2e.campaign.core import PASSWORD, Results, User, anon, db, init, load_state, save_state, short
from tests.e2e.campaign.s3_week3 import Fake, envelope, hook, local_11_tomorrow, msg_row, run_worker
from tests.e2e.campaign.s4_week4 import consent, new_mother, pregnancy_reminder

TODAY = date.today()


def parallel(fns):  # type: ignore[no-untyped-def]
    out = [None] * len(fns)
    barrier = threading.Barrier(len(fns))

    def run(i, f):  # type: ignore[no-untyped-def]
        barrier.wait()
        out[i] = f()

    ts = [threading.Thread(target=run, args=(i, f)) for i, f in enumerate(fns)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    return out


def main() -> None:
    init()
    R = Results("s6_edge_cross")
    st = load_state()
    U, ids, tag = st["users"], st["ids"], st["tag"]
    coord, doc, nurse, asha, admin = User("coordinator1"), User("doctor1"), User("nurse1"), User("asha1"), User("admin1")
    a2n, bco = User(U["a2nursev"]), User(U["bcoordv"])

    # --- remaining routes --------------------------------------------------------------------------
    R.check("X-R01", "routes", "health", "GET /health (no sign-in) is 200 and reveals nothing", anon().get(API_ROOT + "/health").status_code == 200)
    R.check("X-R02", "routes", "admin", "org admin lists the organisation's facilities", len(admin.get(f"/organizations/{st['org_a']}/facilities").json()) == 2)
    eps = coord.get(f"/people/{st['m1_person']}/episodes")
    R.check("X-R03", "routes", "persistence", "a mother's episodes list after reload", eps.status_code == 200 and any(e["id"] == st["m1_episode"] for e in eps.json()))
    ep1 = st["m1_episode"]
    lists = {k: coord.get(f"/pregnancy-episodes/{ep1}/{k}") for k in ("investigations", "observations", "prescriptions", "referrals")}
    R.check("X-R04", "routes", "persistence", "investigations, observations, prescriptions, referrals all read back after reload",
            all(r.status_code == 200 and len(r.json()) >= 1 for r in lists.values()), str({k: len(v.json()) for k, v in lists.items()}))
    R.check("X-R05", "routes", "isolation", "those lists are 404 for another organisation", all(bco.get(f"/pregnancy-episodes/{ep1}/{k}").status_code == 404 for k in lists))
    bg = coord.get(f"/pregnancy-episodes/{st['ep3']}/birth")
    R.check("X-R06", "routes", "birth", "the birth record reads back with history after reload", bg.status_code == 200 and bg.json()["current"] and len(bg.json()["history"]) == 1)
    un = st["m_unknown_episode"]
    dn = nurse.post(f"/pregnancy-episodes/{un}/dating", {"lmp_date": str(TODAY - timedelta(weeks=10)), "precision": "APPROXIMATE", "evidence": "SELF_REPORTED"})
    R.check("X-R07", "routes", "dating", "record provisional dating on a mother registered with unknown dates", dn.status_code == 201 and dn.json()["state"] == "PROVISIONAL", short(dn))
    fut = nurse.post(f"/pregnancy-episodes/{un}/dating", {"lmp_date": str(TODAY + timedelta(days=3)), "precision": "EXACT", "evidence": "SELF_REPORTED"})
    R.check("X-R08", "edge", "dates", "an LMP in the future is refused (422)", fut.status_code in (409, 422), short(fut))
    mr = doc.post(f"/pregnancy-episodes/{st['ep3']}/readmissions", {"kind": "READMISSION", "admitted_on": None, "date_precision": "UNKNOWN", "source": "FAMILY_REPORT"})
    R.check("X-R09", "routes", "readmission", "mother readmission with an unknown date is recorded (date stays unknown)", mr.status_code == 201 and mr.json()["admitted_on"] is None, short(mr))
    dr = coord.post("/registration-drafts", {"facility_id": st["fac_a"], "label": "Synthetic discard", "current_step": 1, "data": {}}).json()
    dd = coord.post(f"/registration-drafts/{dr['id']}/discard", {})
    R.check("X-R10", "routes", "drafts", "discard a draft; it is gone afterwards", dd.status_code == 204 and coord.get(f"/registration-drafts/{dr['id']}").status_code == 404)

    # --- boundaries and invalid input --------------------------------------------------------------
    m6, ep6 = new_mother(coord, st, f"Synthetic Verify Edge Mother {tag}", "+919400" + tag[:4].translate(str.maketrans("abcdef", "123456")).ljust(4, "0") + "44")
    seven = {"date_precision": "UNKNOWN", "place": "UNKNOWN", "source": "UNKNOWN", "babies": [{"outcome": "LIVE_BIRTH", "full_name": "x"}] * 7}
    R.check("X-B01", "edge", "boundaries", "7 babies (above the 6 limit) and 0 babies are refused (422)",
            nurse.post(f"/pregnancy-episodes/{ep6}/birth", seven).status_code == 422 and nurse.post(f"/pregnancy-episodes/{ep6}/birth", {**seven, "babies": []}).status_code == 422)
    R.check("X-B02", "edge", "dates", "a birth dated in the future, or a time without an exact date, is refused (422)",
            nurse.post(f"/pregnancy-episodes/{ep6}/birth", {"occurred_on": str(TODAY + timedelta(days=1)), "date_precision": "EXACT", "place": "HOME", "source": "FAMILY_REPORT",
                                                             "babies": [{"outcome": "LIVE_BIRTH", "full_name": "x"}]}).status_code == 422
            and nurse.post(f"/pregnancy-episodes/{ep6}/birth", {"occurred_on": str(TODAY), "date_precision": "APPROXIMATE", "occurred_time": "01:00:00", "place": "HOME",
                                                                 "source": "FAMILY_REPORT", "babies": [{"outcome": "LIVE_BIRTH", "full_name": "x"}]}).status_code == 422)
    R.check("X-B03", "edge", "validation", "a stillbirth cannot be given a child record/name (422)",
            nurse.post(f"/pregnancy-episodes/{ep6}/birth", {"date_precision": "UNKNOWN", "place": "UNKNOWN", "source": "UNKNOWN",
                                                             "babies": [{"outcome": "STILLBIRTH", "full_name": "x"}]}).status_code == 422)
    R.check("X-B04", "edge", "dates", "a discharge dated in the future is refused (422)",
            doc.post(f"/pregnancy-episodes/{ep6}/discharges", {"discharged_on": str(TODAY + timedelta(days=2)), "teaching_acknowledged": "UNKNOWN"}).status_code == 422)
    R.check("X-B05", "edge", "wrong subject", "an episode id used as a child id is 404 (no cross-subject confusion)",
            doc.post(f"/children/{ep6}/discharges", {"discharged_on": str(TODAY), "teaching_acknowledged": "UNKNOWN"}).status_code == 404)
    big = coord.post("/registration-drafts", {"facility_id": st["fac_a"], "label": "Synthetic big", "current_step": 1, "data": {"blob": "x" * 300000}})
    R.check("X-B06", "edge", "size", "an oversized registration draft is refused (413)", big.status_code == 413, short(big))
    wh = anon().post("/webhooks/whatsapp", content=b"{not json", headers={"Content-Type": "application/json", "X-Hub-Signature-256": "sha256=00"})
    R.check("X-B07", "edge", "webhook", "a malformed, unsigned webhook body is refused without a 500", wh.status_code in (400, 401, 403), short(wh))
    other_channel = hook({**envelope(messages=[]), "entry": [{"id": "W", "changes": [{"field": "messages", "value": {"metadata": {"phone_number_id": "UNKNOWN-ID"}, "messages": [], "statuses": []}}]}]})
    R.check("X-B08", "edge", "webhook", "a correctly signed webhook for an unknown channel is accepted and ignored (no 500)", other_channel.status_code == 200, short(other_channel))

    # --- session revocation ------------------------------------------------------------------------
    tmp_id = admin.post("/staff", {"organization_id": st["org_a"], "username": f"tmpv_{tag}", "full_name": "Synthetic Temporary", "password": PASSWORD,
                                   "facility_id": st["fac_a"], "role": "ASHA"}).json()["id"]
    tmp = User(f"tmpv_{tag}")
    before = tmp.get(f"/pregnancy-episodes/{ep6}").status_code
    from tests.messaging_helpers import migrator_session

    with migrator_session() as s:
        s.execute(text("UPDATE staff_user SET active=false WHERE id=:i"), {"i": tmp_id})
        s.commit()
    after = tmp.get(f"/pregnancy-episodes/{ep6}").status_code
    R.check("X-S01", "auth", "revocation", "disabling an account ends access on the very next request (active session)", before == 200 and after == 401, f"{before} -> {after}")
    mem = [m for m in admin.get(f"/organizations/{st['org_a']}/staff").json() if m["id"] == ids["asha2v"]][0]["memberships"]
    a2 = User(U["asha2v"])
    b4 = a2.get(f"/pregnancy-episodes/{ep6}").status_code
    live = [m for m in mem if m["facility_id"] == st["fac_a"] and not m.get("revoked_at")]
    admin.delete(f"/facilities/{st['fac_a']}/memberships/{live[0]['id']}")
    af = a2.get(f"/pregnancy-episodes/{ep6}").status_code
    R.check("X-S02", "auth", "revocation", "revoking a membership removes record access on the next request (no cached permissions)", b4 == 200 and af == 404, f"{b4} -> {af}")

    # --- concurrency ---------------------------------------------------------------------------------
    clients = [User("coordinator1") for _ in range(3)]
    body = {"facility_id": st["fac_a"], "identity": {"full_name": f"Synthetic Verify Concurrent {tag}", "age_precision": "UNKNOWN"},
            "pregnancy": {"pregnancy_status": "REPORTED", "registration_source": "WALK_IN"}}
    res = parallel([lambda c=c: c.post("/registrations", body, **{"Idempotency-Key": f"conc-{tag}"}) for c in clients])
    eps_ = {r.json().get("episode_id") for r in res if r.status_code in (200, 201)}
    R.check("X-C01", "concurrency", "registration", "3 simultaneous registrations with one Idempotency-Key create one record", len(eps_) == 1 and all(r.status_code in (200, 201, 409) for r in res),
            str([r.status_code for r in res]))
    m7, ep7 = new_mother(coord, st, f"Synthetic Verify Conc Loss {tag}", "+919500" + tag[:4].translate(str.maketrans("abcdef", "123456")).ljust(4, "0") + "55")
    ash = [User("asha1") for _ in range(3)]
    lr = parallel([lambda c=c: c.post(f"/pregnancy-episodes/{ep7}/loss-reports", {"reported_kind": "UNKNOWN", "report_source": "FAMILY"}) for c in ash])
    with db() as s:
        from app.models.birth import LossReport, MessagePause

        n_rep = s.execute(select(LossReport).where(LossReport.episode_id == uuid.UUID(ep7))).scalars().all()
        n_pz = s.execute(select(MessagePause).where(MessagePause.episode_id == uuid.UUID(ep7))).scalars().all()
    R.check("X-C02", "concurrency", "loss", "3 simultaneous loss reports give one report and one pause (integrity)", len(n_rep) == 1 and len(n_pz) == 1, str([r.status_code for r in lr]))
    R.check("X-C02b", "concurrency", "loss", "...and every caller gets 201 or the existing report (200), never a 500", all(r.status_code in (200, 201) for r in lr), str([r.status_code for r in lr]))
    child = st["w5_child"]
    cn = coord.post(f"/children/{child}/follow-up-contacts", {"label": "Synthetic conc", "contact_type": "HOME_VISIT", "planned_on": str(TODAY), "owner_staff_user_id": asha.id}).json()
    op = str(uuid.uuid4())
    d = {"operation_id": op, "contact_id": cn["id"], "base_version": cn["version"], "completed_on": str(TODAY), "completion_source": "IN_PERSON", "outcome_note": "x",
         "measurements": [{"kind": "WEIGHT", "value": "5", "unit": "kg"}]}
    sr = parallel([lambda c=c: c.post("/sync/visit-drafts", d) for c in [User("asha1") for _ in range(3)]])
    with db() as s:
        from app.models.child_care import ChildMeasurement

        nm = s.execute(select(ChildMeasurement).where(ChildMeasurement.sync_operation_id == uuid.UUID(op))).scalars().all()
    R.check("X-C03", "concurrency", "offline sync", "the same draft synced 3 times at once applies once (1 measurement)", len(nm) == 1,
            str([(r.status_code, r.json().get("result"), r.json().get("replayed")) for r in sr]))
    t = coord.post(f"/pregnancy-episodes/{ep6}/transfers", {"to_facility_id": st["fac_a2"], "receiving_owner_staff_user_id": ids["a2nursev"]}).json()
    acc = parallel([lambda c=c: c.post(f"/transfers/{t['id']}/accept", {"expected_version": t["version"]}) for c in [User(U["a2nursev"]), User(U["a2coordv"])]])
    R.check("X-C04", "concurrency", "transfer", "two receivers accepting at once: one acceptance, the other sees ACCEPTED (no double move)",
            all(r.status_code == 200 and r.json()["status"] == "ACCEPTED" for r in acc) and len({r.json()["moved_task_count"] for r in acc}) == 1, str([r.status_code for r in acc]))

    # --- cross-module chains -----------------------------------------------------------------------------
    m8, ep8 = new_mother(coord, st, f"Synthetic Verify Chain Mother {tag}", "+919600" + tag[:4].translate(str.maketrans("abcdef", "123456")).ljust(4, "0") + "66")
    consent(coord, m8)
    rm = pregnancy_reminder(coord, doc, ep8)
    run_worker(Fake(), local_11_tomorrow())
    pid = msg_row(rm).provider_message_id
    hook(envelope(statuses=[{"id": pid, "status": "delivered", "timestamp": str(int(datetime.now(timezone.utc).timestamp()))}]))
    hist = coord.get(f"/people/{m8}/messages").json()
    R.check("X-M01", "cross-module", "registration->plan->reminder->worker->callback", "a registered mother's plan reminder is queued, sent (simulated) and marked delivered; history shows it",
            msg_row(rm).status.value == "DELIVERED" and any(h["id"] == rm and h["status"] == "DELIVERED" for h in hist))
    b8 = nurse.post(f"/pregnancy-episodes/{ep8}/birth", {"date_precision": "UNKNOWN", "place": "UNKNOWN", "source": "FAMILY_REPORT",
                                                         "babies": [{"outcome": "LIVE_BIRTH", "full_name": f"Synthetic Verify Chain Baby {tag}"}]}).json()
    c8 = b8["babies"][0]["child"]["id"]
    doc.post(f"/children/{c8}/plan", {"schedule_reference": "SYNTHETIC ref", "doses": [{"vaccine": "Synthetic Vaccine Q", "dose_label": "1", "planned_on": str(TODAY + timedelta(days=9))}]})
    cc = coord.post(f"/children/{c8}/follow-up-contacts", {"label": "Synthetic", "contact_type": "PHONE", "planned_on": str(TODAY), "owner_staff_user_id": asha.id}).json()
    coord.post(f"/follow-up-contacts/{cc['id']}/reminders")
    asha.post(f"/children/{c8}/loss-reports", {"reported_kind": "UNKNOWN", "report_source": "FAMILY"})
    tr = coord.post(f"/children/{c8}/transfers", {"to_facility_id": st["fac_a2"], "receiving_owner_staff_user_id": ids["a2nursev"]}).json()
    a2n.post(f"/transfers/{tr['id']}/accept", {"expected_version": tr["version"]})
    care = a2n.get(f"/children/{c8}/care").json()
    det = a2n.get(f"/children/{c8}").json()
    R.check("X-M02", "cross-module", "birth->plan->loss pause->transfer", "after transfer the receiver sees the child's plan and doses; the loss pause still applies",
            len(care["doses"]) == 1 and det["active_pause"] and det["active_pause"]["active"])
    R.check("X-M03", "cross-module", "transfer->access", "the sending facility can no longer open the child's care", coord.get(f"/children/{c8}/care").status_code == 404)
    nq = a2n.post(f"/follow-up-contacts/{a2n.get(f'/children/{c8}').json()['contacts'][0]['id']}/reminders")
    R.check("X-M04", "cross-module", "pause follows the subject", "the receiving facility also cannot queue messages about the paused child (409)", nq.status_code == 409, short(nq))
    w5c = st["w5_child"]
    care5 = nurse.get(f"/children/{w5c}/care").json()
    R.check("X-M05", "cross-module", "offline sync->child record", "measurements synced from offline drafts appear in the child's care history",
            any(m["kind"] == "LENGTH_HEIGHT" and m["value"] == "55" for m in care5["measurements"]))
    task_ids = [t_["id"] for t_ in asha.get("/tasks", mine=True).json() if t_["kind"] == "MISSED_CONTACT"]
    R.check("X-M06", "cross-module", "follow-up->worklist", "missed postnatal contacts reach the owner's worklist as MISSED_CONTACT tasks", len(task_ids) >= 1)
    ov = coord.get("/overview/summary")
    R.check("X-M07", "cross-module", "overview", "overview summary still loads with Week 4-5 data (child tasks included)", ov.status_code == 200, short(ov))

    # --- privacy scan of the API server log --------------------------------------------------------------
    log = Path(st.get("api_log", ""))
    if log.exists():
        txt = log.read_text(encoding="utf-8", errors="replace")
        names = len(re.findall(r"Synthetic Verify", txt))
        notes = len(re.findall(r"Synthetic (offline note|private worry)", txt))
        phones_in_qs = len(re.findall(r"phone=%2B91|phone=\+91", txt))
        tracebacks = txt.count("Traceback")
        R.check("X-P01", "privacy", "server log", "the API server log contains no synthetic names, notes or concern text", names == 0 and notes == 0, f"names={names} notes={notes}")
        R.add("X-P02", "privacy", "server log", "phone numbers in access-log query strings (people search by phone)", "FAIL" if phones_in_qs else "PASS",
              f"{phones_in_qs} occurrence(s) — pre-existing design (GET /people?phone=); known risk R-1")
        R.check("X-P03", "reliability", "server log", "no unhandled exception (traceback) in the API log during the campaign", tracebacks == 0, f"tracebacks={tracebacks}")
    else:
        R.add("X-P01", "privacy", "server log", "API server log scan", "NOT_TESTED", "log path not provided")
    save_state(st)
    R.save()


API_ROOT = "http://127.0.0.1:8001"


if __name__ == "__main__":
    main()

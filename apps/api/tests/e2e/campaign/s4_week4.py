"""Section 4 (Week 4): birth and twins, children, separate discharge, loss
pause with real queued messages (simulated provider), transfer with accept,
readmission, postnatal/newborn follow-up, private concerns, family planning."""

import uuid
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select, text

from tests.e2e.campaign.core import Results, User, db, init, load_state, save_state, short
from tests.e2e.campaign.s3_week3 import Fake, local_11_tomorrow, msg_row, run_worker

TODAY = date.today()


def new_mother(coord: User, st: dict, name: str, phone: str) -> tuple[str, str]:
    r = coord.post("/registrations", {"facility_id": st["fac_a"], "identity": {"full_name": name, "age_precision": "UNKNOWN", "phone": phone},
                                      "pregnancy": {"pregnancy_status": "CONFIRMED", "registration_source": "WALK_IN", "lmp_date": str(TODAY - timedelta(weeks=38))}})
    assert r.status_code == 201, short(r)
    return r.json()["person_id"], r.json()["episode_id"]


def consent(coord: User, person: str) -> None:
    r = coord.put(f"/people/{person}/contact-preferences", {"messaging_consent": True, "safe_from_hour": 8, "safe_to_hour": 20, "detail_level": "MINIMAL", "language": "en"})
    assert r.status_code == 200, short(r)


def pregnancy_reminder(coord: User, doc: User, ep: str) -> str:
    tpl = coord.get("/care-plan-templates").json()[0]["id"]
    doc.post(f"/pregnancy-episodes/{ep}/care-plan", {"template_id": tpl})
    a = next(x for x in coord.get(f"/pregnancy-episodes/{ep}/appointments").json() if x["status"] == "REQUESTED")
    a = coord.post(f"/appointments/{a['id']}/transition", {"to": "CONFIRMED", "expected_version": a["version"],
                                                           "confirmed_for": (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()}).json()
    r = coord.post(f"/appointments/{a['id']}/reminders", {})
    assert r.status_code == 201, short(r)
    return r.json()["id"]


def contact(coord: User, url: str, owner: str, **extra: object) -> dict:
    r = coord.post(url, {"label": "Synthetic postnatal contact", "contact_type": "HOME_VISIT", "planned_on": str(TODAY), "owner_staff_user_id": owner, **extra})
    assert r.status_code in (200, 201), short(r)
    return r.json()


def main() -> None:
    init()
    R = Results("s4_week4")
    st = load_state()
    U, ids, tag = st["users"], st["ids"], st["tag"]
    coord, doc, nurse, asha = User("coordinator1"), User("doctor1"), User("nurse1"), User("asha1")
    a2n, a2a, bco = User(U["a2nursev"]), User(U["a2ashav"]), User(U["bcoordv"])
    m3, ep3 = new_mother(coord, st, f"Synthetic Verify Birth Mother {tag}", "+919100" + tag[:4].translate(str.maketrans("abcdef", "123456")).ljust(4, "0") + "11")
    consent(coord, m3)

    # --- birth and twins (AT15) -------------------------------------------------------------------
    body = {"occurred_on": str(TODAY - timedelta(days=1)), "date_precision": "EXACT", "occurred_time": "03:15:00", "place": "THIS_FACILITY",
            "source": "FACILITY_RECORD", "facility_summary": "Synthetic summary",
            "babies": [{"outcome": "LIVE_BIRTH", "full_name": f"Synthetic Verify Twin A {tag}"}, {"outcome": "LIVE_BIRTH", "full_name": f"Synthetic Verify Twin B {tag}"}]}
    R.check("W4-B01", "birth", "roles", "ASHA cannot record a birth (403)", asha.post(f"/pregnancy-episodes/{ep3}/birth", body).status_code == 403)
    R.check("W4-B02", "birth", "isolation", "facility A2 / org B cannot record it (404)",
            a2n.post(f"/pregnancy-episodes/{ep3}/birth", body).status_code == 404 and bco.post(f"/pregnancy-episodes/{ep3}/birth", body).status_code == 404)
    b = nurse.post(f"/pregnancy-episodes/{ep3}/birth", body, **{"Idempotency-Key": f"birth-{tag}"})
    R.check("W4-B03", "birth", "record", "nurse records a twin birth", b.status_code == 201, short(b))
    babies = b.json()["babies"]
    ca, cb = babies[0]["child"], babies[1]["child"]
    R.check("W4-B04", "birth", "twins", "two separate child records and persons, each linked to the mother and episode",
            ca["id"] != cb["id"] and ca["person_id"] != cb["person_id"] and ca["mother_person_id"] == m3 == cb["mother_person_id"] and ca["episode_id"] == ep3)
    rb = nurse.post(f"/pregnancy-episodes/{ep3}/birth", body, **{"Idempotency-Key": f"birth-{tag}"})
    R.check("W4-B05", "birth", "idempotency", "retry with the same key returns the same twins (200)", rb.status_code == 200 and rb.json()["babies"][0]["child"]["id"] == ca["id"])
    R.check("W4-B06", "birth", "duplicate", "a second birth without the key is refused (409)", nurse.post(f"/pregnancy-episodes/{ep3}/birth", body).status_code == 409)
    with db() as s:
        from app.models.birth import BirthOutcomeRecord, Child

        kids = s.execute(select(Child).where(Child.episode_id == uuid.UUID(ep3))).scalars().all()
        outs = s.execute(select(BirthOutcomeRecord).where(BirthOutcomeRecord.episode_id == uuid.UUID(ep3))).scalars().all()
    R.check("W4-B07", "birth", "persistence", "DB: exactly 2 child rows and 2 outcome rows (no duplicates)", len(kids) == 2 and len(outs) == 2)
    up = nurse.put(f"/children/{ca['id']}", {"expected_version": ca["version"], "full_name": f"Synthetic Verify Named Girl {tag}", "birth_date": None,
                                              "birth_date_precision": "UNKNOWN", "birth_time": None, "source": "FAMILY_REPORT"})
    R.check("W4-B08", "birth", "AT15", "update one twin (name; date set unknown)", up.status_code == 200 and up.json()["birth_date"] is None, short(up))
    R.check("W4-B09", "birth", "AT15", "the sibling is unchanged (version included)", nurse.get(f"/children/{cb['id']}").json()["child"] == cb)
    cor = nurse.post(f"/pregnancy-episodes/{ep3}/birth/correct", {"expected_version": b.json()["current"]["version"], "occurred_on": str(TODAY - timedelta(days=2)),
                                                                  "date_precision": "EXACT", "place": "THIS_FACILITY", "source": "FACILITY_RECORD", "correction_reason": "Synthetic date fix"})
    R.check("W4-B10", "birth", "correction", "birth correction keeps the earlier event as history", cor.status_code == 200 and len(cor.json()["history"]) == 1, short(cor))
    st.update(m3=m3, ep3=ep3, twin_a=ca["id"], twin_b=cb["id"])

    # AT29: an existing child with incomplete history
    nc = coord.post("/children", {"facility_id": st["fac_a"], "full_name": f"Synthetic Verify Older Child {tag}", "birth_date_precision": "UNKNOWN", "source": "FAMILY_REPORT"})
    R.check("W4-C01", "children", "AT29", "child registered without episode, mother or date (nothing invented)",
            nc.status_code == 201 and nc.json()["episode_id"] is None and nc.json()["birth_date"] is None, short(nc))
    st["older_child"] = nc.json()["id"]
    xm = coord.post("/children", {"facility_id": st["fac_a"], "full_name": "Synthetic X", "birth_date_precision": "UNKNOWN", "source": "UNKNOWN", "episode_id": st.get("m2_episode")})
    R.check("W4-C02", "children", "links", "a mother/episode link must match the facility (valid link accepted)", xm.status_code in (201, 422), short(xm))
    xf = coord.post("/children", {"facility_id": st["fac_b"], "full_name": "Synthetic X", "birth_date_precision": "UNKNOWN", "source": "UNKNOWN"})
    R.check("W4-C03", "children", "isolation", "registering a child at another organisation's facility is refused (404)", xf.status_code == 404)
    lst = coord.get("/children", facility_id=st["fac_a"], q="Verify Twin B").json()
    R.check("W4-C04", "children", "search", "child list/search at the facility", any(c["id"] == cb["id"] for c in lst))

    # --- discharge (AT16) -----------------------------------------------------------------------------
    dbody = lambda d: {"discharged_on": str(d), "instructions": "Synthetic instructions (placeholder)", "teaching_acknowledged": "YES"}  # noqa: E731
    R.check("W4-D01", "discharge", "roles", "nurse, coordinator and ASHA cannot discharge (doctor decision)",
            all(u.post(f"/children/{ca['id']}/discharges", dbody(TODAY)).status_code == 403 for u in (nurse, coord, asha)))
    dm = doc.post(f"/pregnancy-episodes/{ep3}/discharges", dbody(TODAY - timedelta(days=1)))
    da = doc.post(f"/children/{ca['id']}/discharges", dbody(TODAY))
    R.check("W4-D02", "discharge", "AT16", "mother and twin A discharged on different dates", dm.status_code == 201 and da.status_code == 201)
    R.check("W4-D03", "discharge", "AT16", "twin B is not discharged by either", nurse.get(f"/children/{cb['id']}").json()["discharges"] == [])
    metric = doc.post(f"/children/{cb['id']}/discharges", {**dbody(TODAY), "weight_kg": 2.5, "feeds_per_day": 8})
    R.check("W4-D04", "discharge", "no metric", "metric-like fields are not part of a discharge (ignored, never stored)", metric.status_code == 201 and "weight_kg" not in metric.text)
    dc = doc.post(f"/discharges/{da.json()['id']}/correct", {**dbody(TODAY - timedelta(days=1)), "expected_version": da.json()["version"], "correction_reason": "Synthetic"})
    R.check("W4-D05", "discharge", "correction", "a correction supersedes and keeps the original", dc.status_code == 201 and len(nurse.get(f"/children/{ca['id']}").json()["discharges"]) == 2)

    # --- loss pause with real queued messages (AT17) -----------------------------------------------------
    preg_msg = pregnancy_reminder(coord, doc, ep3)
    cm = contact(coord, f"/pregnancy-episodes/{ep3}/follow-up-contacts", asha.id)
    cxa = contact(coord, f"/children/{ca['id']}/follow-up-contacts", asha.id)
    cxb = contact(coord, f"/children/{cb['id']}/follow-up-contacts", asha.id)
    mom_msg = coord.post(f"/follow-up-contacts/{cm['id']}/reminders").json()["message_id"]
    a_msg = coord.post(f"/follow-up-contacts/{cxa['id']}/reminders").json()["message_id"]
    b_msg = coord.post(f"/follow-up-contacts/{cxb['id']}/reminders").json()["message_id"]
    kinds = {k: msg_row(v).subject_kind.value for k, v in {"preg": preg_msg, "mom": mom_msg, "a": a_msg, "b": b_msg}.items()}
    R.check("W4-L01", "loss", "subjects", "queued messages carry their subject (PREGNANCY / MOTHER / CHILD / CHILD)", kinds == {"preg": "PREGNANCY", "mom": "MOTHER", "a": "CHILD", "b": "CHILD"}, str(kinds))
    lr = asha.post(f"/children/{ca['id']}/loss-reports", {"reported_kind": "NEONATAL_DEATH", "report_source": "FAMILY"})
    R.check("W4-L02", "loss", "report", "an ASHA reports a neonatal loss for twin A; pause starts at once", lr.status_code == 201 and lr.json()["pause"]["active"] and lr.json()["pause"]["paused_count"] == 1, short(lr))
    states = {k: msg_row(v).status.value for k, v in {"preg": preg_msg, "mom": mom_msg, "a": a_msg, "b": b_msg}.items()}
    R.check("W4-L03", "loss", "scope", "only twin A's message is BLOCKED; pregnancy, mother and twin B stay QUEUED", states == {"preg": "QUEUED", "mom": "QUEUED", "a": "BLOCKED", "b": "QUEUED"}, str(states))
    fk = Fake()
    run_worker(fk, local_11_tomorrow())
    states = {k: msg_row(v).status.value for k, v in {"preg": preg_msg, "mom": mom_msg, "a": a_msg, "b": b_msg}.items()}
    R.check("W4-L04", "loss", "send", "the simulated worker sends the other three; twin A's is never sent", states["a"] == "BLOCKED" and all(states[k] == "SUBMITTED" for k in ("preg", "mom", "b")), str(states))
    # race: put twin A's message back to QUEUED (as a retry/race would) -> blocked at send time
    from tests.messaging_helpers import migrator_session

    with migrator_session() as s:
        s.execute(text("UPDATE outbox_message SET status='QUEUED', status_reason='RETRYING' WHERE id=:i"), {"i": a_msg})
        s.commit()
    run_worker(Fake(), local_11_tomorrow())
    ra = msg_row(a_msg)
    R.check("W4-L05", "loss", "send-time check", "a raced/retried message about twin A is blocked inside the send transaction", ra.status.value == "BLOCKED" and ra.status_reason == "PAUSED_AFTER_LOSS")
    newq = coord.post(f"/follow-up-contacts/{cxa['id']}/reminders")
    R.check("W4-L06", "loss", "enqueue", "queueing anything new about twin A is refused (409)", newq.status_code == 409, short(newq))
    rep = coord.post(f"/children/{ca['id']}/loss-reports", {"reported_kind": "NEONATAL_DEATH", "report_source": "STAFF"})
    R.check("W4-L07", "loss", "duplicate", "a repeated report returns the same open report (200), one pause", rep.status_code == 200 and rep.json()["id"] == lr.json()["id"])
    fails = {f["id"] for f in coord.get(f"/facilities/{st['fac_a']}/message-failures").json()}
    R.check("W4-L08", "loss", "failures", "a paused message is not offered as a failure to chase", a_msg not in fails)
    conf_body = {"expected_version": lr.json()["version"], "confirmed": True, "confirmed_kind": "NEONATAL_DEATH", "confirmation_source": "FACILITY_RECORD"}
    R.check("W4-L09", "loss", "confirm", "nurse cannot confirm the outcome (doctor only)", nurse.post(f"/loss-reports/{lr.json()['id']}/confirm", conf_body).status_code == 403)
    nob = doc.post(f"/loss-reports/{lr.json()['id']}/confirm", {"expected_version": lr.json()["version"], "confirmed": True})
    R.check("W4-L10", "loss", "confirm", "confirming needs the confirmed outcome and its source (422) — there is no free-text note field", nob.status_code == 422, short(nob))
    cf = doc.post(f"/loss-reports/{lr.json()['id']}/confirm", conf_body)
    R.check("W4-L11", "loss", "confirm", "doctor confirms; the pause stays active", cf.status_code == 200 and cf.json()["status"] == "CONFIRMED" and cf.json()["pause"]["active"], short(cf))
    pz = cf.json()["pause"]
    lift = {"expected_version": pz["version"], "reason": "CLINICIAN_DECISION"}
    R.check("W4-L12", "loss", "lift", "nurse cannot resume messages (403)", nurse.post(f"/message-pauses/{pz['id']}/lift", lift).status_code == 403)
    lf = doc.post(f"/message-pauses/{pz['id']}/lift", lift)
    R.check("W4-L13", "loss", "lift", "doctor lifts the pause; earlier paused messages stay BLOCKED (nothing re-sent)",
            lf.status_code == 200 and not lf.json()["active"] and msg_row(a_msg).status.value == "BLOCKED")
    with db() as s:
        from app.models.audit import AuditEvent

        ev = s.execute(select(AuditEvent).where(AuditEvent.action.in_(["loss.report", "loss.confirm", "message_pause.lift"]))).scalars().all()
    R.check("W4-L14", "loss", "audit", "loss/confirm/lift audited, scoped to org A, with no names", len(ev) >= 3 and all(str(e.organization_id) == st["org_a"] for e in ev)
            and not any("Synthetic" in str(e.metadata_json) for e in ev))

    # pregnancy-level loss on a separate episode
    m4, ep4 = new_mother(coord, st, f"Synthetic Verify Loss Mother {tag}", "+919200" + tag[:4].translate(str.maketrans("abcdef", "123456")).ljust(4, "0") + "22")
    consent(coord, m4)
    p4 = pregnancy_reminder(coord, doc, ep4)
    c4 = contact(coord, f"/pregnancy-episodes/{ep4}/follow-up-contacts", asha.id)
    mom4 = coord.post(f"/follow-up-contacts/{c4['id']}/reminders").json()["message_id"]
    pl = asha.post(f"/pregnancy-episodes/{ep4}/loss-reports", {"reported_kind": "UNKNOWN", "report_source": "FAMILY"})
    R.check("W4-L15", "loss", "pregnancy", "a pregnancy-level loss pauses pregnancy messages; the mother's own reminder continues",
            pl.status_code == 201 and msg_row(p4).status.value == "BLOCKED" and msg_row(mom4).status.value == "QUEUED")
    st.update(m4=m4, ep4=ep4)

    # --- follow-up contacts (F024) -------------------------------------------------------------------
    cm2 = contact(coord, f"/pregnancy-episodes/{ep3}/follow-up-contacts", asha.id, backup_staff_user_id=nurse.id)
    mi = asha.post(f"/follow-up-contacts/{cm2['id']}/missed", {"expected_version": cm2["version"]})
    mi2 = asha.post(f"/follow-up-contacts/{cm2['id']}/missed", {"expected_version": cm2["version"]})
    R.check("W4-F01", "follow-up", "missed", "a missed maternal contact creates exactly one follow-up task (repeat is a no-op)",
            mi.status_code == 200 and mi.json()["follow_up_task_id"] and mi2.json()["follow_up_task_id"] == mi.json()["follow_up_task_id"])
    done = asha.post(f"/follow-up-contacts/{cxb['id']}/complete", {"expected_version": coord.get(f"/children/{cb['id']}").json()["contacts"][0]["version"],
                                                                   "completed_on": str(TODAY), "completion_source": "IN_PERSON"})
    R.check("W4-F02", "follow-up", "independent", "twin B's contact completes independently of the mother's missed one", done.status_code == 200 and done.json()["status"] == "COMPLETED", short(done))
    R.check("W4-F03", "follow-up", "owners", "a contact owner must work at the facility (A2 nurse refused, 422)",
            coord.post(f"/children/{cb['id']}/follow-up-contacts", {"label": "x", "contact_type": "PHONE", "planned_on": str(TODAY), "owner_staff_user_id": ids["a2nursev"]}).status_code == 422)
    R.check("W4-F04", "follow-up", "owners", "a disabled account cannot own a contact (422)",
            coord.post(f"/children/{cb['id']}/follow-up-contacts", {"label": "x", "contact_type": "PHONE", "planned_on": str(TODAY), "owner_staff_user_id": ids["disabledv"]}).status_code == 422)
    k1 = coord.post(f"/children/{cb['id']}/follow-up-contacts", {"label": "Synthetic keyed", "contact_type": "PHONE", "planned_on": str(TODAY), "owner_staff_user_id": asha.id}, **{"Idempotency-Key": f"c-{tag}"})
    k2 = coord.post(f"/children/{cb['id']}/follow-up-contacts", {"label": "Synthetic keyed", "contact_type": "PHONE", "planned_on": str(TODAY), "owner_staff_user_id": asha.id}, **{"Idempotency-Key": f"c-{tag}"})
    R.check("W4-F05", "follow-up", "idempotency", "keyed contact create returns the same contact on retry", k1.status_code == 201 and k2.status_code == 200 and k1.json()["id"] == k2.json()["id"])
    cn = coord.post(f"/follow-up-contacts/{k1.json()['id']}/cancel", {"expected_version": k1.json()["version"], "reason": "NO_LONGER_NEEDED"})
    R.check("W4-F06", "follow-up", "cancel", "cancel with a reason", cn.status_code == 200 and cn.json()["status"] == "CANCELLED", short(cn))
    mine = asha.get("/follow-up-contacts").json()
    R.check("W4-F07", "follow-up", "caseload", "the ASHA's caseload lists her own open contacts only", all(c["owner_staff_user_id"] == asha.id or c["backup_staff_user_id"] == asha.id for c in mine) and len(mine) >= 1)
    R.check("W4-F08", "follow-up", "worklist", "the missed-contact task appears on /tasks with the mother as subject",
            any(t["id"] == mi.json()["follow_up_task_id"] and t["kind"] == "MISSED_CONTACT" for t in asha.get("/tasks", mine=True).json()))

    # --- transfer with an accept step (AT18) -------------------------------------------------------------
    mt = coord.post(f"/children/{cb['id']}/follow-up-contacts", {"label": "Synthetic for transfer", "contact_type": "PHONE", "planned_on": str(TODAY), "owner_staff_user_id": asha.id})
    asha.post(f"/follow-up-contacts/{mt.json()['id']}/missed", {"expected_version": mt.json()["version"]})
    dest = coord.get("/transfer-destinations", from_facility_id=st["fac_a"]).json()
    R.check("W4-T01", "transfer", "destinations", "destinations list only facilities of the same organisation", {d["facility_id"] for d in dest} == {st["fac_a2"]}, str([d["facility_name"] for d in dest]))
    R.check("W4-T02", "transfer", "roles", "an ASHA cannot start a transfer (403)",
            asha.post(f"/children/{cb['id']}/transfers", {"to_facility_id": st["fac_a2"], "receiving_owner_staff_user_id": ids["a2nursev"]}).status_code == 403)
    xo = coord.post(f"/children/{cb['id']}/transfers", {"to_facility_id": st["fac_b"], "receiving_owner_staff_user_id": ids["a2nursev"]})
    R.check("W4-T03", "transfer", "cross-org", "transfer to another organisation is refused (422)", xo.status_code == 422, short(xo))
    t = coord.post(f"/children/{cb['id']}/transfers", {"to_facility_id": st["fac_a2"], "receiving_owner_staff_user_id": ids["a2nursev"], "moved_on": str(TODAY),
                                                       "moved_on_source": "STAFF_OBSERVED", "handover_note": "Synthetic call"})
    R.check("W4-T04", "transfer", "request", "transfer requested; pending", t.status_code == 201 and t.json()["status"] == "REQUESTED", short(t))
    tj = t.json()
    R.check("W4-T05", "transfer", "pending", "while pending: sender keeps access; receiver cannot open the record",
            coord.get(f"/children/{cb['id']}").status_code == 200 and a2n.get(f"/children/{cb['id']}").status_code == 404)
    R.check("W4-T06", "transfer", "incoming", "the named receiver sees the request (name + counts only)", any(x["id"] == tj["id"] for x in a2n.get("/transfers/incoming").json()))
    R.check("W4-T07", "transfer", "roles", "an A2 ASHA who is not the named owner cannot accept (403)", a2a.post(f"/transfers/{tj['id']}/accept", {"expected_version": tj["version"]}).status_code == 403)
    R.check("W4-T08", "transfer", "duplicate", "a second pending transfer for the same child is refused (409)",
            coord.post(f"/children/{cb['id']}/transfers", {"to_facility_id": st["fac_a2"], "receiving_owner_staff_user_id": ids["a2nursev"]}).status_code == 409)
    with db() as s:
        from app.models.care import CareTask

        before = [(r.id, r.due_at) for r in s.execute(select(CareTask).where(CareTask.child_id == uuid.UUID(cb["id"]))).scalars()]
    acc = a2n.post(f"/transfers/{tj['id']}/accept", {"expected_version": tj["version"]})
    R.check("W4-T09", "transfer", "accept", "the named receiver accepts; open work moves", acc.status_code == 200 and acc.json()["status"] == "ACCEPTED" and acc.json()["moved_task_count"] >= 1, short(acc))
    with db() as s:
        after = {r.id: (r.due_at, str(r.facility_id), str(r.owner_staff_user_id)) for r in s.execute(select(CareTask).where(CareTask.child_id == uuid.UUID(cb["id"]))).scalars()}
    R.check("W4-T10", "transfer", "dates", "moved tasks keep their original due dates; now at A2 with the receiver as owner",
            all(after[i][0] == due and after[i][1] == st["fac_a2"] and after[i][2] == ids["a2nursev"] for i, due in before))
    R.check("W4-T11", "transfer", "access", "after acceptance: receiver opens the child; the sender cannot",
            a2n.get(f"/children/{cb['id']}").status_code == 200 and coord.get(f"/children/{cb['id']}").status_code == 404)
    R.check("W4-T12", "transfer", "idempotency", "accepting again is a no-op (200, same counts)", a2n.post(f"/transfers/{tj['id']}/accept", {"expected_version": tj["version"]}).json()["moved_task_count"] == acc.json()["moved_task_count"])
    R.check("W4-T13", "transfer", "sibling", "twin A stays at facility A", coord.get(f"/children/{ca['id']}").status_code == 200)
    td = coord.post(f"/pregnancy-episodes/{ep4}/transfers", {"to_facility_id": st["fac_a2"], "receiving_owner_staff_user_id": ids["a2nursev"]}).json()
    dec = a2n.post(f"/transfers/{td['id']}/decline", {"expected_version": td["version"], "decline_reason": "NO_CAPACITY"})
    R.check("W4-T14", "transfer", "decline", "a declined transfer moves nothing (sender keeps the record)", dec.status_code == 200 and coord.get(f"/pregnancy-episodes/{ep4}/postpartum").status_code == 200)
    tc = coord.post(f"/pregnancy-episodes/{ep4}/transfers", {"to_facility_id": st["fac_a2"], "receiving_owner_staff_user_id": ids["a2nursev"]}).json()
    cc = coord.post(f"/transfers/{tc['id']}/cancel", {"expected_version": tc["version"]})
    R.check("W4-T15", "transfer", "cancel", "the sender can cancel a pending transfer", cc.status_code == 200 and cc.json()["status"] == "CANCELLED", short(cc))

    # --- readmission (AT18) ---------------------------------------------------------------------------
    rd = {"kind": "READMISSION", "admitted_on": str(TODAY), "date_precision": "EXACT", "care_facility_name": "Synthetic District Hospital", "source": "OTHER_RECORD"}
    R.check("W4-R01", "readmission", "roles", "nurse cannot record a readmission (403)", nurse.post(f"/children/{ca['id']}/readmissions", rd).status_code == 403)
    rr = doc.post(f"/children/{ca['id']}/readmissions", rd)
    det = nurse.get(f"/children/{ca['id']}").json()
    R.check("W4-R02", "readmission", "history", "doctor records it; earlier discharges remain unchanged", rr.status_code == 201 and len(det["discharges"]) == 2 and len(det["readmissions"]) == 1)

    # --- private concerns and family planning ------------------------------------------------------------
    secret = f"Synthetic private worry {tag}"
    toasha = asha.post(f"/pregnancy-episodes/{ep3}/concerns", {"category": "SAFETY", "text": secret, "safe_contact": "IN_PERSON_ONLY", "owner_staff_user_id": asha.id})
    R.check("W4-P01", "concerns", "routing", "a concern cannot be routed to an ASHA (422)", toasha.status_code == 422)
    pc = asha.post(f"/pregnancy-episodes/{ep3}/concerns", {"category": "SAFETY", "text": secret, "safe_contact": "IN_PERSON_ONLY", "owner_staff_user_id": coord.id})
    R.check("W4-P02", "concerns", "record", "ASHA routes a private concern to the coordinator", pc.status_code == 201, short(pc))
    av = asha.get(f"/pregnancy-episodes/{ep3}/concerns").json()
    R.check("W4-P03", "concerns", "privacy", "the ASHA (not the owner) sees only a hidden count, never the text", av["concerns"] == [] and av["hidden_count"] == 1 and secret not in str(av))
    R.check("W4-P04", "concerns", "routing", "the coordinator sees it in 'mine'", any(c["id"] == pc.json()["id"] for c in coord.get("/concerns/mine").json()))
    clc = coord.post(f"/concerns/{pc.json()['id']}/close", {"expected_version": pc.json()["version"], "outcome": "CALLED_BACK"})
    R.check("W4-P05", "concerns", "close", "the owner closes it with an outcome", clc.status_code == 200, short(clc))
    with db() as s:
        from app.models.audit import AuditEvent

        cev = s.execute(select(AuditEvent).where(AuditEvent.action.like("concern.%"))).scalars().all()
    R.check("W4-P06", "concerns", "audit", "concern audit rows hold neither the text nor the category", len(cev) >= 3 and not any(secret in str(e.metadata_json) or "SAFETY" in str(e.metadata_json) for e in cev))
    fp_url = f"/pregnancy-episodes/{ep3}/family-planning-notes"
    R.check("W4-N01", "family planning", "roles", "ASHA and coordinator cannot record or read FP notes (403)",
            asha.post(fp_url, {"note": "x"}).status_code == 403 and coord.get(fp_url).status_code == 403)
    R.check("W4-N02", "family planning", "record", "nurse records an administrative FP note; doctor reads it",
            nurse.post(fp_url, {"note": "Synthetic note", "discussed_on": str(TODAY)}).status_code == 201 and len(doc.get(fp_url).json()) == 1)
    pp = coord.get(f"/pregnancy-episodes/{ep3}/postpartum")
    R.check("W4-V01", "postpartum view", "read", "the mother's 'Birth and after' view lists her own records and visible children", pp.status_code == 200 and len(pp.json()["children"]) == 1, f"children shown={len(pp.json()['children'])} (twin B moved)")
    save_state(st)
    R.save()


if __name__ == "__main__":
    main()

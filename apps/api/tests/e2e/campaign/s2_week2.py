"""Section 2 (Week 2): dating, care plan, appointments, tasks, reports
(investigations + files), observations, prescriptions, local contacts,
referrals, next action, birth plan, urgent help, caregiver grants, handover,
initial assessment / risk status, care team. Synthetic data only; no clinical
values are interpreted (all values are placeholders)."""

import uuid
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select

from tests.e2e.campaign.core import Results, User, anon, db, init, load_state, save_state, short

TODAY = date.today()
# A minimal synthetic PDF (no content) for upload tests.
PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"


def main() -> None:
    init()
    R = Results("s2_week2")
    st = load_state()
    U = st["users"]
    coord, doc, nurse, asha = User("coordinator1"), User("doctor1"), User("nurse1"), User("asha1")
    bco, a2c = User(U["bcoordv"]), User(U["a2coordv"])
    ep, person = st["m1_episode"], st["m1_person"]

    # --- dating ---------------------------------------------------------------------------------
    dt = coord.get(f"/pregnancy-episodes/{ep}/dating")
    R.check("W2-T01", "dating", "read", "dating history readable", dt.status_code == 200, short(dt))
    cur = dt.json()["current"]
    R.check("W2-T02", "dating", "provisional", "registration created a PROVISIONAL dating entry", cur is not None and cur["state"] == "PROVISIONAL", str(cur and cur["state"]))
    conf_a = asha.post(f"/pregnancy-episodes/{ep}/dating/confirm", {"dating_id": cur["id"], "expected_version": cur["version"]})
    R.check("W2-T03", "dating", "roles", "ASHA cannot confirm dating (clinician only)", conf_a.status_code == 403, short(conf_a))
    conf = doc.post(f"/pregnancy-episodes/{ep}/dating/confirm", {"dating_id": cur["id"], "expected_version": cur["version"]})
    R.check("W2-T04", "dating", "confirm", "doctor confirms dating", conf.status_code == 200 and conf.json()["state"] == "CONFIRMED", short(conf))
    corr = doc.post(f"/pregnancy-episodes/{ep}/dating/correct", {"lmp_date": str(TODAY - timedelta(weeks=21)), "precision": "EXACT",
                                                                   "evidence": "SCAN_REPORT", "expected_version": conf.json()["version"]})
    R.check("W2-T05", "dating", "correct", "doctor corrects dating; earlier entry kept as history", corr.status_code == 201 and len(coord.get(f"/pregnancy-episodes/{ep}/dating").json()["history"]) >= 2, short(corr))

    # --- care plan -> appointments + tasks -----------------------------------------------------------
    tpls = coord.get("/care-plan-templates").json()
    R.check("W2-P01", "care plan", "templates", "only the synthetic placeholder template is available (D05 approved template not loaded)",
            len(tpls) == 1 and "PLACEHOLDER" in tpls[0]["name"], f"{[t['name'] for t in tpls]}")
    pub_c = coord.post(f"/pregnancy-episodes/{ep}/care-plan", {"template_id": tpls[0]["id"]})
    R.check("W2-P02", "care plan", "roles", "coordinator cannot publish a care plan (clinician only)", pub_c.status_code == 403, short(pub_c))
    pub = doc.post(f"/pregnancy-episodes/{ep}/care-plan", {"template_id": tpls[0]["id"]})
    R.check("W2-P03", "care plan", "publish", "doctor publishes the plan", pub.status_code == 201, short(pub))
    appts = coord.get(f"/pregnancy-episodes/{ep}/appointments").json()
    tasks = coord.get(f"/pregnancy-episodes/{ep}/tasks").json()
    R.check("W2-P04", "care plan", "generation", "publishing created appointments (visits) and tasks (non-visit items)", len(appts) >= 1 and len(tasks) >= 1, f"{len(appts)} appts, {len(tasks)} tasks")
    R.check("W2-P05", "care plan", "isolation", "another organisation cannot read the plan (404)", bco.get(f"/pregnancy-episodes/{ep}/care-plan").status_code == 404)

    # --- appointments ---------------------------------------------------------------------------------
    a1 = appts[0]
    when = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
    c1 = coord.post(f"/appointments/{a1['id']}/transition", {"to": "CONFIRMED", "expected_version": a1["version"], "confirmed_for": when})
    R.check("W2-V01", "appointments", "confirm", "confirm an appointment with an actual date/time", c1.status_code == 200 and c1.json()["status"] == "CONFIRMED", short(c1))
    stale = coord.post(f"/appointments/{a1['id']}/transition", {"to": "ATTENDED", "expected_version": a1["version"]})
    R.check("W2-V02", "appointments", "concurrency", "a stale version is refused (409)", stale.status_code == 409)
    fam = coord.post(f"/appointments/{a1['id']}/family-report", {"expected_version": c1.json()["version"], "report": "DONE"})
    a1now = next(x for x in coord.get(f"/pregnancy-episodes/{ep}/appointments").json() if x["id"] == a1["id"])
    with db() as s_:
        from app.models.care import Appointment as _Ap

        _row = s_.get(_Ap, uuid.UUID(a1["id"]))
        fr_db = _row.family_report.value if _row.family_report else None
    R.check("W2-V03", "appointments", "family report", "family report stored separately (DB) while the staff status stays CONFIRMED; shown via next-action",
            fam.status_code == 200 and a1now["status"] == "CONFIRMED" and fr_db == "DONE", short(fam) + f" status={a1now['status']} family_report(DB)={fr_db}")
    missed = coord.post(f"/appointments/{a1['id']}/transition", {"to": "MISSED", "expected_version": a1now["version"]})
    R.check("W2-V04", "appointments", "missed", "mark missed", missed.status_code == 200, short(missed))
    t_after = coord.get(f"/pregnancy-episodes/{ep}/tasks").json()
    fu = [t for t in t_after if t["kind"] == "FOLLOW_UP_MISSED_VISIT" and t["source_appointment_id"] == a1["id"]]
    R.check("W2-V05", "appointments", "missed", "a missed visit creates exactly one follow-up task", len(fu) == 1, f"{len(fu)} tasks")
    again = coord.post(f"/appointments/{a1['id']}/transition", {"to": "MISSED", "expected_version": missed.json()["version"]})
    R.check("W2-V06", "appointments", "transitions", "MISSED -> MISSED is refused (409); no second task", again.status_code == 409 and
            len([t for t in coord.get(f"/pregnancy-episodes/{ep}/tasks").json() if t["kind"] == "FOLLOW_UP_MISSED_VISIT"]) == 1, short(again))
    resch = coord.post(f"/appointments/{a1['id']}/reschedule", {"expected_version": missed.json()["version"], "requested_for": str(TODAY + timedelta(days=5))})
    R.check("W2-V07", "appointments", "reschedule", "reschedule creates a successor appointment", resch.status_code == 201, short(resch))
    resch2 = coord.post(f"/appointments/{a1['id']}/reschedule", {"expected_version": missed.json()["version"], "requested_for": str(TODAY + timedelta(days=6))})
    R.check("W2-V08", "appointments", "reschedule", "a second reschedule of the same appointment is refused (one successor)", resch2.status_code in (409,), short(resch2))
    xs = bco.post(f"/appointments/{a1['id']}/transition", {"to": "CANCELLED", "expected_version": 1})
    R.check("W2-V09", "appointments", "isolation", "another organisation cannot change the appointment (404)", xs.status_code == 404)

    # --- tasks ----------------------------------------------------------------------------------------
    t = fu[0]
    asha_id = asha.id
    ab = coord.post(f"/tasks/{t['id']}/assign", {"expected_version": t["version"], "owner_staff_user_id": st["ids"]["a2nursev"]})
    R.check("W2-K01", "tasks", "assign", "owner must work at the task's facility (422)", ab.status_code == 422, short(ab))
    same = coord.post(f"/tasks/{t['id']}/assign", {"expected_version": t["version"], "owner_staff_user_id": asha_id, "backup_staff_user_id": asha_id})
    R.check("W2-K02", "tasks", "assign", "backup must differ from owner (422)", same.status_code == 422, short(same))
    asg = coord.post(f"/tasks/{t['id']}/assign", {"expected_version": t["version"], "owner_staff_user_id": asha_id, "backup_staff_user_id": nurse.id})
    R.check("W2-K03", "tasks", "assign", "assign owner + backup", asg.status_code == 200 and asg.json()["owner_staff_user_id"] == asha_id, short(asg))
    mine = asha.get("/tasks", mine=True).json()
    R.check("W2-K04", "tasks", "worklist", "the task appears in the owner's 'mine' worklist", any(x["id"] == t["id"] for x in mine))
    att = asha.post(f"/tasks/{t['id']}/attempt", {"expected_version": asg.json()["version"], "awaiting_patient": True, "barrier": "TRAVEL"})
    R.check("W2-K05", "tasks", "attempt", "record an attempt with a barrier (awaiting patient)", att.status_code == 200 and att.json()["status"] == "AWAITING_PATIENT", short(att))
    cl = asha.post(f"/tasks/{t['id']}/close", {"expected_version": att.json()["version"], "outcome": "UNREACHABLE", "closure_reason": "COULD_NOT_REACH"})
    R.check("W2-K06", "tasks", "close", "close with a distinct outcome (UNREACHABLE)", cl.status_code == 200 and cl.json()["outcome"] == "UNREACHABLE", short(cl))
    cl2 = asha.post(f"/tasks/{t['id']}/close", {"expected_version": cl.json()["version"], "outcome": "DONE", "closure_reason": "DONE_AS_PLANNED"})
    R.check("W2-K07", "tasks", "transitions", "closing a closed task is refused (409)", cl2.status_code == 409, short(cl2))
    R.check("W2-K08", "tasks", "isolation", "facility A2 cannot act on facility A's task (404)",
            a2c.post(f"/tasks/{t['id']}/attempt", {"expected_version": 1}).status_code == 404)
    with db() as s:
        from app.models.care import CareTask

        row = s.get(CareTask, uuid.UUID(t["id"]))
        R.check("W2-K09", "tasks", "persistence", "DB: closure recorded with outcome, reason and closed_at", row.closed_at is not None and row.closure_reason == "COULD_NOT_REACH")

    # --- files + investigations (reports) --------------------------------------------------------------
    up = coord.raw().post("/files", params={"subject_person_id": person, "filename": "synthetic-report.pdf"}, content=PDF,
                          headers={"Content-Type": "application/pdf", "X-MatriSathi-Client": "web"})
    R.check("W2-F01", "files", "upload", "upload a synthetic PDF for the mother", up.status_code == 201, short(up))
    fid = up.json()["id"] if up.status_code == 201 else None
    bad = coord.raw().post("/files", params={"subject_person_id": person}, content=b"plain text", headers={"Content-Type": "text/plain", "X-MatriSathi-Client": "web"})
    R.check("W2-F02", "files", "validation", "a non-PDF/JPEG/PNG upload is refused (415)", bad.status_code == 415, short(bad))
    if fid:
        dl = coord.raw().get(f"/files/{fid}")
        R.check("W2-F03", "files", "download", "download returns the same bytes", dl.status_code == 200 and dl.content == PDF)
        R.check("W2-F04", "files", "isolation", "another organisation cannot download it (404)", bco.raw().get(f"/files/{fid}").status_code == 404)
    inv = coord.post(f"/pregnancy-episodes/{ep}/investigations", {"name": "Synthetic test (placeholder)", "source": "ORDERED_HERE", "requested_on": str(TODAY)})
    R.check("W2-I01", "reports", "request", "request an investigation", inv.status_code == 201, short(inv))
    iv = inv.json()
    rec = coord.post(f"/investigations/{iv['id']}/received", {"expected_version": iv["version"], "file_id": fid})
    R.check("W2-I02", "reports", "received", "record the report received with its file", rec.status_code == 200 and rec.json()["status"] == "RECEIVED", short(rec))
    rv_n = nurse.post(f"/investigations/{iv['id']}/reviewed", {"expected_version": rec.json()["version"]})
    R.check("W2-I03", "reports", "roles", "nurse cannot mark a report reviewed (clinician only)", rv_n.status_code == 403, short(rv_n))
    rv = doc.post(f"/investigations/{iv['id']}/reviewed", {"expected_version": rec.json()["version"]})
    R.check("W2-I04", "reports", "review", "doctor marks the report reviewed", rv.status_code == 200 and rv.json()["status"] == "REVIEWED", short(rv))
    bogus = coord.post(f"/investigations/{iv['id']}/teleported", {"expected_version": 1})
    R.check("W2-I05", "reports", "validation", "an unknown step is refused (404/422)", bogus.status_code in (404, 422), short(bogus))

    # --- observations -------------------------------------------------------------------------------------
    ob = asha.post(f"/pregnancy-episodes/{ep}/observations", {"kind": "MEASUREMENT", "name": "Weight", "value_text": "55", "unit": "kg", "source": "MEASURED_HERE", "observed_on": str(TODAY)})
    R.check("W2-B01", "observations", "record", "record a raw measurement (stored as text, not interpreted)", ob.status_code == 201, short(ob))
    cf = asha.post(f"/pregnancy-episodes/{ep}/observations", {"kind": "CLINICIAN_FINDING", "name": "Synthetic finding", "value_text": "x", "source": "MEASURED_HERE"})
    R.check("W2-B02", "observations", "roles", "ASHA cannot enter a clinician finding (403)", cf.status_code == 403, short(cf))
    oc = asha.post(f"/observations/{ob.json()['id']}/correct", {"kind": "MEASUREMENT", "name": "Weight", "value_text": "56", "unit": "kg", "source": "MEASURED_HERE",
                                                                 "expected_version": ob.json()["version"], "correction_reason": "TYPING_ERROR"})
    R.check("W2-B03", "observations", "correct", "correction supersedes; the original value is kept", oc.status_code == 201, short(oc))
    with db() as s:
        from app.models.records import Observation

        rows = s.execute(select(Observation).where(Observation.episode_id == uuid.UUID(ep), Observation.name == "Weight")).scalars().all()
        R.check("W2-B04", "observations", "persistence", "DB: both values exist; the old one is superseded", len(rows) == 2 and sum(1 for r in rows if r.superseded_at) == 1)

    # --- prescriptions -------------------------------------------------------------------------------------
    pr = coord.post(f"/pregnancy-episodes/{ep}/prescriptions", {"source": "PAPER_PRESCRIPTION", "source_file_id": fid, "issued_on": str(TODAY)})
    R.check("W2-X01", "prescriptions", "record", "record a prescription from a document (unreviewed)", pr.status_code == 201 and pr.json()["instruction_status"] == "UNREVIEWED", short(pr))
    pn = nurse.post(f"/prescriptions/{pr.json()['id']}/review", {"expected_version": pr.json()["version"], "decision": "CONFIRMED", "confirmed_instruction": "Synthetic instruction"})
    R.check("W2-X02", "prescriptions", "roles", "nurse cannot transcribe/confirm (clinician only)", pn.status_code == 403, short(pn))
    bad_r = doc.post(f"/prescriptions/{pr.json()['id']}/review", {"expected_version": pr.json()["version"], "decision": "UNCLEAR", "confirmed_instruction": "x"})
    R.check("W2-X03", "prescriptions", "validation", "UNCLEAR with instruction text is refused (422)", bad_r.status_code == 422, short(bad_r))
    pu = doc.post(f"/prescriptions/{pr.json()['id']}/review", {"expected_version": pr.json()["version"], "decision": "UNCLEAR"})
    R.check("W2-X04", "prescriptions", "review", "doctor flags UNCLEAR; review work is opened", pu.status_code == 200 and pu.json()["instruction_status"] == "UNCLEAR", short(pu))

    # --- local contacts + referrals -----------------------------------------------------------------------
    lc = coord.post("/local-contacts", {"facility_id": st["fac_a"], "service_type": "REFERRAL_HOSPITAL", "name": "Synthetic District Hospital", "phone": "+910000000777"})
    R.check("W2-L01", "local contacts", "create", "create a local service contact", lc.status_code == 201, short(lc))
    lv = coord.post(f"/local-contacts/{lc.json()['id']}/verify", {"expected_version": lc.json()["version"]})
    R.check("W2-L02", "local contacts", "verify", "verify the contact", lv.status_code == 200, short(lv))
    R.check("W2-L03", "local contacts", "isolation", "another organisation's list does not include it",
            all(x["id"] != lc.json()["id"] for x in bco.get("/local-contacts", facility_id=st["fac_b"]).json()))
    rn = nurse.post(f"/pregnancy-episodes/{ep}/referrals", {"destination_contact_id": lc.json()["id"], "urgency": "ROUTINE"})
    R.check("W2-E01", "referrals", "roles", "nurse cannot create a referral (clinician chooses destination/urgency)", rn.status_code == 403, short(rn))
    rf = doc.post(f"/pregnancy-episodes/{ep}/referrals", {"destination_contact_id": lc.json()["id"], "urgency": "SOON", "clinician_instruction": "Synthetic instruction", "owner_staff_user_id": coord.id})
    R.check("W2-E02", "referrals", "create", "doctor creates a referral with an owner", rf.status_code == 201 and rf.json()["status"] == "SENT", short(rf))
    r = rf.json()
    skip = coord.post(f"/referrals/{r['id']}/step", {"expected_version": r["version"], "to": "FOLLOW_UP_COMPLETED"})
    R.check("W2-E03", "referrals", "transitions", "skipping to FOLLOW_UP_COMPLETED is refused (409)", skip.status_code == 409, short(skip))
    s1 = coord.post(f"/referrals/{r['id']}/step", {"expected_version": r["version"], "to": "CONTACTED"})
    s2 = coord.post(f"/referrals/{r['id']}/step", {"expected_version": s1.json()["version"], "to": "ATTENDED", "attended_on": str(TODAY)})
    s3 = coord.post(f"/referrals/{r['id']}/step", {"expected_version": s2.json()["version"], "to": "ADVICE_RECEIVED", "advice_file_id": fid})
    R.check("W2-E04", "referrals", "lifecycle", "SENT -> CONTACTED -> ATTENDED -> ADVICE_RECEIVED", (s1.status_code, s2.status_code, s3.status_code) == (200, 200, 200), f"{s1.status_code},{s2.status_code},{s3.status_code}")
    adv_tasks = [x for x in coord.get(f"/pregnancy-episodes/{ep}/tasks").json() if x["status"] in ("NEW", "ASSIGNED")]
    R.check("W2-E05", "referrals", "follow-up", "returned advice opens follow-up work", len(adv_tasks) >= 1, f"{len(adv_tasks)} open tasks")
    noreason = coord.post(f"/referrals/{r['id']}/step", {"expected_version": s3.json()["version"], "to": "CLOSED"})
    R.check("W2-E06", "referrals", "validation", "closing without a reason is refused (422)", noreason.status_code == 422, short(noreason))
    done = coord.post(f"/referrals/{r['id']}/step", {"expected_version": s3.json()["version"], "to": "FOLLOW_UP_COMPLETED"})
    R.check("W2-E07", "referrals", "lifecycle", "follow-up completed", done.status_code == 200, short(done))

    # --- next action, birth plan, urgent help ---------------------------------------------------------------
    na = coord.get(f"/pregnancy-episodes/{ep}/next-action")
    R.check("W2-N01", "next action", "read", "next-action loads (one next step, no clinical advice)", na.status_code == 200, short(na))
    R.check("W2-N02", "next action", "isolation", "another organisation cannot read it (404)", bco.get(f"/pregnancy-episodes/{ep}/next-action").status_code == 404)
    bp = coord.get(f"/pregnancy-episodes/{ep}/birth-plan")
    R.check("W2-H01", "birth plan", "read", "birth plan loads", bp.status_code == 200, short(bp))
    bpv = bp.json().get("version", 0) if bp.status_code == 200 and bp.json() else 0
    put = coord.put(f"/pregnancy-episodes/{ep}/birth-plan", {"expected_version": bpv, "chosen_birth_place_note": "Synthetic place", "companion_name": "Synthetic Companion",
                                                              "transport_arrangement": "Synthetic transport", "referral_site_contact_id": lc.json()["id"]})
    R.check("W2-H02", "birth plan", "roles", "coordinator cannot choose the referral site (clinician only)", put.status_code == 403, short(put))
    put = coord.put(f"/pregnancy-episodes/{ep}/birth-plan", {"expected_version": bpv, "chosen_birth_place_note": "Synthetic place", "companion_name": "Synthetic Companion",
                                                              "transport_arrangement": "Synthetic transport"})
    R.check("W2-H03", "birth plan", "edit", "coordinator records place, companion and transport", put.status_code == 200, short(put))
    ver = coord.post(f"/pregnancy-episodes/{ep}/birth-plan/verify", {"expected_version": put.json()["version"]}) if put.status_code == 200 else put
    R.check("W2-H04", "birth plan", "verify", "staff verify the plan with the family", ver.status_code == 200, short(ver))
    fr = coord.post(f"/pregnancy-episodes/{ep}/birth-plan/family-report", {"expected_version": ver.json()["version"], "report": "NEED_HELP", "barrier": "TRAVEL"}) if ver.status_code == 200 else ver
    R.check("W2-H05", "birth plan", "family report", "family 'need help' report recorded", fr.status_code in (200, 201), short(fr))
    uh = anon().get(f"/public/urgent-help/{st['fac_a']}")
    R.add("W2-H06", "urgent help", "public", "public urgent-help page by facility (no sign-in)",
          "PASS" if uh.status_code == 200 else "BLOCKED", short(uh) + ("" if uh.status_code == 200 else " — approved D05 urgent content is not loaded in this database"))
    R.check("W2-H07", "urgent help", "privacy", "public urgent help never returns patient data", "Synthetic Verify" not in uh.text)

    # --- caregiver grants (W2-A2, D07 option 3) --------------------------------------------------------------
    cg_p = coord.post("/people", {"full_name": f"Synthetic Caregiver {st['tag']}", "facility_id": st["fac_a"], "phone": "+919000990001", "age_precision": "UNKNOWN"})
    nocons = coord.post(f"/people/{person}/caregiver-grants", {"grantee_person_id": cg_p.json()["id"], "scopes": ["NEXT_ACTION"], "verification_method": "IN_PERSON_DOCUMENT", "consent_confirmed": False})
    R.check("W2-C01", "caregiver", "consent", "a grant without the mother's consent is refused", nocons.status_code in (409, 422), short(nocons))
    g = coord.post(f"/people/{person}/caregiver-grants", {"grantee_person_id": cg_p.json()["id"], "scopes": ["NEXT_ACTION", "REMINDERS"], "verification_method": "IN_PERSON_DOCUMENT", "consent_confirmed": True})
    R.check("W2-C02", "caregiver", "grant", "staff record a caregiver grant with consent and verification", g.status_code == 201, short(g))
    if g.status_code == 201:
        rvk = coord.post(f"/caregiver-grants/{g.json()['id']}/revoke", {"expected_version": g.json()["version"], "reason": "SAFETY_CONCERN"})
        R.check("W2-C03", "caregiver", "revoke", "revoke with a reason; grant kept as history", rvk.status_code == 200 and rvk.json()["revoked_at"], short(rvk))
    R.check("W2-C04", "caregiver", "isolation", "another organisation cannot list the grants (404)", bco.get(f"/people/{person}/caregiver-grants").status_code == 404)

    # --- registration redesign: assessment, risk, labs, care team ------------------------------------------------
    ia = nurse.put(f"/pregnancy-episodes/{ep}/initial-assessment", {"assessed_on": str(TODAY), "clinical_notes": "Synthetic note", "labs": [{"test": "HAEMOGLOBIN", "status": "PENDING"}]})
    R.check("W2-Z01", "assessment", "record", "nurse records the initial assessment", ia.status_code == 200, short(ia))
    ia_a = asha.put(f"/pregnancy-episodes/{ep}/initial-assessment", {"clinical_notes": "x", "labs": [], "expected_version": 1})
    R.check("W2-Z02", "assessment", "roles", "ASHA cannot record the clinical assessment (403)", ia_a.status_code == 403, short(ia_a))
    rk_n = nurse.post(f"/pregnancy-episodes/{ep}/risk-status", {"status": "FURTHER_EVALUATION"})
    rk = doc.post(f"/pregnancy-episodes/{ep}/risk-status", {"status": "FURTHER_EVALUATION", "note": "Synthetic"})
    R.check("W2-Z03", "assessment", "risk", "only a doctor records a risk status (recorded, never computed)", rk_n.status_code == 403 and rk.status_code == 200, f"{rk_n.status_code}/{rk.status_code}")
    labs = doc.get(f"/pregnancy-episodes/{ep}/registration").json()["labs"]
    if labs:
        lu = nurse.post(f"/lab-tests/{labs[0]['id']}/update", {"expected_version": labs[0]["version"], "status": "COMPLETED", "result_text": "Synthetic result", "verify": True})
        R.check("W2-Z04", "assessment", "labs", "lab result completed and verified", lu.status_code == 200 and lu.json()["verified_at"], short(lu))
    summ = doc.get(f"/pregnancy-episodes/{ep}/registration").json()
    ca = coord.put(f"/pregnancy-episodes/{ep}/care-assignment", {"expected_version": (summ["assignment"] or {}).get("version", 0), "asha_staff_user_id": st["ids"]["disabledv"]})
    R.check("W2-Z05", "care team", "disabled", "a disabled account cannot join the care team (422)", ca.status_code == 422, short(ca))
    ca2 = coord.put(f"/pregnancy-episodes/{ep}/care-assignment", {"expected_version": (summ["assignment"] or {}).get("version", 0), "asha_staff_user_id": asha_id, "doctor_staff_user_id": doc.id})
    R.check("W2-Z06", "care team", "assign", "assign ASHA and doctor (active, at the facility, fitting role)", ca2.status_code == 200, short(ca2))

    # --- handover -----------------------------------------------------------------------------------------------
    open_t = [x for x in coord.get(f"/pregnancy-episodes/{ep}/tasks").json() if x["status"] in ("NEW", "ASSIGNED")]
    if open_t:
        coord.post(f"/tasks/{open_t[0]['id']}/assign", {"expected_version": open_t[0]["version"], "owner_staff_user_id": asha_id})
    hv = coord.post(f"/facilities/{st['fac_a']}/handover", {"from_staff_user_id": asha_id, "to_staff_user_id": st["ids"]["asha2v"], "reason": "ON_LEAVE", "include_backup": True})
    R.check("W2-W01", "handover", "move work", "coordinator hands an unavailable worker's open work to another", hv.status_code == 200 and hv.json()["owner_moved"] >= 1, short(hv) + f" {hv.json() if hv.status_code == 200 else ''}")
    hv_b = coord.post(f"/facilities/{st['fac_a']}/handover", {"from_staff_user_id": st["ids"]["asha2v"], "to_staff_user_id": st["ids"]["a2nursev"], "reason": "ON_LEAVE", "include_backup": False})
    R.check("W2-W02", "handover", "validation", "handover to someone who does not work here is refused", hv_b.status_code in (404, 409, 422), short(hv_b))
    save_state(st)
    R.save()


if __name__ == "__main__":
    main()

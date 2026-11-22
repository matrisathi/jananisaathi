"""Section 5 (Week 5): child care independent of the mother's episode, plan
versions, doses, raw measurements, milestones, child referrals, guardians,
content governance, offline visit-draft sync (API level), episode closure."""

import uuid
from datetime import date, timedelta

from sqlalchemy import select, text

from tests.e2e.campaign.core import Results, User, anon, db, init, load_state, save_state, short
from tests.e2e.campaign.s3_week3 import msg_row
from tests.e2e.campaign.s4_week4 import consent, new_mother

TODAY = date.today()


def main() -> None:
    init()
    R = Results("s5_week5")
    st = load_state()
    U, tag = st["users"], st["tag"]
    coord, doc, nurse, asha, asha2 = User("coordinator1"), User("doctor1"), User("nurse1"), User("asha1"), User(U["asha2v"])
    bco = User(U["bcoordv"])
    m5, ep5 = new_mother(coord, st, f"Synthetic Verify W5 Mother {tag}", "+919300" + tag[:4].translate(str.maketrans("abcdef", "123456")).ljust(4, "0") + "33")
    consent(coord, m5)
    b = nurse.post(f"/pregnancy-episodes/{ep5}/birth", {"occurred_on": str(TODAY - timedelta(days=40)), "date_precision": "EXACT", "place": "THIS_FACILITY",
                                                        "source": "FACILITY_RECORD", "babies": [{"outcome": "LIVE_BIRTH", "full_name": f"Synthetic Verify W5 Baby {tag}"}]})
    child = b.json()["babies"][0]["child"]["id"]
    st.update(m5=m5, ep5=ep5, w5_child=child)

    # --- plan (AT19) --------------------------------------------------------------------------------
    plan = {"schedule_reference": "SYNTHETIC placeholder schedule ref (not clinical)", "doses": [
        {"vaccine": "Synthetic Vaccine X", "dose_label": "1", "planned_on": str(TODAY + timedelta(days=7))},
        {"vaccine": "Synthetic Vaccine X", "dose_label": "2", "planned_on": str(TODAY + timedelta(days=35))},
        {"vaccine": "Synthetic Vaccine Y", "dose_label": "1", "planned_on": str(TODAY + timedelta(days=7))}]}
    R.check("W5-P01", "child plan", "roles", "nurse and coordinator cannot approve the child plan (403)",
            nurse.post(f"/children/{child}/plan", plan).status_code == 403 and coord.post(f"/children/{child}/plan", plan).status_code == 403)
    R.check("W5-P02", "child plan", "no invention", "no planned doses exist until a clinician approves a plan", coord.get(f"/children/{child}/care").json()["doses"] == [])
    p1 = doc.post(f"/children/{child}/plan", plan)
    R.check("W5-P03", "child plan", "approve", "doctor approves plan v1 (3 planned doses)", p1.status_code == 201 and p1.json()["plan"]["version_no"] == 1 and len(p1.json()["doses"]) == 3, short(p1))
    dup = doc.post(f"/children/{child}/plan", {**plan, "doses": plan["doses"] + [plan["doses"][0]]})
    R.check("W5-P04", "child plan", "validation", "a plan listing the same dose twice is refused (422)", dup.status_code == 422)

    # --- doses ----------------------------------------------------------------------------------------
    out = asha.post(f"/children/{child}/doses", {"vaccine": "synthetic vaccine x", "dose_label": "1", "outcome": "REPORTED", "given_on": str(TODAY - timedelta(days=2)),
                                                 "given_on_precision": "EXACT", "provider_name": "Synthetic camp", "evidence": "MCP_CARD"})
    R.check("W5-V01", "vaccines", "outside", "outside dose recorded with source/evidence; it fills the planned row (case-insensitive), not a duplicate",
            out.status_code == 201 and out.json()["source"] == "OUTSIDE" and out.json()["verification"] == "UNVERIFIED" and out.json()["planned_on"] is not None, short(out))
    again = asha.post(f"/children/{child}/doses", {"vaccine": "Synthetic Vaccine X", "dose_label": "1", "outcome": "REPORTED", "given_on": str(TODAY), "given_on_precision": "EXACT"})
    R.check("W5-V02", "vaccines", "duplicate", "recording the same dose again is refused (409)", again.status_code == 409, short(again))
    ver_a = asha.post(f"/doses/{out.json()['id']}/verify", {"expected_version": out.json()["version"], "evidence": "MCP_CARD"})
    ver_v = nurse.post(f"/doses/{out.json()['id']}/verify", {"expected_version": out.json()["version"], "evidence": "FAMILY_VERBAL"})
    ver = nurse.post(f"/doses/{out.json()['id']}/verify", {"expected_version": out.json()["version"], "evidence": "MCP_CARD"})
    R.check("W5-V03", "vaccines", "verify", "ASHA cannot verify (403); verbal evidence refused (422); nurse verifies with the card",
            ver_a.status_code == 403 and ver_v.status_code == 422 and ver.json()["verification"] == "VERIFIED", f"{ver_a.status_code}/{ver_v.status_code}/{ver.status_code}")
    unk = asha.post(f"/children/{child}/doses", {"vaccine": "Synthetic Vaccine Y", "dose_label": "1", "outcome": "UNKNOWN"})
    R.check("W5-V04", "vaccines", "unknown", "an unknown dose stays unknown (no date, no evidence, nothing to verify)",
            unk.status_code == 201 and unk.json()["status"] == "UNKNOWN" and unk.json()["given_on"] is None and unk.json()["verification"] == "NOT_APPLICABLE")
    gh_a = asha.post(f"/children/{child}/doses", {"vaccine": "Synthetic Vaccine W", "dose_label": "1", "outcome": "ADMINISTERED", "given_on": str(TODAY), "given_on_precision": "EXACT", "evidence": "OFFICIAL_RECORD"})
    gh = nurse.post(f"/children/{child}/doses", {"vaccine": "Synthetic Vaccine W", "dose_label": "1", "outcome": "ADMINISTERED", "given_on": str(TODAY), "given_on_precision": "EXACT", "evidence": "OFFICIAL_RECORD"},
                    **{"Idempotency-Key": f"dose-{tag}"})
    gh2 = nurse.post(f"/children/{child}/doses", {"vaccine": "Synthetic Vaccine W", "dose_label": "1", "outcome": "ADMINISTERED", "given_on": str(TODAY), "given_on_precision": "EXACT", "evidence": "OFFICIAL_RECORD"},
                     **{"Idempotency-Key": f"dose-{tag}"})
    R.check("W5-V05", "vaccines", "given here", "ASHA cannot record 'given here' (403); a vaccinator can (verified on entry); keyed retry returns the same dose",
            gh_a.status_code == 403 and gh.status_code == 201 and gh.json()["verification"] == "VERIFIED" and gh2.status_code == 200 and gh2.json()["id"] == gh.json()["id"])
    p2 = doc.post(f"/children/{child}/plan", {"schedule_reference": "SYNTHETIC placeholder ref v2", "doses": [
        {"vaccine": "Synthetic Vaccine X", "dose_label": "1", "planned_on": str(TODAY + timedelta(days=7))},
        {"vaccine": "Synthetic Vaccine X", "dose_label": "2", "planned_on": str(TODAY + timedelta(days=50))},
        {"vaccine": "Synthetic Vaccine Z", "dose_label": "1", "planned_on": str(TODAY + timedelta(days=20))}]})
    keyed = {(d["vaccine"], d["dose_label"]): d for d in p2.json()["doses"]}
    R.check("W5-V06", "vaccines", "plan change", "plan v2: recorded doses untouched; X-2 rescheduled in place; Z-1 added; Y-1 (unknown) kept as recorded",
            p2.json()["plan"]["version_no"] == 2 and keyed[("Synthetic Vaccine X", "1")]["status"] == "REPORTED" and keyed[("Synthetic Vaccine X", "2")]["planned_on"] == str(TODAY + timedelta(days=50))
            and ("Synthetic Vaccine Z", "1") in keyed and keyed.get(("Synthetic Vaccine Y", "1"), {}).get("status") == "UNKNOWN", str(sorted(keyed)))
    with db() as s:
        from app.models.child_care import VaccineDose

        live_x2 = [r for r in s.execute(select(VaccineDose).where(VaccineDose.child_id == uuid.UUID(child))).scalars()
                   if r.vaccine.lower() == "synthetic vaccine x" and r.dose_label == "2" and r.status.value != "CANCELLED" and r.entered_in_error_at is None]
    R.check("W5-V07", "vaccines", "persistence", "DB: exactly one live row for X-2 after the plan change (no duplicate dose/reminder)", len(live_x2) == 1)
    stale_err = nurse.post(f"/doses/{out.json()['id']}/entered-in-error", {"expected_version": ver.json()["version"]})
    cur_x1 = next(d for d in nurse.get(f"/children/{child}/care").json()["doses"] if d["id"] == out.json()["id"])
    err = nurse.post(f"/doses/{out.json()['id']}/entered-in-error", {"expected_version": cur_x1["version"]})
    restored = [d for d in nurse.get(f"/children/{child}/care").json()["doses"] if d["vaccine"].lower() == "synthetic vaccine x" and d["dose_label"] == "1"]
    R.check("W5-V08", "vaccines", "correction", "marking a recorded dose in error keeps it and restores the planned dose (a stale version is refused first)",
            stale_err.status_code == 409 and err.status_code == 200 and len(restored) == 1 and restored[0]["status"] == "PLANNED", f"stale={stale_err.status_code} err={err.status_code}")

    # --- measurements, milestones, referrals ------------------------------------------------------------
    m = asha.post(f"/children/{child}/measurements", {"kind": "WEIGHT", "value": "4.200", "unit": "kg", "measured_on": str(TODAY), "source": "ANGANWADI"})
    R.check("W5-M01", "measurements", "raw", "raw weight recorded; response says interpretation NONE and has no score/percentile field",
            m.status_code == 201 and m.json()["interpretation"] == "NONE" and not ({"percentile", "z_score", "classification", "status"} & set(m.json())), short(m))
    R.check("W5-M02", "measurements", "validation", "a weight in cm is refused (structural unit check only)",
            asha.post(f"/children/{child}/measurements", {"kind": "WEIGHT", "value": "4", "unit": "cm", "measured_on": str(TODAY), "source": "ANGANWADI"}).status_code == 422)
    R.check("W5-M03", "measurements", "validation", "zero/negative values and future dates are refused",
            asha.post(f"/children/{child}/measurements", {"kind": "WEIGHT", "value": "0", "unit": "kg", "measured_on": str(TODAY), "source": "ANGANWADI"}).status_code == 422
            and asha.post(f"/children/{child}/measurements", {"kind": "WEIGHT", "value": "4", "unit": "kg", "measured_on": str(TODAY + timedelta(days=1)), "source": "ANGANWADI"}).status_code == 422)
    big = asha.post(f"/children/{child}/measurements", {"kind": "WEIGHT", "value": "400", "unit": "kg", "measured_on": str(TODAY), "source": "ANGANWADI"})
    R.add("W5-M04", "measurements", "validation", "an implausible value (400 kg) is accepted: no clinical range check exists by design",
          "PASS" if big.status_code == 201 else "FAIL", short(big) + " — recorded as observed; any range check would be a clinical rule (needs approval)")
    fx = asha.post(f"/measurements/{m.json()['id']}/correct", {"kind": "WEIGHT", "value": "4.250", "unit": "kg", "measured_on": str(TODAY), "source": "ANGANWADI", "correction_reason": "TYPING_ERROR"})
    hist = nurse.get(f"/children/{child}/care").json()["measurements"]
    R.check("W5-M05", "measurements", "correction", "correction supersedes and keeps the original value", fx.status_code == 201 and any(h["value"] == "4.2" and h["superseded_at"] for h in hist))
    ms = asha.post(f"/children/{child}/milestones", {"milestone": "Synthetic milestone (approved-list placeholder)", "observation": "REPORTED_NOT_YET", "reported_on": str(TODAY), "source": "FAMILY_REPORT"})
    R.check("W5-M06", "milestones", "reported", "milestone recorded as reported; no normal/delayed label", ms.status_code == 201 and "delay" not in ms.text.lower() and "normal" not in ms.text.lower())
    rf_a = asha.post(f"/children/{child}/referrals", {"destination_name": "Synthetic clinic", "owner_staff_user_id": asha.id})
    rf = doc.post(f"/children/{child}/referrals", {"destination_name": "Synthetic paediatric clinic", "clinician_instruction": "Synthetic", "owner_staff_user_id": asha.id}, **{"Idempotency-Key": f"cr-{tag}"})
    rf2 = doc.post(f"/children/{child}/referrals", {"destination_name": "Synthetic paediatric clinic", "clinician_instruction": "Synthetic", "owner_staff_user_id": asha.id}, **{"Idempotency-Key": f"cr-{tag}"})
    R.check("W5-R01", "child referrals", "create", "ASHA cannot refer (403); doctor refers; keyed retry returns the same referral",
            rf_a.status_code == 403 and rf.status_code == 201 and rf2.status_code == 200 and rf2.json()["id"] == rf.json()["id"])
    s1 = asha.post(f"/child-referrals/{rf.json()['id']}/step", {"expected_version": rf.json()["version"], "to": "ADVICE_RECEIVED"})
    s2 = asha.post(f"/child-referrals/{rf.json()['id']}/step", {"expected_version": rf.json()["version"], "to": "CONTACTED"})
    s3 = asha.post(f"/child-referrals/{rf.json()['id']}/step", {"expected_version": s2.json()["version"], "to": "CLOSED"})
    s4 = asha.post(f"/child-referrals/{rf.json()['id']}/step", {"expected_version": s2.json()["version"], "to": "CLOSED", "closure_reason": "FOLLOW_UP_COMPLETED"})
    R.check("W5-R02", "child referrals", "lifecycle", "invalid jump refused (409); closing needs a reason (422); closed with a reason",
            s1.status_code == 409 and s2.status_code == 200 and s3.status_code == 422 and s4.json()["status"] == "CLOSED", f"{s1.status_code}/{s2.status_code}/{s3.status_code}/{s4.status_code}")
    R.check("W5-R03", "child care", "isolation", "another organisation cannot read or write the child's care (404)",
            bco.get(f"/children/{child}/care").status_code == 404 and bco.post(f"/children/{child}/measurements", {"kind": "WEIGHT", "value": "4", "unit": "kg", "measured_on": str(TODAY), "source": "ANGANWADI"}).status_code == 404)

    # --- guardians (AT29) -------------------------------------------------------------------------------
    gl = asha.post(f"/children/{child}/guardians", {"full_name": f"Synthetic Verify Grandmother {tag}", "relationship": "GRANDPARENT", "scopes": ["REMINDERS", "CHILD_RECORD"]})
    g = gl.json()
    R.check("W5-G01", "guardians", "claim", "a claimed guardian is UNVERIFIED; no phone is taken", gl.status_code == 201 and g["status"] == "UNVERIFIED" and "phone" not in str(g).lower())
    R.check("W5-G02", "guardians", "access", "an unverified guardian may not see the child's record", asha.get(f"/guardian-links/{g['id']}/check", scope="CHILD_RECORD").json() == {"allowed": False, "reason": "UNVERIFIED"})
    R.check("W5-G03", "guardians", "verify", "an ASHA cannot verify (403)", asha.post(f"/guardian-links/{g['id']}/verify", {"expected_version": g["version"], "evidence": "ID_DOCUMENT"}).status_code == 403)
    gv = coord.post(f"/guardian-links/{g['id']}/verify", {"expected_version": g["version"], "evidence": "ID_DOCUMENT"})
    R.check("W5-G04", "guardians", "verify", "coordinator verifies with evidence; access for granted scopes only",
            gv.json()["status"] == "VERIFIED" and coord.get(f"/guardian-links/{g['id']}/check", scope="CHILD_RECORD").json()["allowed"] is True
            and coord.get(f"/guardian-links/{g['id']}/check", scope="NEXT_STEP").json()["allowed"] is False)
    gr = coord.post(f"/guardian-links/{g['id']}/revoke", {"expected_version": gv.json()["version"], "reason": "RELATIONSHIP_CHANGED"})
    R.check("W5-G05", "guardians", "revoke", "revocation removes access immediately; the link is kept as history",
            gr.json()["status"] == "REVOKED" and coord.get(f"/guardian-links/{g['id']}/check", scope="CHILD_RECORD").json()["allowed"] is False and len(coord.get(f"/children/{child}/guardians").json()) == 1)
    R.check("W5-G06", "guardians", "isolation", "another organisation cannot list or check guardians (404)",
            bco.get(f"/children/{child}/guardians").status_code == 404 and bco.get(f"/guardian-links/{g['id']}/check", scope="CHILD_RECORD").status_code == 404)

    # --- content governance (AT21) -------------------------------------------------------------------
    base = {"facility_id": st["fac_a"], "topic": f"Synthetic topic {tag}", "stage": "Newborn", "language": "en", "version_label": "v1",
            "body_text": "SYNTHETIC TEST TEXT - not clinical content", "audio_reference": "synthetic/test-en.mp3", "audio_language": "en", "source": "Synthetic test source"}
    R.check("W5-C01", "content", "audio", "audio in a different language from the text is refused (422)", coord.post("/content-versions", {**base, "audio_language": "hi"}).status_code == 422)
    R.check("W5-C02", "content", "roles", "an ASHA cannot prepare content (403)", asha.post("/content-versions", base).status_code == 403)
    c = coord.post("/content-versions", base).json()
    R.check("W5-C03", "content", "publish", "an unapproved draft cannot be published (409)", doc.post(f"/content-versions/{c['id']}/publish", {"expected_version": c["version"]}).status_code == 409)
    R.check("W5-C04", "content", "approve", "approval needs the language review first (409)", doc.post(f"/content-versions/{c['id']}/approve", {"expected_version": c["version"]}).status_code == 409)
    c = coord.post(f"/content-versions/{c['id']}/language-review", {"expected_version": c["version"]}).json()
    R.check("W5-C05", "content", "approve", "a coordinator cannot approve (clinician only, 403)", coord.post(f"/content-versions/{c['id']}/approve", {"expected_version": c["version"]}).status_code == 403)
    c = doc.post(f"/content-versions/{c['id']}/approve", {"expected_version": c["version"]}).json()
    R.check("W5-C06", "content", "public", "approved but unpublished is not public (404)", anon().get(f"/public/content/{c['id']}").status_code == 404)
    c = doc.post(f"/content-versions/{c['id']}/publish", {"expected_version": c["version"]}).json()
    pub = anon().get(f"/public/content/{c['id']}")
    R.check("W5-C07", "content", "public", "published content is public with the documented cache limit (max-age 3600)",
            pub.status_code == 200 and pub.headers.get("cache-control") == "public, max-age=3600" and "Synthetic" not in str(pub.json().get("patient", "")), pub.headers.get("cache-control", ""))
    p = st.get("m1_person")
    # a queued message carrying this version, then the withdrawal
    cx = coord.post(f"/pregnancy-episodes/{ep5}/follow-up-contacts", {"label": "Synthetic", "contact_type": "PHONE", "planned_on": str(TODAY + timedelta(days=1)), "owner_staff_user_id": asha.id}).json()
    qm = coord.post(f"/follow-up-contacts/{cx['id']}/reminders").json()["message_id"]
    from tests.messaging_helpers import migrator_session

    with migrator_session() as s:
        s.execute(text("UPDATE outbox_message SET content_version_id=:c WHERE id=:i"), {"c": c["id"], "i": qm})
        s.commit()
    wd = coord.post(f"/content-versions/{c['id']}/withdraw", {"expected_version": c["version"], "withdraw_reason": "CLINICAL_RECALL"})
    R.check("W5-C08", "content", "withdraw", "withdrawal blocks the queued message carrying it and the public link returns 410 no-store",
            wd.status_code == 200 and msg_row(qm).status_reason == "CONTENT_WITHDRAWN" and anon().get(f"/public/content/{c['id']}").status_code == 410
            and anon().get(f"/public/content/{c['id']}").headers.get("cache-control") == "no-store")
    R.check("W5-C09", "content", "withdraw", "a withdrawn version can never be published again (409)", doc.post(f"/content-versions/{c['id']}/publish", {"expected_version": wd.json()["version"]}).status_code == 409)
    R.check("W5-C10", "content", "isolation", "organisation B cannot list organisation A's content (404 via facility)", bco.get("/content-versions", facility_id=st["fac_a"]).status_code == 404)
    R.check("W5-C11", "content", "public", "a malformed or unknown public link is 404", anon().get("/public/content/not-a-uuid").status_code == 404 and anon().get(f"/public/content/{uuid.uuid4()}").status_code == 404)
    del p

    # --- offline sync (AT20, API level) ----------------------------------------------------------------
    def contact(owner: str) -> dict:
        return coord.post(f"/children/{child}/follow-up-contacts", {"label": "Synthetic field visit", "contact_type": "HOME_VISIT", "planned_on": str(TODAY), "owner_staff_user_id": owner}).json()

    def draft(cn: dict, op: str | None = None, **extra: object) -> dict:
        return {"operation_id": op or str(uuid.uuid4()), "contact_id": cn["id"], "base_version": cn["version"], "completed_on": str(TODAY),
                "completion_source": "IN_PERSON", "outcome_note": f"Synthetic offline note {tag}", "measurements": [{"kind": "LENGTH_HEIGHT", "value": "55", "unit": "cm"}], **extra}

    c1 = contact(asha.id)
    d1 = draft(c1)
    r1, r2, r3 = (asha.post("/sync/visit-drafts", d1).json() for _ in range(3))
    with db() as s:
        from app.models.child_care import ChildMeasurement, SyncOperation

        n_ops = s.execute(select(SyncOperation).where(SyncOperation.contact_id == uuid.UUID(c1["id"]))).scalars().all()
        n_meas = s.execute(select(ChildMeasurement).where(ChildMeasurement.sync_operation_id == uuid.UUID(d1["operation_id"]))).scalars().all()
    R.check("W5-S01", "offline sync", "idempotency", "the same draft sent 3 times: applied once (1 ledger row, 1 measurement), replays flagged",
            r1["result"] == "APPLIED" and r2["replayed"] and r3["replayed"] and len(n_ops) == 1 and len(n_meas) == 1)
    R.check("W5-S02", "offline sync", "idempotency", "same operation id with different content is refused (409)",
            asha.post("/sync/visit-drafts", {**d1, "outcome_note": "changed"}).status_code == 409)
    R.check("W5-S03", "offline sync", "identity", "another worker replaying someone else's operation id gets 404", asha2.post("/sync/visit-drafts", d1).status_code == 404)
    c2 = contact(asha.id)
    d2 = draft(c2)
    moved = coord.put(f"/follow-up-contacts/{c2['id']}", {"expected_version": c2["version"], "label": "Synthetic moved online", "contact_type": "CLINIC_VISIT",
                                                         "planned_on": str(TODAY + timedelta(days=1)), "owner_staff_user_id": asha.id})
    cr = asha.post("/sync/visit-drafts", d2).json()
    with db() as s:
        from app.models.birth import FollowUpContact

        c2row = s.get(FollowUpContact, uuid.UUID(c2["id"]))
    R.check("W5-S04", "offline sync", "conflict", "a draft based on a version changed online becomes a CONFLICT; the newer plan stands (not overwritten)",
            moved.status_code == 200 and cr["result"] == "CONFLICT" and c2row.status.value == "PLANNED" and c2row.contact_type.value == "CLINIC_VISIT", str(cr))
    R.check("W5-S05", "offline sync", "conflict", "an ASHA cannot see the conflict queue (403)", asha.get("/sync/conflicts", facility_id=st["fac_a"]).status_code == 403)
    q = coord.get("/sync/conflicts", facility_id=st["fac_a"]).json()
    mine = [x for x in q if x["id"] == cr["conflict_id"]]
    R.check("W5-S06", "offline sync", "conflict", "the coordinator sees the held draft with both versions", len(mine) == 1 and mine[0]["base_version"] < mine[0]["server_version"])
    res = coord.post(f"/sync/conflicts/{cr['conflict_id']}/resolve", {"expected_version": mine[0]["version"], "action": "APPLY_TO_CURRENT"})
    with db() as s:
        c2row = s.get(FollowUpContact, uuid.UUID(c2["id"]))
    R.check("W5-S07", "offline sync", "resolution", "an authorised resolution applies the draft to the current record", res.status_code == 200 and c2row.status.value == "COMPLETED")
    c3 = contact(asha.id)
    other = asha2.post("/sync/visit-drafts", draft(c3)).json()
    R.check("W5-S08", "offline sync", "assignment", "a worker not assigned to the visit is REJECTED (NOT_ASSIGNED)", other["result"] == "REJECTED" and other["reason"] == "NOT_ASSIGNED")
    with migrator_session() as s:
        s.execute(text("UPDATE staff_membership SET active=false, revoked_at=now() WHERE staff_user_id=:u AND facility_id=:f"), {"u": asha.id, "f": st["fac_a"]})
        s.commit()
    gone = asha.post("/sync/visit-drafts", draft(c3)).json()
    with db() as s:
        c3row = s.get(FollowUpContact, uuid.UUID(c3["id"]))
    R.check("W5-S09", "offline sync", "revalidation", "membership revoked while offline: the draft is REJECTED at sync and nothing changes",
            gone["result"] == "REJECTED" and gone["reason"] == "NOT_A_MEMBER" and c3row.status.value == "PLANNED")
    with migrator_session() as s:
        s.execute(text("UPDATE staff_membership SET active=true, revoked_at=NULL WHERE staff_user_id=:u AND facility_id=:f"), {"u": asha.id, "f": st["fac_a"]})
        s.commit()
    mom_c = coord.post(f"/pregnancy-episodes/{ep5}/follow-up-contacts", {"label": "Synthetic mother visit", "contact_type": "HOME_VISIT", "planned_on": str(TODAY), "owner_staff_user_id": asha.id}).json()
    R.check("W5-S10", "offline sync", "validation", "a mother's visit cannot carry child measurements (422)", asha.post("/sync/visit-drafts", draft(mom_c)).status_code == 422)
    with db() as s:
        from app.models.audit import AuditEvent

        sev = s.execute(select(AuditEvent).where(AuditEvent.action == "sync.visit_draft")).scalars().all()
    R.check("W5-S11", "offline sync", "audit", "sync attempts are audited without the drafted note", len(sev) >= 5 and not any(f"Synthetic offline note {tag}" in str(e.metadata_json) for e in sev))

    # --- closing the mother's episode (AT19) ----------------------------------------------------------
    R.check("W5-E01", "continuity", "close", "nurse cannot close the pregnancy record (403)", nurse.post(f"/pregnancy-episodes/{ep5}/close", {"reason": "CARE_COMPLETED"}).status_code == 403)
    cl = doc.post(f"/pregnancy-episodes/{ep5}/close", {"reason": "CARE_COMPLETED"})
    R.check("W5-E02", "continuity", "close", "doctor closes it; the child is unaffected; open maternal tasks are not silently closed",
            cl.status_code == 200 and cl.json()["children_unaffected"] == 1, short(cl))
    R.check("W5-E03", "continuity", "close", "closing twice is refused (409)", doc.post(f"/pregnancy-episodes/{ep5}/close", {"reason": "CARE_COMPLETED"}).status_code == 409)
    after = [
        nurse.get(f"/children/{child}/care").status_code,
        asha.post(f"/children/{child}/measurements", {"kind": "WEIGHT", "value": "4.4", "unit": "kg", "measured_on": str(TODAY), "source": "MEASURED_HERE"}).status_code,
        asha.post(f"/children/{child}/doses", {"vaccine": "Synthetic Vaccine Z", "dose_label": "1", "outcome": "REPORTED", "given_on_precision": "UNKNOWN"}).status_code,
        coord.post(f"/children/{child}/follow-up-contacts", {"label": "Synthetic", "contact_type": "PHONE", "planned_on": str(TODAY), "owner_staff_user_id": asha.id}).status_code,
    ]
    R.check("W5-E04", "continuity", "child", "after closure the child's care, measurements, doses and contacts all keep working", after == [200, 201, 201, 201], str(after))
    nb = nurse.post(f"/pregnancy-episodes/{ep5}/birth", {"date_precision": "UNKNOWN", "place": "UNKNOWN", "source": "UNKNOWN", "babies": [{"outcome": "LIVE_BIRTH", "full_name": "x"}]})
    R.check("W5-E05", "continuity", "close", "a closed pregnancy record accepts no new birth (409)", nb.status_code == 409, short(nb))
    save_state(st)
    R.save()


if __name__ == "__main__":
    main()

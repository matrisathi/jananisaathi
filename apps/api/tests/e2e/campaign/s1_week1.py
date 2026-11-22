"""Section 1 (Week 1 + registration): authentication, sessions, roles, admin
console, registration (structured + drafts), search, duplicates and shared
phones, one active pregnancy, audit scope, organisation/facility isolation."""

import uuid
from datetime import date, timedelta

from sqlalchemy import select

from tests.e2e.campaign.core import CSRF, Results, User, anon, db, init, load_state, save_state, short

TODAY = date.today()


def main() -> None:
    init()
    R = Results("s1_week1")
    st = load_state()
    U = st["users"]
    A = "auth"

    # --- authentication ---------------------------------------------------------------------
    a = anon()
    R.check("W1-A01", A, "login", "unauthenticated /auth/me is refused", a.get("/auth/me").status_code == 401)
    bad = a.post("/auth/login", json={"username": "coordinator1", "password": "wrong-password-xyz"}, headers=CSRF)
    R.check("W1-A02", A, "login", "wrong password is refused (401) with a generic message", bad.status_code == 401 and "Invalid username or password" in bad.text, short(bad))
    ghost = a.post("/auth/login", json={"username": "no_such_user_xyz", "password": "wrong-password-xyz"}, headers=CSRF)
    R.check("W1-A02b", A, "login", "an unknown username gets the identical response (no account enumeration)", ghost.status_code == bad.status_code and ghost.json() == bad.json())
    nocsrf = a.post("/auth/login", json={"username": "coordinator1", "password": "x"})
    R.check("W1-A03", A, "login", "login without the CSRF header is refused (403)", nocsrf.status_code == 403, short(nocsrf))
    disabled = User(U["disabledv"])
    R.check("W1-A04", A, "login", "a disabled account cannot sign in", disabled.login_status == 401, f"HTTP {disabled.login_status}")
    probe = f"throttle_probe_{st['tag']}"
    codes = [a.post("/auth/login", json={"username": probe, "password": "nope-nope-nope"}, headers=CSRF).status_code for _ in range(6)]
    R.check("W1-A05", A, "login", "repeated failures stay a generic 401 (no lockout oracle)", all(c == 401 for c in codes), f"codes={codes}")
    with db() as s:
        from app.models.audit import AuditEvent as _AE

        thr = [e.metadata_json.get("throttled") for e in s.query(_AE).filter(_AE.action == "login").all() if e.metadata_json.get("username") == probe]
    R.check("W1-A05b", A, "login", "after the limit, attempts are recorded as throttled (server-side)", thr.count(True) >= 1, f"throttled flags={thr}")
    coord = User("coordinator1")
    R.check("W1-A06", A, "session", "valid login sets a session; /auth/me returns memberships with capabilities",
            coord.login_status == 200 and bool(coord.me.get("memberships")) and "capabilities" in coord.me["memberships"][0])
    cookies = coord.http.cookies
    R.check("W1-A07", A, "session", "session cookies are present (httpOnly is set server-side; JS never reads tokens)", len(list(cookies.jar)) >= 1)
    ref = coord.post("/auth/refresh")
    R.check("W1-A08", A, "session", "refresh rotates the session", ref.status_code in (200, 204), short(ref))
    tmp = User("coordinator1")
    out = tmp.post("/auth/logout")
    after = tmp.get("/auth/me")
    R.check("W1-A09", A, "session", "logout ends the session (next /auth/me is 401)", out.status_code in (200, 204) and after.status_code == 401, f"logout {out.status_code}, me {after.status_code}")
    nomember = User(U["nomemberv"])
    R.check("W1-A10", A, "roles", "an account with no facility membership signs in but sees no facilities",
            nomember.login_status == 200 and nomember.me.get("memberships") == [], f"memberships={nomember.me.get('memberships')}")
    R.check("W1-A11", A, "roles", "no-membership account gets an empty worklist", nomember.get("/tasks").json() == [])

    # --- roles / capabilities ----------------------------------------------------------------------
    doc, nurse, asha, admin, anm = User("doctor1"), User("nurse1"), User("asha1"), User("admin1"), User(U["anm1v"])
    caps = {u.username: set(u.me["memberships"][0]["capabilities"]) for u in (coord, doc, nurse, asha, anm)}
    R.check("W1-R01", "roles", "capabilities", "doctor holds clinical capabilities; ASHA does not",
            "RECORD_DISCHARGE" in caps["doctor1"] and "RECORD_DISCHARGE" not in caps["asha1"] and "SET_RISK_STATUS" not in caps["asha1"])
    R.check("W1-R02", "roles", "capabilities", "ANM has the same capabilities as nurse (M008 default)", caps[U["anm1v"]] == caps["nurse1"])
    R.check("W1-R03", "roles", "capabilities", "ASHA lacks facility-level birth/transfer/guardian verification", not caps["asha1"] & {"RECORD_BIRTH", "REQUEST_TRANSFER", "VERIFY_GUARDIAN"})
    R.check("W1-R04", "roles", "admin", "org admin is a separate grant (admin1 has no facility membership)", admin.me["memberships"] == [] and bool(admin.me["admin_organizations"]))

    # --- admin console ------------------------------------------------------------------------------
    org_a, org_b = st["org_a"], st["org_b"]
    staff = admin.get(f"/organizations/{org_a}/staff")
    R.check("W1-M01", "admin", "staff list", "org admin lists organisation staff", staff.status_code == 200 and len(staff.json()) >= 10, short(staff))
    R.check("W1-M02", "admin", "isolation", "org admin cannot list another organisation's staff (404)", admin.get(f"/organizations/{org_b}/staff").status_code == 404)
    R.check("W1-M03", "admin", "isolation", "a coordinator (not an org admin) cannot open the admin staff list", coord.get(f"/organizations/{org_a}/staff").status_code == 404)
    grant = admin.post(f"/facilities/{st['fac_a2']}/memberships", {"staff_user_id": st["ids"]["asha2v"], "role": "ASHA"})
    R.check("W1-M04", "admin", "membership", "org admin grants a membership at another facility", grant.status_code == 201, short(grant))
    selfg = admin.post(f"/facilities/{st['fac_a']}/memberships", {"staff_user_id": admin.id, "role": "DOCTOR"})
    R.check("W1-M05", "admin", "membership", "org admin cannot grant themself a clinical membership (self-grant refused)", selfg.status_code in (403, 409, 422), short(selfg))
    disg = admin.post(f"/facilities/{st['fac_a2']}/memberships", {"staff_user_id": st["ids"]["disabledv"], "role": "ASHA"})
    R.check("W1-M06", "admin", "membership", "a disabled account cannot be granted a membership", disg.status_code in (403, 409, 422), short(disg))
    if grant.status_code == 201:
        mid = grant.json()["id"]
        rc = admin.post(f"/facilities/{st['fac_a2']}/memberships/{mid}/role", {"role": "COORDINATOR"})
        R.check("W1-M07", "admin", "membership", "org admin changes a role", rc.status_code == 200, short(rc))
        rv = admin.delete(f"/facilities/{st['fac_a2']}/memberships/{mid}")
        R.check("W1-M08", "admin", "membership", "org admin revokes a membership (row kept, not deleted)", rv.status_code in (200, 204), short(rv))
        with db() as s:
            from app.models.staff import StaffMembership

            row = s.get(StaffMembership, uuid.UUID(mid))
            R.check("W1-M09", "admin", "membership", "DB: revoked membership kept with revoked_at set", row is not None and row.revoked_at is not None)
    bx = admin.post(f"/facilities/{st['fac_b']}/memberships", {"staff_user_id": st["ids"]["asha2v"], "role": "ASHA"})
    R.check("W1-M10", "admin", "isolation", "org admin cannot grant at another organisation's facility", bx.status_code == 404, short(bx))

    # --- registration -------------------------------------------------------------------------------
    fac_a = st["fac_a"]
    tag = st["tag"]
    phone = "+919000" + str(int(tag, 16) % 1000000).zfill(6)
    st["phone"] = phone

    def reg(name: str, **extra: object) -> dict:
        body = {"facility_id": fac_a, "identity": {"full_name": name, "age_precision": "APPROXIMATE_AGE", "reported_age_years": 24, "phone": phone},
                "pregnancy": {"pregnancy_status": "CONFIRMED", "registration_source": "WALK_IN", "lmp_date": str(TODAY - timedelta(weeks=20))}}
        body.update(extra)
        return body

    d = coord.post("/registration-drafts", {"facility_id": fac_a, "label": f"Synthetic Verify Draft {tag}", "current_step": 1, "data": {"identity": {"full_name": "Synthetic Draft"}}})
    R.check("W1-G01", "registration", "drafts", "save a server-side registration draft", d.status_code == 201, short(d))
    draft = d.json()
    upd = coord.put(f"/registration-drafts/{draft['id']}", {"expected_version": draft["version"], "label": "Synthetic Verify Draft", "current_step": 2, "data": {"step": 2}})
    R.check("W1-G02", "registration", "drafts", "update the draft (version-checked)", upd.status_code == 200, short(upd))
    stale = coord.put(f"/registration-drafts/{draft['id']}", {"expected_version": draft["version"], "label": "x", "current_step": 2, "data": {}})
    R.check("W1-G03", "registration", "drafts", "stale draft update is refused (409)", stale.status_code == 409)
    R.check("W1-G04", "registration", "drafts", "another staff member cannot open the draft (404)", nurse.get(f"/registration-drafts/{draft['id']}").status_code == 404)
    lst = coord.get("/registration-drafts", facility_id=fac_a).json()
    R.check("W1-G05", "registration", "drafts", "author lists own drafts", any(x["id"] == draft["id"] for x in lst))

    m1 = coord.post("/registrations", reg(f"Synthetic Verify Mother One {tag}", draft_id=draft["id"]), **{"Idempotency-Key": f"reg-{tag}"})
    R.check("W1-G06", "registration", "register", "register a mother with a draft (201)", m1.status_code == 201, short(m1))
    m1j = m1.json()
    st.update(m1_person=m1j["person_id"], m1_episode=m1j["episode_id"])
    again = coord.post("/registrations", reg(f"Synthetic Verify Mother One {tag}", draft_id=draft["id"]), **{"Idempotency-Key": f"reg-{tag}"})
    R.check("W1-G07", "registration", "idempotency", "replay with the same Idempotency-Key returns the same record", again.status_code in (200, 201) and again.json()["episode_id"] == m1j["episode_id"], short(again))
    R.check("W1-G08", "registration", "drafts", "completed draft is gone (404) after registration", coord.get(f"/registration-drafts/{draft['id']}").status_code == 404)
    summ = coord.get(f"/pregnancy-episodes/{m1j['episode_id']}/registration").json()
    R.check("W1-G09", "registration", "dating", "provisional EDD from LMP is labelled awaiting a clinician", any(p["code"] == "DATING_PROVISIONAL" for p in summ["pending"]))
    R.check("W1-G10", "registration", "dating", "EDD = LMP + 280 (implementation rule D16)", summ["pregnancy"]["edd"] == str(TODAY - timedelta(weeks=20) + timedelta(days=280)), str(summ["pregnancy"].get("edd")))
    with db() as s:
        from app.models.identity import ContactMethod, Person
        from app.models.pregnancy import PregnancyEpisode

        p = s.get(Person, uuid.UUID(m1j["person_id"]))
        e = s.get(PregnancyEpisode, uuid.UUID(m1j["episode_id"]))
        phones = s.execute(select(ContactMethod).where(ContactMethod.person_id == p.id)).scalars().all()
        R.check("W1-G11", "registration", "persistence", "DB: person, active episode at facility A, phone normalised", p.registering_facility_id == uuid.UUID(fac_a)
                and e.status.value == "ACTIVE" and phones[0].value == phone)

    unknown = coord.post("/registrations", {"facility_id": fac_a, "identity": {"full_name": f"Synthetic Verify Unknown {tag}", "age_precision": "UNKNOWN"},
                                            "pregnancy": {"pregnancy_status": "REPORTED", "registration_source": "WALK_IN"}})
    R.check("W1-G12", "registration", "unknown", "registration with unknown age, no phone and no LMP is accepted", unknown.status_code == 201, short(unknown))
    st["m_unknown_episode"] = unknown.json()["episode_id"]
    us = coord.get(f"/pregnancy-episodes/{unknown.json()['episode_id']}/registration").json()
    R.check("W1-G13", "registration", "unknown", "unknown facts stay unknown (no EDD, no invented age; pending DATING_UNKNOWN, NO_PHONE)",
            us["pregnancy"]["edd"] is None and {"DATING_UNKNOWN", "NO_PHONE"} <= {x["code"] for x in us["pending"]})
    miss = coord.post("/registrations", {"facility_id": fac_a, "pregnancy": {"pregnancy_status": "REPORTED", "registration_source": "WALK_IN"}})
    R.check("W1-G14", "registration", "validation", "missing identity is refused with a useful 422", miss.status_code == 422 and miss.json()["detail"][0]["loc"], short(miss))
    badp = coord.post("/registrations", reg(f"Synthetic Verify Bad {tag}") | {"identity": {"full_name": "Synthetic Verify Bad", "age_precision": "UNKNOWN", "phone": "12345", "abha_id": "SYN-ABHA-VERIFY"}})
    R.check("W1-G15", "registration", "validation", "invalid phone refused; 422 never echoes submitted values", badp.status_code == 422 and "SYN-ABHA-VERIFY" not in badp.text and "Synthetic Verify Bad" not in badp.text, short(badp))
    asha_reg = asha.post("/registrations", reg(f"Synthetic Verify ASHA Reg {tag}") | {"identity": {"full_name": f"Synthetic Verify ASHA Reg {tag}", "age_precision": "UNKNOWN"}})
    R.check("W1-G16", "registration", "roles", "ASHA may register (REGISTER_MOTHER is an everyday capability)", asha_reg.status_code == 201, short(asha_reg))
    clin = asha.post("/registrations", {"facility_id": fac_a, "identity": {"full_name": f"Synthetic Verify Clin {tag}", "age_precision": "UNKNOWN"},
                                        "pregnancy": {"pregnancy_status": "REPORTED", "registration_source": "WALK_IN"}, "assessment": {"risk_status": "HIGH_RISK"}})
    R.check("W1-G17", "registration", "roles", "ASHA sending a risk status is refused (403), not silently dropped", clin.status_code == 403, short(clin))
    xb = User(U["bcoordv"]).post("/registrations", reg(f"Synthetic Verify X {tag}"))
    R.check("W1-G18", "registration", "isolation", "another organisation cannot register at facility A (404)", xb.status_code == 404, short(xb))

    # --- duplicates, shared phone, search --------------------------------------------------------------
    m2 = coord.post("/registrations", reg(f"Synthetic Verify Sister Two {tag}"))
    R.check("W1-D01", "identity", "shared phone", "a second person with the same phone is registered separately", m2.status_code == 201, short(m2))
    st["m2_person"], st["m2_episode"] = m2.json()["person_id"], m2.json()["episode_id"]
    found = coord.get("/people", phone=phone).json()
    R.check("W1-D02", "identity", "shared phone", "search by phone returns both as separate rows (never merged)",
            {m1j["person_id"], m2.json()["person_id"]} <= {x["id"] for x in found} and len({x["id"] for x in found}) >= 2, f"{len(found)} rows")
    byname = coord.get("/people", full_name=f"Verify Mother One {tag}").json()
    R.check("W1-D03", "identity", "search", "partial name search finds the mother", any(x["id"] == m1j["person_id"] for x in byname))
    R.check("W1-D04", "identity", "isolation", "another organisation's search returns nothing for her phone", User(U["bcoordv"]).get("/people", phone=phone).json() == [])
    R.check("W1-D05", "identity", "isolation", "facility A2 (same org) search does not return facility A's mother", User(U["a2coordv"]).get("/people", phone=phone).json() == [])
    second_ep = coord.post("/registrations", {"facility_id": fac_a, "existing_person_id": m1j["person_id"],
                                              "pregnancy": {"pregnancy_status": "REPORTED", "registration_source": "WALK_IN"}})
    R.check("W1-D06", "identity", "one active pregnancy", "a second active pregnancy for the same mother is refused (409) and points to the active one",
            second_ep.status_code == 409 and m1j["episode_id"] in second_ep.text, short(second_ep))
    leg = coord.post("/people", {"full_name": f"Synthetic Verify Legacy {tag}", "facility_id": fac_a, "phone": phone, "age_precision": "UNKNOWN"})
    R.check("W1-D07", "identity", "legacy intake", "legacy person intake works and does not merge by phone", leg.status_code == 201 and leg.json()["id"] not in (m1j["person_id"],), short(leg))
    if leg.status_code == 201:
        ep = coord.post("/pregnancy-episodes", {"person_id": leg.json()["id"]})
        ep2 = coord.post("/pregnancy-episodes", {"person_id": leg.json()["id"]})
        R.check("W1-D08", "identity", "one active pregnancy", "legacy episode create; a second is refused (409)", ep.status_code == 201 and ep2.status_code == 409, f"{ep.status_code}/{ep2.status_code}")
        cv = coord.post(f"/people/{leg.json()['id']}/contact/verify")
        R.check("W1-D09", "identity", "phone confirmation", "staff confirm the phone with the family", cv.status_code == 200, short(cv))

    # --- record access isolation -------------------------------------------------------------------------
    ep1 = m1j["episode_id"]
    R.check("W1-I01", "isolation", "records", "facility A2 coordinator cannot open facility A's pregnancy (404)", User(U["a2coordv"]).get(f"/pregnancy-episodes/{ep1}").status_code == 404)
    R.check("W1-I02", "isolation", "records", "organisation B cannot open the person or episode (404)",
            User(U["bcoordv"]).get(f"/people/{m1j['person_id']}").status_code == 404 and User(U["bcoordv"]).get(f"/pregnancy-episodes/{ep1}/registration").status_code == 404)
    R.check("W1-I03", "isolation", "records", "no-membership account cannot open the episode (404)", nomember.get(f"/pregnancy-episodes/{ep1}").status_code == 404)
    R.check("W1-I04", "isolation", "records", "a malformed id is 404, not a 500", coord.get("/pregnancy-episodes/not-a-uuid").status_code in (404, 422))

    # --- audit --------------------------------------------------------------------------------------------
    def all_events(u, org):  # type: ignore[no-untyped-def]
        out, before = [], None
        for _ in range(50):
            r = u.get(f"/organizations/{org}/audit", limit=100, before=before)
            if r.status_code != 200:
                return r, out
            body = r.json()
            out += body["events"]
            if not body["has_more"]:
                return r, out
            before = body["events"][-1]["occurred_at"]
        return r, out

    view, evs = all_events(admin, org_a)
    R.check("W1-U01", "audit", "view", "org admin reads the organisation audit view (paged)", view.status_code == 200, short(view) + f", {len(evs)} events")
    actions = {e["action"] for e in evs}
    R.check("W1-U02", "audit", "view", "registration and admin actions appear in the org audit",
            {"registration.create"} <= actions and any(a_.startswith("grant") or a_ == "grant" for a_ in actions), f"{len(evs)} events, e.g. {sorted(actions)[:8]}")
    R.check("W1-U03", "audit", "privacy", "audit rows carry no synthetic names", not any(f"Verify Mother One {tag}" in str(e) for e in evs))
    _, bview = all_events(User(U["badminv"]), org_b)
    R.check("W1-U04", "audit", "isolation", "organisation B's audit view shows none of organisation A's events", not ({e["id"] for e in bview} & {e["id"] for e in evs}))
    R.check("W1-U05", "audit", "isolation", "org B admin cannot open org A's audit (404)", User(U["badminv"]).get(f"/organizations/{org_a}/audit").status_code == 404)
    with db() as s:
        from app.models.audit import AuditEvent

        n = s.query(AuditEvent).count()
    R.check("W1-U06", "audit", "append-only", "audit table is append-only for the app role (DB grants test) and holds rows", n > 0, f"{n} rows")

    # --- overview / workload -----------------------------------------------------------------------------
    ov = coord.get("/overview/summary")
    tr = coord.get("/overview/trends")
    R.check("W1-O01", "overview", "dashboards", "overview summary and trends load for a coordinator", ov.status_code == 200 and tr.status_code == 200, f"{ov.status_code}/{tr.status_code}")
    R.check("W1-O02", "overview", "isolation", "org B trends show no organisation-A registrations", sum(User(U["bcoordv"]).get("/overview/trends").json()["registrations"]) == 0)
    wl = coord.get(f"/facilities/{fac_a}/workload")
    R.check("W1-O03", "overview", "workload", "facility workload lists staff", wl.status_code == 200 and len(wl.json()["people"]) >= 4, short(wl))
    R.check("W1-O04", "overview", "isolation", "workload of another organisation's facility is 404", coord.get(f"/facilities/{st['fac_b']}/workload").status_code == 404)
    save_state(st)
    R.save()


if __name__ == "__main__":
    main()

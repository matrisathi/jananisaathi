"""Section 0: synthetic users and organisation boundaries.

Through the API (org admin of organisation A): facility A2 and staff accounts.
Through the migrator (no API exists for these): organisation B with its own
facility, coordinator and admin; disabling one account; the messaging
channel and approved test templates for organisation A. Everything is
synthetic and recorded in campaign_state.json (ids only, no passwords).
"""

import uuid

from sqlalchemy import text

from tests.e2e.campaign.core import PASSWORD, Results, User, init, save_state, short


def main() -> None:
    init()
    R = Results("s0_setup")
    tag = uuid.uuid4().hex[:4]
    st: dict = {"tag": tag}
    admin = User("admin1")
    coord = User("coordinator1")
    R.check("S0-1", "setup", "seed", "seeded users sign in", admin.login_status == 200 and coord.login_status == 200)
    org_a = admin.me["admin_organizations"][0]["id"]
    fac_a = coord.me["memberships"][0]["facility_id"]
    st.update(org_a=org_a, fac_a=fac_a)

    fac2 = admin.post(f"/organizations/{org_a}/facilities", {"name": f"Synthetic Verify Facility A2 {tag}"})
    R.check("S0-2", "setup", "admin", "org admin creates facility A2 via API", fac2.status_code == 201, short(fac2))
    st["fac_a2"] = fac2.json()["id"]

    def staff(username: str, full: str, facility: str | None, role: str | None) -> str:
        body = {"organization_id": org_a, "username": username, "full_name": full, "password": PASSWORD}
        if facility:
            body.update(facility_id=facility, role=role)
        r = admin.post("/staff", body)
        assert r.status_code == 201, (username, short(r))
        return r.json()["id"]

    users = {
        "anm1v": (f"Synthetic ANM {tag}", fac_a, "ANM"),
        "asha2v": (f"Synthetic ASHA Two {tag}", fac_a, "ASHA"),
        "a2coordv": (f"Synthetic A2 Coordinator {tag}", st["fac_a2"], "COORDINATOR"),
        "a2nursev": (f"Synthetic A2 Nurse {tag}", st["fac_a2"], "NURSE"),
        "a2ashav": (f"Synthetic A2 ASHA {tag}", st["fac_a2"], "ASHA"),
        "disabledv": (f"Synthetic Disabled ASHA {tag}", fac_a, "ASHA"),
        "nomemberv": (f"Synthetic No Membership {tag}", None, None),
    }
    ids = {}
    for u, (full, fac, role) in users.items():
        ids[u] = staff(f"{u}_{tag}", full, fac, role)
    R.check("S0-3", "setup", "admin", "org admin creates 7 synthetic staff accounts via API", len(ids) == 7)
    st["users"] = {u: f"{u}_{tag}" for u in users}
    st["ids"] = ids

    # Migrator-only setup.
    from tests.factories import make_facility, make_membership, make_org, make_org_admin, make_staff
    from tests.messaging_helpers import migrator_session, setup_channel

    with migrator_session() as s:
        s.execute(text("UPDATE staff_user SET active = false WHERE id = :i"), {"i": ids["disabledv"]})
        s.commit()
        org_b = make_org(s, f"Synthetic Verify Org B {tag}")
        fac_b = make_facility(s, org_b, f"Synthetic Verify Facility B {tag}")
        b_coord = make_staff(s, f"bcoordv_{tag}", password=PASSWORD, full_name="Synthetic B Coordinator")
        b_nurse = make_staff(s, f"bnursev_{tag}", password=PASSWORD, full_name="Synthetic B Nurse")
        b_admin = make_staff(s, f"badminv_{tag}", password=PASSWORD, full_name="Synthetic B Admin")
        from app.models.staff import StaffRole

        make_membership(s, b_coord, fac_b, StaffRole.COORDINATOR)
        make_membership(s, b_nurse, fac_b, StaffRole.NURSE)
        make_org_admin(s, b_admin, org_b)
        st.update(org_b=str(org_b.id), fac_b=str(fac_b.id))
        st["users"].update(bcoordv=f"bcoordv_{tag}", bnursev=f"bnursev_{tag}", badminv=f"badminv_{tag}")
    setup_channel(uuid.UUID(org_a))
    R.add("S0-4", "setup", "migrator", "org B (facility, coordinator, nurse, admin), disabled account, messaging channel + test templates", "PASS",
          "migrator-only setup (no API exists); recorded as setup, not verification")
    save_state(st)
    R.save()


if __name__ == "__main__":
    main()

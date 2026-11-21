"""SECURITY-01 and SECURITY-02 regression tests (Week 1-3 audit P1-1, P1-2).

SECURITY-01: an organisation administrator cannot give themselves record
access through the admin API (F004: "admin gives no record access"), and no
grant crosses an organisation boundary. Access is checked by actually
reading a synthetic mother's record, not only by status codes.

SECURITY-02: the organisation audit view shows only events recorded under
that organisation's authority, whatever the actor, filter or page.
"""

import contextvars
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import app
from app.models.audit import AuditEvent, AuditOutcome
from app.models.staff import StaffMembership, StaffRole
from app.services import audit_service
from tests.conftest import CSRF_HEADERS
from tests.factories import make_facility, make_membership, make_mother, make_org_admin, make_staff, make_world

PASSWORD = "synthetic-password-123"


def _client(username: str) -> TestClient:
    c = TestClient(app)
    r = c.post("/api/v1/auth/login", json={"username": username, "password": PASSWORD}, headers=CSRF_HEADERS)
    assert r.status_code == 200, r.text
    return c


def _tag() -> str:
    return uuid.uuid4().hex[:5]


def _admin_world(db):  # type: ignore[no-untyped-def]
    w = make_world(db, f"s1{_tag()}")
    admin = make_staff(db, f"secadmin_{_tag()}", full_name="Synthetic Org Admin")
    make_org_admin(db, admin, w.org)
    mother, _ = make_mother(db, w, "Synthetic Mother Sec", "+919000000901")
    return w, admin, mother


def _can_read(c: TestClient, person_id) -> bool:  # type: ignore[no-untyped-def]
    r = c.get(f"/api/v1/people/{person_id}")
    assert r.status_code in (200, 404), r.text
    return r.status_code == 200


def _memberships(db, staff_id):  # type: ignore[no-untyped-def]
    db.expire_all()
    return db.execute(select(StaffMembership).where(StaffMembership.staff_user_id == staff_id)).scalars().all()


# --- SECURITY-01: self-grant ----------------------------------------------------------


def test_admin_cannot_grant_themselves_a_membership_and_still_cannot_read_records(db_session):
    w, admin, mother = _admin_world(db_session)
    c = _client(admin.username)
    assert not _can_read(c, mother.id)

    for role in ("DOCTOR", "COORDINATOR", "ASHA"):
        r = c.post(
            f"/api/v1/facilities/{w.facility.id}/memberships",
            json={"staff_user_id": str(admin.id), "role": role},
            headers=CSRF_HEADERS,
        )
        assert r.status_code == 403
        assert "yourself" in r.json()["detail"]

    assert _memberships(db_session, admin.id) == []
    assert not _can_read(c, mother.id)
    # The refusal is audited, scoped to this organisation, with a safe reason.
    denied = db_session.execute(
        select(AuditEvent).where(
            AuditEvent.actor_staff_user_id == admin.id,
            AuditEvent.outcome == AuditOutcome.DENIED,
            AuditEvent.action == "grant",
        )
    ).scalars().all()
    assert len(denied) == 3
    assert all(e.organization_id == w.org.id and e.metadata_json["reason"] == "self_grant" for e in denied)


def test_admin_cannot_raise_their_own_role_but_may_end_their_own_membership(db_session):
    w, admin, mother = _admin_world(db_session)
    own = make_membership(db_session, admin, w.facility, StaffRole.ASHA)
    c = _client(admin.username)

    r = c.post(
        f"/api/v1/facilities/{w.facility.id}/memberships/{own.id}/role", json={"role": "DOCTOR"}, headers=CSRF_HEADERS
    )
    assert r.status_code == 403
    rows = _memberships(db_session, admin.id)
    assert [(m.role, m.active, m.revoked_at) for m in rows] == [(StaffRole.ASHA, True, None)]

    # Giving up access is allowed: it only removes access.
    assert c.delete(f"/api/v1/facilities/{w.facility.id}/memberships/{own.id}", headers=CSRF_HEADERS).status_code == 204
    assert not _can_read(c, mother.id)


def test_admin_cannot_grant_at_a_facility_of_another_organisation(db_session):
    w, admin, _ = _admin_world(db_session)
    other = make_world(db_session, f"s1o{_tag()}")
    other_mother, _ = make_mother(db_session, other, "Synthetic Other Mother", "+919000000902")
    target = make_staff(db_session, f"tgt_{_tag()}")
    c = _client(admin.username)

    for who in (admin, target):
        r = c.post(
            f"/api/v1/facilities/{other.facility.id}/memberships",
            json={"staff_user_id": str(who.id), "role": "DOCTOR"},
            headers=CSRF_HEADERS,
        )
        assert r.status_code == 404  # existence of the other org's facility is not confirmed
        assert _memberships(db_session, who.id) == []
    # Nor change or end a membership there.
    m = other.coordinator
    other_m = _memberships(db_session, m.id)[0]
    assert c.post(
        f"/api/v1/facilities/{other.facility.id}/memberships/{other_m.id}/role", json={"role": "ASHA"}, headers=CSRF_HEADERS
    ).status_code == 404
    assert c.delete(f"/api/v1/facilities/{other.facility.id}/memberships/{other_m.id}", headers=CSRF_HEADERS).status_code == 404
    # Using this org's facility id with the other org's membership id is refused too.
    assert c.delete(f"/api/v1/facilities/{w.facility.id}/memberships/{other_m.id}", headers=CSRF_HEADERS).status_code == 404
    assert _memberships(db_session, m.id)[0].active
    assert not _can_read(_client(target.username), other_mother.id)


def test_admin_grant_is_limited_to_the_facility_named(db_session):
    """A grant at facility A gives access to A's mothers only, not to the
    organisation's other facilities."""
    w, admin, mother = _admin_world(db_session)
    second = make_facility(db_session, w.org, "Synthetic Second Facility")
    second_world = type(w)(w.org, second, w.coordinator, w.doctor, w.nurse)
    mother2, _ = make_mother(db_session, second_world, "Synthetic Mother Second", "+919000000903")
    target = make_staff(db_session, f"tgt_{_tag()}")

    c = _client(admin.username)
    r = c.post(
        f"/api/v1/facilities/{w.facility.id}/memberships",
        json={"staff_user_id": str(target.id), "role": "NURSE"},
        headers=CSRF_HEADERS,
    )
    assert r.status_code == 201
    t = _client(target.username)
    assert _can_read(t, mother.id)
    assert not _can_read(t, mother2.id)


def test_legitimate_grant_gives_access_and_revocation_removes_it_on_the_next_request(db_session):
    w, admin, mother = _admin_world(db_session)
    target = make_staff(db_session, f"tgt_{_tag()}")
    t = _client(target.username)
    assert not _can_read(t, mother.id)

    c = _client(admin.username)
    r = c.post(
        f"/api/v1/facilities/{w.facility.id}/memberships",
        json={"staff_user_id": str(target.id), "role": "NURSE"},
        headers=CSRF_HEADERS,
    )
    assert r.status_code == 201
    assert _can_read(t, mother.id)

    assert c.delete(f"/api/v1/facilities/{w.facility.id}/memberships/{r.json()['id']}", headers=CSRF_HEADERS).status_code == 204
    assert not _can_read(t, mother.id)
    # The admin never gained access along the way.
    assert not _can_read(c, mother.id)


def test_grant_to_a_disabled_account_is_refused(db_session):
    w, admin, _ = _admin_world(db_session)
    disabled = make_staff(db_session, f"off_{_tag()}", active=False)
    r = _client(admin.username).post(
        f"/api/v1/facilities/{w.facility.id}/memberships",
        json={"staff_user_id": str(disabled.id), "role": "NURSE"},
        headers=CSRF_HEADERS,
    )
    assert r.status_code == 409
    assert _memberships(db_session, disabled.id) == []


def test_ordinary_staff_cannot_grant_to_themselves_or_others(db_session):
    w, _, _ = _admin_world(db_session)
    second = make_facility(db_session, w.org, "Synthetic Second Facility")
    target = make_staff(db_session, f"tgt_{_tag()}")
    for member in (w.coordinator, w.doctor):
        c = _client(member.username)
        for who in (member, target):
            r = c.post(
                f"/api/v1/facilities/{second.id}/memberships",
                json={"staff_user_id": str(who.id), "role": "DOCTOR"},
                headers=CSRF_HEADERS,
            )
            assert r.status_code == 404
    assert _memberships(db_session, target.id) == []
    assert all(m.facility_id == w.facility.id for m in _memberships(db_session, w.coordinator.id))


def test_direct_api_calls_without_a_session_or_csrf_header_are_refused(db_session):
    w, admin, _ = _admin_world(db_session)
    target = make_staff(db_session, f"tgt_{_tag()}")
    body = {"staff_user_id": str(target.id), "role": "DOCTOR"}
    url = f"/api/v1/facilities/{w.facility.id}/memberships"

    assert TestClient(app).post(url, json=body, headers=CSRF_HEADERS).status_code == 401
    assert _client(admin.username).post(url, json=body).status_code == 403  # no CSRF header
    # A forged token cookie is not a session.
    forged = TestClient(app, cookies={"access_token": "not-a-real-token"})
    assert forged.post(url, json=body, headers=CSRF_HEADERS).status_code == 401
    assert _memberships(db_session, target.id) == []


def test_another_organisations_admin_cannot_use_this_organisations_admin_routes(db_session):
    w, _, mother = _admin_world(db_session)
    other = make_world(db_session, f"s1x{_tag()}")
    other_admin = make_staff(db_session, f"oadm_{_tag()}")
    make_org_admin(db_session, other_admin, other.org)
    c = _client(other_admin.username)

    assert c.post(
        f"/api/v1/facilities/{w.facility.id}/memberships",
        json={"staff_user_id": str(other_admin.id), "role": "DOCTOR"},
        headers=CSRF_HEADERS,
    ).status_code == 404
    assert c.post(
        "/api/v1/staff",
        json={
            "organization_id": str(w.org.id), "username": f"sock_{_tag()}", "full_name": "Synthetic Sock",
            "password": "synthetic-password-123", "facility_id": str(w.facility.id), "role": "DOCTOR",
        },
        headers=CSRF_HEADERS,
    ).status_code == 404
    assert c.get(f"/api/v1/organizations/{w.org.id}/staff").status_code == 404
    assert _memberships(db_session, other_admin.id) == []
    assert not _can_read(c, mother.id)


# --- SECURITY-02: audit isolation -----------------------------------------------------


def _two_orgs_with_a_shared_member(db):  # type: ignore[no-untyped-def]
    a = make_world(db, f"aa{_tag()}")
    b = make_world(db, f"bb{_tag()}")
    shared = make_staff(db, f"shared_{_tag()}", full_name="Synthetic Shared Staff")
    make_membership(db, shared, a.facility, StaffRole.COORDINATOR)
    make_membership(db, shared, b.facility, StaffRole.COORDINATOR)
    admin_a = make_staff(db, f"adma_{_tag()}")
    admin_b = make_staff(db, f"admb_{_tag()}")
    make_org_admin(db, admin_a, a.org)
    make_org_admin(db, admin_b, b.org)
    return a, b, shared, _client(admin_a.username), _client(admin_b.username)


def _register(c: TestClient, facility_id, n: int) -> str:  # type: ignore[no-untyped-def]
    r = c.post(
        "/api/v1/people",
        json={"full_name": f"Synthetic Audit Mother {n}", "facility_id": str(facility_id), "phone": f"+91900000{n:04d}"},
        headers=CSRF_HEADERS,
    )
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _all_pages(c: TestClient, org_id, **params) -> list[dict]:  # type: ignore[no-untyped-def]
    events: list[dict] = []
    before = None
    for _ in range(50):
        q = {"limit": 1, **params}
        if before:
            q["before"] = before
        page = c.get(f"/api/v1/organizations/{org_id}/audit", params=q).json()
        events += page["events"]
        if not page["has_more"]:
            return events
        before = page["events"][-1]["occurred_at"]
    raise AssertionError("pagination did not finish")


def test_shared_staff_actions_in_another_org_are_not_visible(db_session):
    a, b, shared, admin_a, admin_b = _two_orgs_with_a_shared_member(db_session)
    s = _client(shared.username)
    in_a = _register(s, a.facility.id, 1)
    in_b = [_register(s, b.facility.id, n) for n in (2, 3, 4)]

    seen_a = admin_a.get(f"/api/v1/organizations/{a.org.id}/audit", params={"limit": 100}).json()["events"]
    seen_b = admin_b.get(f"/api/v1/organizations/{b.org.id}/audit", params={"limit": 100}).json()["events"]
    ids_a = {e["entity_id"] for e in seen_a}
    ids_b = {e["entity_id"] for e in seen_b}
    assert in_a in ids_a and not ids_a & set(in_b)
    assert set(in_b) <= ids_b and in_a not in ids_b


def test_another_organisations_id_is_refused(db_session):
    a, b, shared, admin_a, _ = _two_orgs_with_a_shared_member(db_session)
    _register(_client(shared.username), b.facility.id, 5)
    r = admin_a.get(f"/api/v1/organizations/{b.org.id}/audit")
    assert r.status_code == 404
    assert "events" not in r.text
    # Query parameters cannot widen the scope either.
    r = admin_a.get(
        f"/api/v1/organizations/{a.org.id}/audit",
        params={"organization_id": str(b.org.id), "org": str(b.org.id), "limit": 100},
    )
    assert r.status_code == 200
    assert str(b.facility.id) not in r.text


def test_filters_pages_and_counts_never_reach_another_org(db_session):
    a, b, shared, admin_a, _ = _two_orgs_with_a_shared_member(db_session)
    s = _client(shared.username)
    in_a = _register(s, a.facility.id, 6)
    in_b = {_register(s, b.facility.id, n) for n in (7, 8, 9)}
    # Denied attempt inside B by the shared member (a capability or scope
    # failure there) must not show up in A either.
    s.post("/api/v1/people", json={"full_name": "x", "facility_id": str(uuid.uuid4()), "phone": "1"}, headers=CSRF_HEADERS)

    # Filter by actor and action: only A's one event; has_more does not
    # betray B's three matching events.
    page = admin_a.get(
        f"/api/v1/organizations/{a.org.id}/audit",
        params={"actor_id": str(shared.id), "action": "create", "limit": 1},
    ).json()
    assert [e["entity_id"] for e in page["events"]] == [in_a]
    assert page["has_more"] is False

    # Paging one at a time through everything for this actor.
    paged = _all_pages(admin_a, a.org.id, actor_id=str(shared.id))
    assert in_a in {e["entity_id"] for e in paged}
    assert not {e["entity_id"] for e in paged} & in_b

    # Outcome filter.
    denied = admin_a.get(
        f"/api/v1/organizations/{a.org.id}/audit", params={"outcome": "DENIED", "actor_id": str(shared.id)}
    ).json()
    assert denied["events"] == [] and denied["has_more"] is False


def test_every_event_shown_belongs_to_the_organisation(db_session):
    a, b, shared, admin_a, admin_b = _two_orgs_with_a_shared_member(db_session)
    s = _client(shared.username)
    _register(s, a.facility.id, 10)
    _register(s, b.facility.id, 11)
    admin_b.get(f"/api/v1/organizations/{b.org.id}/audit")

    shown = admin_a.get(f"/api/v1/organizations/{a.org.id}/audit", params={"limit": 100}).json()["events"]
    assert shown
    rows = db_session.execute(
        select(AuditEvent).where(AuditEvent.id.in_([uuid.UUID(e["id"]) for e in shown]))
    ).scalars().all()
    assert len(rows) == len(shown)
    assert {r.organization_id for r in rows} == {a.org.id}


def test_events_record_the_facility_and_unscoped_events_are_never_shown(db_session):
    a, b, shared, admin_a, _ = _two_orgs_with_a_shared_member(db_session)
    s = _client(shared.username)
    pid = _register(s, a.facility.id, 12)
    db_session.expire_all()
    create = db_session.execute(
        select(AuditEvent).where(AuditEvent.entity_id == pid, AuditEvent.action == "create")
    ).scalar_one()
    assert (create.organization_id, create.facility_id) == (a.org.id, a.facility.id)

    # Sign-in is not any organisation's action: recorded unscoped, shown to no one.
    logins = db_session.execute(
        select(AuditEvent).where(AuditEvent.actor_staff_user_id == shared.id, AuditEvent.entity_type != "Person")
    ).scalars().all()
    unscoped = [e for e in logins if e.organization_id is None]
    assert unscoped
    shown = {e["id"] for e in admin_a.get(f"/api/v1/organizations/{a.org.id}/audit", params={"limit": 100}).json()["events"]}
    assert not shown & {str(e.id) for e in unscoped}


def test_scope_from_two_organisations_in_one_context_is_left_unscoped():
    org_a, org_b, fac = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    outside = audit_service.current_scope()

    def run() -> tuple:  # type: ignore[type-arg]
        # A brand-new, empty context, as AuditScopeMiddleware gives each
        # request (public API only; no private state is touched).
        audit_service.note_authorized_scope(org_a, fac)
        first = audit_service.current_scope()
        audit_service.note_authorized_scope(org_a, fac)
        same = audit_service.current_scope()
        audit_service.note_authorized_scope(org_b)
        return first, same, audit_service.current_scope()

    first, same, mixed = contextvars.Context().run(run)
    assert first == same == (org_a, fac)
    assert mixed == (None, None)
    # Nothing leaks out of that context.
    assert audit_service.current_scope() == outside


def test_scope_set_by_the_calling_thread_never_reaches_a_request(db_session):
    """Even if the code that drives the app has a scope set (here: this
    test thread claims to be authorized for org B), each request starts
    empty, so its events are attributed only by its own access checks."""
    a, b, shared, admin_a, admin_b = _two_orgs_with_a_shared_member(db_session)
    s = _client(shared.username)

    def drive_requests_from_a_context_authorized_for_b() -> str:
        # Public API only: the calling context claims org B. The test client
        # starts its portal thread inside this context, so without the
        # per-request reset the app would inherit it.
        audit_service.note_authorized_scope(b.org.id, b.facility.id)
        assert audit_service.current_scope() == (b.org.id, b.facility.id)
        registered = _register(s, a.facility.id, 13)
        login = TestClient(app).post(
            "/api/v1/auth/login", json={"username": shared.username, "password": PASSWORD}, headers=CSRF_HEADERS
        )
        assert login.status_code == 200
        return registered

    pid = contextvars.Context().run(drive_requests_from_a_context_authorized_for_b)
    db_session.expire_all()
    create = db_session.execute(
        select(AuditEvent).where(AuditEvent.entity_id == pid, AuditEvent.action == "create")
    ).scalar_one()
    assert (create.organization_id, create.facility_id) == (a.org.id, a.facility.id)
    b_events = admin_b.get(f"/api/v1/organizations/{b.org.id}/audit", params={"limit": 100}).json()["events"]
    assert all(e["actor_id"] != str(shared.id) for e in b_events)

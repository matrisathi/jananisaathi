"""Pre-Week-4 stabilization F1-F4 (registration, drafts, trends, 422s).

F1  organisation A / B isolation of trends data and of registration audit
    events; event scope always comes from server-side authorization, never
    from an id in the request.
F2  draft read, list, update and discard are audited, scoped to the draft's
    organisation, and carry no draft content.
F3  a disabled account (or one that does not work at the facility in a
    fitting role) cannot be put on a mother's care team.
F4  through the real endpoint: a rejected registration echoes no patient
    value.

All data is synthetic. Requires the suite's disposable local test database.
"""

import uuid
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.domain import permissions
from app.domain.permissions import Capability
from app.main import app
from app.models.audit import AuditEvent, AuditOutcome
from app.models.registration import CareAssignment
from app.models.staff import StaffMembership, StaffRole, StaffUser
from tests.conftest import CSRF_HEADERS
from tests.factories import make_facility, make_membership, make_mother, make_org_admin, make_staff, make_world

PASSWORD = "synthetic-password-123"
TRENDS = "/api/v1/overview/trends"
DRAFTS = "/api/v1/registration-drafts"


def _client(username: str) -> TestClient:
    c = TestClient(app)
    r = c.post("/api/v1/auth/login", json={"username": username, "password": PASSWORD}, headers=CSRF_HEADERS)
    assert r.status_code == 200, r.text
    return c


def _events(db, actor_id, action: str) -> list[AuditEvent]:  # type: ignore[no-untyped-def]
    db.expire_all()
    return list(
        db.execute(
            select(AuditEvent)
            .where(AuditEvent.actor_staff_user_id == actor_id, AuditEvent.action == action)
            .order_by(AuditEvent.occurred_at)
        ).scalars()
    )


def _last(db, actor_id, action: str) -> AuditEvent:  # type: ignore[no-untyped-def]
    events = _events(db, actor_id, action)
    assert events, f"no {action} event"
    return events[-1]


def _view_ids(admin: TestClient, org_id) -> set[str]:  # type: ignore[no-untyped-def]
    ids: set[str] = set()
    before = None
    for _ in range(200):
        q = {"limit": 50, **({"before": before} if before else {})}
        page = admin.get(f"/api/v1/organizations/{org_id}/audit", params=q)
        assert page.status_code == 200, page.text
        body = page.json()
        ids |= {e["id"] for e in body["events"]}
        if not body["has_more"]:
            return ids
        before = body["events"][-1]["occurred_at"]
    raise AssertionError("paging did not finish")


class _Two:
    """Organisation A and organisation B, each with one facility, staff and
    an organisation admin; A also has a second facility (A2)."""

    def __init__(self, db) -> None:  # type: ignore[no-untyped-def]
        tag = uuid.uuid4().hex[:5]
        self.a = make_world(db, f"a{tag}")
        self.b = make_world(db, f"b{tag}")
        self.a2 = make_facility(db, self.a.org, f"Synthetic Facility A2 {tag}")
        self.a2_coord = make_staff(db, f"a2c{tag}", full_name="Synthetic A2 Coordinator")
        make_membership(db, self.a2_coord, self.a2, StaffRole.COORDINATOR)
        self.asha = make_staff(db, f"asha{tag}", full_name="Synthetic ASHA A")
        make_membership(db, self.asha, self.a.facility, StaffRole.ASHA)
        admin_a, admin_b = make_staff(db, f"adma{tag}"), make_staff(db, f"admb{tag}")
        make_org_admin(db, admin_a, self.a.org)
        make_org_admin(db, admin_b, self.b.org)
        self.admin_a, self.admin_b = _client(admin_a.username), _client(admin_b.username)


@pytest.fixture
def two(db_session) -> _Two:  # type: ignore[no-untyped-def]
    return _Two(db_session)


def _registration(facility_id, **extra: object) -> dict:  # type: ignore[no-untyped-def]
    return {
        "facility_id": str(facility_id),
        "identity": {"full_name": "Synthetic Isolation Mother", "age_precision": "UNKNOWN"},
        "pregnancy": {"pregnancy_status": "REPORTED", "registration_source": "WALK_IN"},
        **extra,
    }


def _register(c: TestClient, body: dict):  # type: ignore[no-untyped-def]
    return c.post("/api/v1/registrations", json=body, headers=CSRF_HEADERS)


# --- F1: trends --------------------------------------------------------------------------------


def test_trends_data_and_audit_stay_in_the_callers_organisation(two, db_session):
    make_mother(db_session, two.a, "Synthetic Trend Mother A", "+910000071001")
    make_mother(db_session, two.a, "Synthetic Trend Mother A2", "+910000071002")
    a, b = _client(two.a.coordinator.username), _client(two.b.coordinator.username)

    body_a, body_b = a.get(TRENDS).json(), b.get(TRENDS).json()
    assert body_a["tiles"]["active_pregnancies"] == 2
    assert body_b["tiles"]["active_pregnancies"] == 0 and sum(body_b["registrations"]) == 0

    ev_a = _last(db_session, two.a.coordinator.id, "overview_trends")
    ev_b = _last(db_session, two.b.coordinator.id, "overview_trends")
    assert (ev_a.organization_id, ev_a.facility_id) == (two.a.org.id, two.a.facility.id)
    assert (ev_b.organization_id, ev_b.facility_id) == (two.b.org.id, two.b.facility.id)
    assert "Synthetic" not in str(ev_a.metadata_json)

    view_a, view_b = _view_ids(two.admin_a, two.a.org.id), _view_ids(two.admin_b, two.b.org.id)
    assert str(ev_a.id) in view_a and str(ev_a.id) not in view_b
    assert str(ev_b.id) in view_b and str(ev_b.id) not in view_a


def test_an_admin_cannot_open_another_organisations_audit(two):
    assert two.admin_b.get(f"/api/v1/organizations/{two.a.org.id}/audit").status_code == 404


# --- F1: registration audit scope --------------------------------------------------------------


def test_registration_event_is_scoped_by_the_server_not_the_request(two, db_session):
    a = _client(two.a.coordinator.username)
    # An organisation id in the body is not part of the schema and is ignored;
    # scope comes from the facility the server authorized.
    r = _register(a, _registration(two.a.facility.id, organization_id=str(two.b.org.id)))
    assert r.status_code == 201, r.text
    ev = _last(db_session, two.a.coordinator.id, "registration.create")
    assert ev.outcome is AuditOutcome.SUCCESS
    assert (ev.organization_id, ev.facility_id) == (two.a.org.id, two.a.facility.id)
    assert "Synthetic Isolation Mother" not in str(ev.metadata_json)
    assert str(ev.id) in _view_ids(two.admin_a, two.a.org.id)
    assert str(ev.id) not in _view_ids(two.admin_b, two.b.org.id)

    read = a.get(f"/api/v1/pregnancy-episodes/{r.json()['episode_id']}/registration")
    assert read.status_code == 200
    ev_read = _last(db_session, two.a.coordinator.id, "registration.read")
    assert ev_read.organization_id == two.a.org.id


def test_cross_organisation_registration_attempts_are_refused_and_left_unscoped(two, db_session):
    """Characterization of the approved policy: refusals across organisations
    are not attributed to either organisation (open decision P-B)."""
    episode = _register(_client(two.a.coordinator.username), _registration(two.a.facility.id)).json()["episode_id"]
    b = _client(two.b.coordinator.username)

    assert _register(b, _registration(two.a.facility.id)).status_code == 404
    assert b.get(f"/api/v1/pregnancy-episodes/{episode}/registration").status_code == 404

    for action in ("registration.create", "registration.read"):
        ev = _last(db_session, two.b.coordinator.id, action)
        assert ev.outcome is AuditOutcome.DENIED and ev.organization_id is None
        assert str(ev.id) not in _view_ids(two.admin_a, two.a.org.id)
        assert str(ev.id) not in _view_ids(two.admin_b, two.b.org.id)


def test_same_organisation_refusal_is_visible_to_that_organisation(two, db_session):
    a2 = _client(two.a2_coord.username)
    assert _register(a2, _registration(two.a.facility.id)).status_code == 404
    ev = _last(db_session, two.a2_coord.id, "registration.create")
    assert ev.outcome is AuditOutcome.DENIED and ev.organization_id == two.a.org.id
    assert str(ev.id) in _view_ids(two.admin_a, two.a.org.id)
    assert str(ev.id) not in _view_ids(two.admin_b, two.b.org.id)


# --- F2: drafts ---------------------------------------------------------------------------------

DRAFT_SECRETS = ("Synthetic Draft Patient", "91-5555-0000-1111", "House 9, Synthetic Lane")


def _draft_body(facility_id) -> dict:  # type: ignore[no-untyped-def]
    return {
        "facility_id": str(facility_id),
        "label": DRAFT_SECRETS[0],
        "current_step": 2,
        "data": {"identity": {"full_name": DRAFT_SECRETS[0], "abha_id": DRAFT_SECRETS[1], "address_line": DRAFT_SECRETS[2]}},
    }


def test_every_draft_action_is_audited_in_scope_without_content(two, db_session):
    c = _client(two.a.coordinator.username)
    d = c.post(DRAFTS, json=_draft_body(two.a.facility.id), headers=CSRF_HEADERS).json()
    assert c.get(DRAFTS, params={"facility_id": str(two.a.facility.id)}).status_code == 200
    assert c.get(f"{DRAFTS}/{d['id']}").status_code == 200
    upd = c.put(
        f"{DRAFTS}/{d['id']}",
        json={"expected_version": d["version"], "label": DRAFT_SECRETS[0], "current_step": 3, "data": _draft_body(two.a.facility.id)["data"]},
        headers=CSRF_HEADERS,
    )
    assert upd.status_code == 200
    assert c.post(f"{DRAFTS}/{d['id']}/discard", headers=CSRF_HEADERS).status_code == 204

    view_a, view_b = _view_ids(two.admin_a, two.a.org.id), _view_ids(two.admin_b, two.b.org.id)
    for action in ("draft_save", "draft_list", "draft_read", "draft_update", "draft_discard"):
        ev = _last(db_session, two.a.coordinator.id, f"registration.{action}")
        assert ev.outcome is AuditOutcome.SUCCESS
        assert ev.actor_staff_user_id == two.a.coordinator.id
        assert (ev.organization_id, ev.facility_id) == (two.a.org.id, two.a.facility.id), action
        assert ev.entity_type == "RegistrationDraft"
        assert ev.entity_id == (None if action == "draft_list" else d["id"])
        for secret in DRAFT_SECRETS:
            assert secret not in str(ev.metadata_json)
        assert str(ev.id) in view_a and str(ev.id) not in view_b
    assert _last(db_session, two.a.coordinator.id, "registration.draft_list").metadata_json == {"count": 1}


def test_someone_elses_draft_is_404_and_the_attempt_is_audited(two, db_session):
    d = _client(two.a.coordinator.username).post(DRAFTS, json=_draft_body(two.a.facility.id), headers=CSRF_HEADERS).json()

    # Same facility, not the author: refused, visible to organisation A.
    nurse = _client(two.a.nurse.username)
    assert nurse.get(f"{DRAFTS}/{d['id']}").status_code == 404
    assert nurse.post(f"{DRAFTS}/{d['id']}/discard", headers=CSRF_HEADERS).status_code == 404
    for action in ("registration.draft_read", "registration.draft_discard"):
        ev = _last(db_session, two.a.nurse.id, action)
        assert ev.outcome is AuditOutcome.DENIED and ev.metadata_json == {"reason": "not_author"}
        assert ev.organization_id == two.a.org.id

    # Another organisation: refused, unscoped (policy P-B).
    other = _client(two.b.coordinator.username)
    assert other.get(f"{DRAFTS}/{d['id']}").status_code == 404
    ev = _last(db_session, two.b.coordinator.id, "registration.draft_read")
    assert ev.outcome is AuditOutcome.DENIED and ev.organization_id is None
    assert other.get(DRAFTS, params={"facility_id": str(two.a.facility.id)}).status_code == 404
    assert _last(db_session, two.b.coordinator.id, "registration.draft_list").outcome is AuditOutcome.DENIED

    # The draft itself was untouched.
    assert _client(two.a.coordinator.username).get(f"{DRAFTS}/{d['id']}").json()["data"] == _draft_body(two.a.facility.id)["data"]


def test_author_who_left_the_facility_cannot_resume_the_draft(two, db_session):
    c = _client(two.a.coordinator.username)
    d = c.post(DRAFTS, json=_draft_body(two.a.facility.id), headers=CSRF_HEADERS).json()
    membership = db_session.execute(
        select(StaffMembership).where(StaffMembership.staff_user_id == two.a.coordinator.id)
    ).scalar_one()
    membership.active = False
    db_session.commit()
    assert c.get(f"{DRAFTS}/{d['id']}").status_code == 404
    ev = _last(db_session, two.a.coordinator.id, "registration.draft_read")
    assert ev.outcome is AuditOutcome.DENIED and ev.metadata_json == {"reason": "not_authorized"}


def test_draft_update_needs_register_mother_at_the_time_of_saving(two, db_session, monkeypatch):
    c = _client(two.a.coordinator.username)
    d = c.post(DRAFTS, json=_draft_body(two.a.facility.id), headers=CSRF_HEADERS).json()
    # No role lacks REGISTER_MOTHER today; remove it for this test only.
    monkeypatch.setitem(
        permissions.ROLE_CAPABILITIES, "COORDINATOR", permissions.ROLE_CAPABILITIES["COORDINATOR"] - {Capability.REGISTER_MOTHER}
    )
    r = c.put(
        f"{DRAFTS}/{d['id']}",
        json={"expected_version": d["version"], "label": "x", "current_step": 3, "data": {}},
        headers=CSRF_HEADERS,
    )
    assert r.status_code == 403
    ev = _last(db_session, two.a.coordinator.id, "registration.draft_update")
    assert ev.outcome is AuditOutcome.DENIED and ev.organization_id == two.a.org.id


# --- F3: care-team assignment ---------------------------------------------------------------------


def _with_asha(facility_id, asha_id) -> dict:  # type: ignore[no-untyped-def]
    return _registration(facility_id, assignment={"asha_staff_user_id": str(asha_id)})


def _assignment(db, episode_id):  # type: ignore[no-untyped-def]
    db.expire_all()
    return db.execute(select(CareAssignment).where(CareAssignment.episode_id == uuid.UUID(episode_id))).scalar_one_or_none()


def test_active_asha_at_the_facility_can_be_assigned(two, db_session):
    r = _register(_client(two.a.coordinator.username), _with_asha(two.a.facility.id, two.asha.id))
    assert r.status_code == 201, r.text
    assert _assignment(db_session, r.json()["episode_id"]).asha_staff_user_id == two.asha.id


def _disable(db, staff_id) -> None:  # type: ignore[no-untyped-def]
    user = db.get(StaffUser, staff_id)
    user.active = False
    db.commit()


def test_disabled_account_cannot_be_assigned_at_registration(two, db_session):
    _disable(db_session, two.asha.id)  # membership is still active: only the account is disabled
    r = _register(_client(two.a.coordinator.username), _with_asha(two.a.facility.id, two.asha.id))
    assert r.status_code == 422
    assert r.json()["detail"] == "Choose a asha who works at this facility."  # same wording: no account-state leak


def test_disabled_account_cannot_be_assigned_later_and_existing_team_is_kept(two, db_session):
    c = _client(two.a.coordinator.username)
    ep = _register(c, _with_asha(two.a.facility.id, two.asha.id)).json()["episode_id"]
    before = _assignment(db_session, ep)
    other_asha = make_staff(db_session, f"asha2{uuid.uuid4().hex[:5]}", full_name="Synthetic ASHA Disabled")
    make_membership(db_session, other_asha, two.a.facility, StaffRole.ASHA)
    _disable(db_session, other_asha.id)
    r = c.put(
        f"/api/v1/pregnancy-episodes/{ep}/care-assignment",
        json={"expected_version": before.version, "asha_staff_user_id": str(other_asha.id)},
        headers=CSRF_HEADERS,
    )
    assert r.status_code == 422
    assert _assignment(db_session, ep).asha_staff_user_id == two.asha.id


@pytest.mark.parametrize("case", ["other_facility_same_org", "other_organisation", "wrong_role", "revoked_membership", "unknown_id"])
def test_staff_who_do_not_fit_cannot_be_assigned(two, db_session, case):
    if case == "other_facility_same_org":
        staff_id = two.a2_coord.id  # active, but works at A2
        field = "coordinator_staff_user_id"
    elif case == "other_organisation":
        staff_id, field = two.b.nurse.id, "nurse_staff_user_id"
    elif case == "wrong_role":
        staff_id, field = two.a.nurse.id, "asha_staff_user_id"
    elif case == "revoked_membership":
        m = db_session.execute(select(StaffMembership).where(StaffMembership.staff_user_id == two.asha.id)).scalar_one()
        m.active = False
        db_session.commit()
        staff_id, field = two.asha.id, "asha_staff_user_id"
    else:
        staff_id, field = uuid.uuid4(), "doctor_staff_user_id"
    body = _registration(two.a.facility.id, assignment={field: str(staff_id)})
    assert _register(_client(two.a.coordinator.username), body).status_code == 422


def test_unauthorized_callers_cannot_change_the_care_team(two, db_session, monkeypatch):
    c = _client(two.a.coordinator.username)
    ep = _register(c, _with_asha(two.a.facility.id, two.asha.id)).json()["episode_id"]
    version = _assignment(db_session, ep).version
    put = {"expected_version": version, "asha_staff_user_id": None}

    # Not a member of the facility (another organisation, or another facility).
    for outsider in (two.b.coordinator, two.a2_coord):
        r = _client(outsider.username).put(f"/api/v1/pregnancy-episodes/{ep}/care-assignment", json=put, headers=CSRF_HEADERS)
        assert r.status_code == 404
    # A member whose role lacks REGISTER_MOTHER (none today; removed for this test).
    monkeypatch.setitem(
        permissions.ROLE_CAPABILITIES, "NURSE", permissions.ROLE_CAPABILITIES["NURSE"] - {Capability.REGISTER_MOTHER}
    )
    r = _client(two.a.nurse.username).put(f"/api/v1/pregnancy-episodes/{ep}/care-assignment", json=put, headers=CSRF_HEADERS)
    assert r.status_code == 403
    assert _assignment(db_session, ep).asha_staff_user_id == two.asha.id


# --- F4: through the real endpoint ----------------------------------------------------------------


def test_rejected_registration_echoes_no_patient_value(two):
    lmp = (date.today() - timedelta(weeks=60)).isoformat()
    secrets = ("Synthetic Echo Patient", "91-7777-6666-5555", "House 3, Synthetic Market Road", "Synthechovillage", "1998-02-03", lmp)
    body = {
        "facility_id": str(two.a.facility.id),
        "identity": {
            "full_name": secrets[0], "abha_id": secrets[1], "address_line": secrets[2], "village": secrets[3],
            "age_precision": "UNKNOWN", "date_of_birth": secrets[4], "phone": "+91 98765 11111",
        },
        "pregnancy": {"pregnancy_status": "REPORTED", "registration_source": "WALK_IN", "lmp_date": lmp},
    }
    r = _register(_client(two.a.coordinator.username), body)
    assert r.status_code == 422
    for value in (*secrets, "9876511111"):
        assert value not in r.text
    locs = {tuple(e["loc"]) for e in r.json()["detail"]}
    assert ("body", "identity") in locs and ("body", "pregnancy") in locs

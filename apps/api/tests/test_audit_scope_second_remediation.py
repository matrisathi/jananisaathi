"""Second remediation C4 (audit event scope) and §4 (role change for a
disabled account).

C4: events that the first remediation left unscoped, and therefore invisible
in every organisation's audit view, now carry the organisation of the
validated access context: inbox reads and media playback, people search
within one organisation, and refusals by someone who belongs to the target's
own organisation. Events that span organisations stay unscoped; who may see
them is a policy decision (see second-remediation/AUDIT_EVENT_SCOPE_REVIEW.md).
Tests marked "characterization" pin that current behaviour; they are not a
policy.

All data is synthetic. Requires the suite's disposable local test database.
"""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import settings
from app.main import app
from app.models.audit import AuditEvent, AuditOutcome
from app.models.staff import StaffMembership, StaffRole
from app.services.file_store import LocalDiskFileStore, get_file_store
from app.services.messaging import inbound
from tests.conftest import CSRF_HEADERS
from tests.factories import make_facility, make_membership, make_mother, make_org_admin, make_staff, make_world
from tests.messaging_helpers import FakeProvider, app_sessions
from tests.test_messaging_inbox import OGG, SECRET, _items, _payload, _post, _voice, _world

PASSWORD = "synthetic-password-123"


@pytest.fixture(autouse=True)
def _messaging_on(monkeypatch, tmp_path):  # type: ignore[no-untyped-def]
    monkeypatch.setattr(settings, "messaging_provider", "meta")
    monkeypatch.setattr(settings, "whatsapp_app_secret", SECRET)
    monkeypatch.setattr(settings, "whatsapp_verify_token", "verify-me")
    app.dependency_overrides[get_file_store] = lambda: LocalDiskFileStore(tmp_path)
    yield
    app.dependency_overrides.pop(get_file_store, None)


def _client(username: str) -> TestClient:
    c = TestClient(app)
    r = c.post("/api/v1/auth/login", json={"username": username, "password": PASSWORD}, headers=CSRF_HEADERS)
    assert r.status_code == 200, r.text
    return c


def _admin(db, org) -> TestClient:  # type: ignore[no-untyped-def]
    admin = make_staff(db, f"adm_{uuid.uuid4().hex[:6]}")
    make_org_admin(db, admin, org)
    return _client(admin.username)


def _events(db, actor_id, action: str) -> list[AuditEvent]:  # type: ignore[no-untyped-def]
    db.expire_all()
    return list(
        db.execute(
            select(AuditEvent)
            .where(AuditEvent.actor_staff_user_id == actor_id, AuditEvent.action == action)
            .order_by(AuditEvent.occurred_at)
        ).scalars()
    )


def _view_ids(admin: TestClient, org_id, **params) -> set[str]:  # type: ignore[no-untyped-def]
    """Every event id the org view returns, paging one at a time (so paging
    and has_more are exercised, not just one big page)."""
    ids: set[str] = set()
    before = None
    for _ in range(500):
        q = {"limit": 1, **params, **({"before": before} if before else {})}
        page = admin.get(f"/api/v1/organizations/{org_id}/audit", params=q)
        assert page.status_code == 200, page.text
        body = page.json()
        ids |= {e["id"] for e in body["events"]}
        if not body["has_more"]:
            return ids
        before = body["events"][-1]["occurred_at"]
    raise AssertionError("paging did not finish")


# --- inbox: read, media playback, same-org and cross-org refusals -------------------------


def _voice_item(db, tmp_path):  # type: ignore[no-untyped-def]
    w, first, _ = _world(db)
    _post(_payload([_voice()]))
    assert inbound.fetch_pending_media(app_sessions(), lambda _: FakeProvider(media=OGG), LocalDiskFileStore(tmp_path)) == 1
    return w, _items(db)[0]


def test_inbox_read_and_media_playback_are_scoped_to_the_organisation(db_session, tmp_path):
    w, item = _voice_item(db_session, tmp_path)
    coord = _client(w.coordinator.username)
    assert coord.get(f"/api/v1/inbox/{item.id}").status_code == 200
    assert coord.get(f"/api/v1/inbox/{item.id}/media").status_code == 200

    for action in ("inbox.read", "inbox.media"):
        (event,) = [e for e in _events(db_session, w.coordinator.id, action) if e.outcome is AuditOutcome.SUCCESS]
        assert event.organization_id == w.org.id
        # The facility is recorded only when the item sits at the facility
        # of the membership that made it visible.
        assert event.facility_id == item.facility_id

    other = make_world(db_session, f"ox{uuid.uuid4().hex[:4]}")
    shown_a = _view_ids(_admin(db_session, w.org), w.org.id, action="inbox.media")
    shown_b = _view_ids(_admin(db_session, other.org), other.org.id, action="inbox.media")
    media_ids = {str(e.id) for e in _events(db_session, w.coordinator.id, "inbox.media")}
    assert media_ids <= shown_a
    assert not media_ids & shown_b


def test_same_organisation_refusal_is_visible_to_that_organisation(db_session, tmp_path):
    """The nurse works at the same facility but may not open the unlinked
    queue: the refusal is this organisation's event."""
    w, item = _voice_item(db_session, tmp_path)
    assert _client(w.nurse.username).get(f"/api/v1/inbox/{item.id}/media").status_code == 404

    (denied,) = _events(db_session, w.nurse.id, "inbox.media")
    assert denied.outcome is AuditOutcome.DENIED
    assert denied.organization_id == w.org.id
    assert str(denied.id) in _view_ids(_admin(db_session, w.org), w.org.id, outcome="DENIED")


def test_cross_organisation_inbox_refusal_stays_unscoped_characterization(db_session, tmp_path):
    """Characterization (policy open): a refusal by someone with no tie to
    the item's organisation is shown to neither organisation."""
    w, item = _voice_item(db_session, tmp_path)
    stranger = make_world(db_session, f"st{uuid.uuid4().hex[:4]}")
    assert _client(stranger.coordinator.username).get(f"/api/v1/inbox/{item.id}/media").status_code == 404

    (denied,) = _events(db_session, stranger.coordinator.id, "inbox.media")
    assert denied.outcome is AuditOutcome.DENIED and denied.organization_id is None
    assert str(denied.id) not in _view_ids(_admin(db_session, w.org), w.org.id)
    assert str(denied.id) not in _view_ids(_admin(db_session, stranger.org), stranger.org.id)


# --- people search ------------------------------------------------------------------------


def _search(c: TestClient) -> None:
    assert c.get("/api/v1/people", params={"full_name": "Synthetic"}).status_code == 200


def test_people_search_within_one_facility_is_scoped(db_session):
    w = make_world(db_session, f"ps{uuid.uuid4().hex[:4]}")
    make_mother(db_session, w, "Synthetic Search Mother", "+919000000951")
    _search(_client(w.coordinator.username))

    (event,) = _events(db_session, w.coordinator.id, "search")
    assert (event.organization_id, event.facility_id) == (w.org.id, w.facility.id)
    other = make_world(db_session, f"po{uuid.uuid4().hex[:4]}")
    assert str(event.id) in _view_ids(_admin(db_session, w.org), w.org.id, action="search")
    assert str(event.id) not in _view_ids(_admin(db_session, other.org), other.org.id, action="search")


def test_people_search_across_two_facilities_of_one_org_records_the_org_only(db_session):
    w = make_world(db_session, f"pf{uuid.uuid4().hex[:4]}")
    second = make_facility(db_session, w.org, "Synthetic Second Facility")
    make_membership(db_session, w.coordinator, second, StaffRole.COORDINATOR)
    _search(_client(w.coordinator.username))
    (event,) = _events(db_session, w.coordinator.id, "search")
    assert (event.organization_id, event.facility_id) == (w.org.id, None)


def test_people_search_across_organisations_stays_unscoped_characterization(db_session):
    """Characterization (policy open): one search over two organisations'
    facilities is attributed to neither."""
    a = make_world(db_session, f"pa{uuid.uuid4().hex[:4]}")
    b = make_world(db_session, f"pb{uuid.uuid4().hex[:4]}")
    shared = make_staff(db_session, f"sh_{uuid.uuid4().hex[:5]}")
    make_membership(db_session, shared, a.facility, StaffRole.COORDINATOR)
    make_membership(db_session, shared, b.facility, StaffRole.COORDINATOR)
    _search(_client(shared.username))
    (event,) = _events(db_session, shared.id, "search")
    assert (event.organization_id, event.facility_id) == (None, None)
    for world in (a, b):
        assert str(event.id) not in _view_ids(_admin(db_session, world.org), world.org.id)


# --- record access refusals: same organisation vs another organisation ----------------------


def test_same_org_member_probing_another_facility_is_visible_to_the_org(db_session):
    w = make_world(db_session, f"pr{uuid.uuid4().hex[:4]}")
    second = make_facility(db_session, w.org, "Synthetic Other Facility")
    second_world = type(w)(w.org, second, w.coordinator, w.doctor, w.nurse)
    mother, _ = make_mother(db_session, second_world, "Synthetic Probe Mother", "+919000000952")
    probe = make_staff(db_session, f"pb_{uuid.uuid4().hex[:5]}")
    make_membership(db_session, probe, w.facility, StaffRole.NURSE)  # member of facility 1 only

    assert _client(probe.username).get(f"/api/v1/people/{mother.id}").status_code == 404
    denied = [e for e in _events(db_session, probe.id, "read") if e.outcome is AuditOutcome.DENIED]
    assert denied, "a refused read is audited"
    assert all((e.organization_id, e.facility_id) == (w.org.id, second.id) for e in denied)
    shown = _view_ids(_admin(db_session, w.org), w.org.id, outcome="DENIED")
    assert {str(e.id) for e in denied} <= shown


def test_cross_org_record_probe_is_not_shown_to_either_org_characterization(db_session):
    a = make_world(db_session, f"ca{uuid.uuid4().hex[:4]}")
    b = make_world(db_session, f"cb{uuid.uuid4().hex[:4]}")
    mother_b, _ = make_mother(db_session, b, "Synthetic Cross Mother", "+919000000953")
    assert _client(a.coordinator.username).get(f"/api/v1/people/{mother_b.id}").status_code == 404
    denied = [e for e in _events(db_session, a.coordinator.id, "read") if e.outcome is AuditOutcome.DENIED]
    assert denied and all(e.organization_id is None for e in denied)
    for world in (a, b):
        assert not {str(e.id) for e in denied} & _view_ids(_admin(db_session, world.org), world.org.id)


# --- caregiver grants ------------------------------------------------------------------------


def _grant(c: TestClient, mother, caregiver):  # type: ignore[no-untyped-def]
    return c.post(
        f"/api/v1/people/{mother.id}/caregiver-grants",
        json={
            "grantee_person_id": str(caregiver.id),
            "scopes": ["NEXT_ACTION", "BIRTH_PLAN"],
            "verification_method": "IN_PERSON_DOCUMENT",
            "consent_confirmed": True,
        },
        headers=CSRF_HEADERS,
    )


def test_same_org_caregiver_grant_is_scoped(db_session):
    w = make_world(db_session, f"cg{uuid.uuid4().hex[:4]}")
    mother, _ = make_mother(db_session, w, "Synthetic Grant Mother", "+919000000954")
    sister, _ = make_mother(db_session, w, "Synthetic Grant Sister", "+919000000955")
    assert _grant(_client(w.coordinator.username), mother, sister).status_code == 201
    (event,) = [e for e in _events(db_session, w.coordinator.id, "grant_caregiver") if e.outcome is AuditOutcome.SUCCESS]
    assert (event.organization_id, event.facility_id) == (w.org.id, w.facility.id)


def test_cross_org_caregiver_grant_is_unscoped_characterization(db_session):
    """Characterization (policy open: should cross-organisation grants exist,
    and who sees them?). Subject in A, grantee in B, by someone in both: the
    access checks prove two organisations, so the event is left unscoped."""
    a = make_world(db_session, f"ga{uuid.uuid4().hex[:4]}")
    b = make_world(db_session, f"gb{uuid.uuid4().hex[:4]}")
    shared = make_staff(db_session, f"gs_{uuid.uuid4().hex[:5]}")
    make_membership(db_session, shared, a.facility, StaffRole.COORDINATOR)
    make_membership(db_session, shared, b.facility, StaffRole.COORDINATOR)
    mother_a, _ = make_mother(db_session, a, "Synthetic Mother A", "+919000000956")
    sister_b, _ = make_mother(db_session, b, "Synthetic Sister B", "+919000000957")

    assert _grant(_client(shared.username), mother_a, sister_b).status_code == 201
    (event,) = [e for e in _events(db_session, shared.id, "grant_caregiver") if e.outcome is AuditOutcome.SUCCESS]
    assert (event.organization_id, event.facility_id) == (None, None)
    for world in (a, b):
        assert str(event.id) not in _view_ids(_admin(db_session, world.org), world.org.id)


# --- §4: no new membership for a disabled account ---------------------------------------------


def test_role_change_for_a_disabled_account_is_refused(db_session):
    w = make_world(db_session, f"dr{uuid.uuid4().hex[:4]}")
    admin = _admin(db_session, w.org)
    target = make_staff(db_session, f"off_{uuid.uuid4().hex[:5]}", active=False)
    membership = make_membership(db_session, target, w.facility, StaffRole.ASHA)

    r = admin.post(
        f"/api/v1/facilities/{w.facility.id}/memberships/{membership.id}/role", json={"role": "DOCTOR"}, headers=CSRF_HEADERS
    )
    assert r.status_code == 409 and r.json()["detail"] == "This account is disabled."
    db_session.expire_all()
    rows = db_session.execute(select(StaffMembership).where(StaffMembership.staff_user_id == target.id)).scalars().all()
    assert [(m.role, m.active, m.revoked_at) for m in rows] == [(StaffRole.ASHA, True, None)]


def test_role_change_for_an_active_account_still_works(db_session):
    w = make_world(db_session, f"da{uuid.uuid4().hex[:4]}")
    admin = _admin(db_session, w.org)
    old = db_session.execute(select(StaffMembership).where(StaffMembership.staff_user_id == w.nurse.id)).scalar_one()
    r = admin.post(f"/api/v1/facilities/{w.facility.id}/memberships/{old.id}/role", json={"role": "ANM"}, headers=CSRF_HEADERS)
    assert r.status_code == 200 and r.json()["role"] == "ANM"


def test_overview_summary_within_one_org_is_scoped(db_session):
    w = make_world(db_session, f"ov{uuid.uuid4().hex[:4]}")
    assert _client(w.coordinator.username).get("/api/v1/overview/summary").status_code == 200
    (event,) = _events(db_session, w.coordinator.id, "overview_summary")
    assert (event.organization_id, event.facility_id) == (w.org.id, w.facility.id)

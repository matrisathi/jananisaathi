"""Regression tests for defects found by the Week 1-5 verification campaign
(docs/verification/e2e-week1-week5/DEFECTS_AND_REMEDIATION.md). Synthetic
data only; requires the suite's disposable local test database."""

import threading
import uuid
from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import app
from app.models.birth import LossReport, MessagePause
from app.models.staff import StaffRole
from tests.conftest import CSRF_HEADERS
from tests.factories import make_membership, make_mother, make_staff, make_world

PASSWORD = "synthetic-password-123"


def _client(username: str) -> TestClient:
    c = TestClient(app, raise_server_exceptions=False)
    assert c.post("/api/v1/auth/login", json={"username": username, "password": PASSWORD}, headers=CSRF_HEADERS).status_code == 200
    return c


def test_D02_dating_refuses_a_future_lmp_like_registration_does(db_session):
    w = make_world(db_session, f"d2{uuid.uuid4().hex[:4]}")
    _p, ep = make_mother(db_session, w, "Synthetic D02 Mother", "+919000000201")
    c = _client(w.nurse.username)
    future = {"lmp_date": str(date.today() + timedelta(days=3)), "precision": "EXACT", "evidence": "SELF_REPORTED"}
    r = c.post(f"/api/v1/pregnancy-episodes/{ep.id}/dating", json=future, headers=CSRF_HEADERS)
    assert r.status_code == 422 and "cannot be in the future" in r.text
    ok = c.post(f"/api/v1/pregnancy-episodes/{ep.id}/dating", json={**future, "lmp_date": str(date.today() - timedelta(weeks=8))}, headers=CSRF_HEADERS)
    assert ok.status_code == 201
    doc = _client(w.doctor.username)
    corr = doc.post(f"/api/v1/pregnancy-episodes/{ep.id}/dating/correct", json={**future, "expected_version": ok.json()["version"]}, headers=CSRF_HEADERS)
    assert corr.status_code == 422
    # A future EDD stays allowed (it is a due date).
    edd = c.post(f"/api/v1/pregnancy-episodes/{ep.id}/dating/correct", json={"edd": str(date.today() + timedelta(days=100)), "precision": "EXACT",
                                                                               "evidence": "SELF_REPORTED", "expected_version": ok.json()["version"]}, headers=CSRF_HEADERS)
    assert edd.status_code in (201, 403)  # 403 only if correction needs a clinician; never a date-validation 422


def test_D04_concurrent_loss_reports_never_return_500(db_session):
    w = make_world(db_session, f"d4{uuid.uuid4().hex[:4]}")
    _p, ep = make_mother(db_session, w, "Synthetic D04 Mother", "+919000000401")
    names = []
    for i in range(3):
        s = make_staff(db_session, f"d4asha{i}{uuid.uuid4().hex[:4]}")
        make_membership(db_session, s, w.facility, StaffRole.ASHA)
        names.append(s.username)
    clients = [_client(n) for n in names]
    out: list[int] = [0, 0, 0]
    barrier = threading.Barrier(3)

    def go(i: int) -> None:
        barrier.wait()
        out[i] = clients[i].post(f"/api/v1/pregnancy-episodes/{ep.id}/loss-reports",
                                 json={"reported_kind": "UNKNOWN", "report_source": "FAMILY"}, headers=CSRF_HEADERS).status_code

    ts = [threading.Thread(target=go, args=(i,)) for i in range(3)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert 500 not in out, out
    assert sorted(out).count(201) == 1 and all(c in (200, 201) for c in out), out
    db_session.expire_all()
    assert len(db_session.execute(select(LossReport).where(LossReport.episode_id == ep.id)).scalars().all()) == 1
    assert len(db_session.execute(select(MessagePause).where(MessagePause.episode_id == ep.id)).scalars().all()) == 1

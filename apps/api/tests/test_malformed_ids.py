"""Verification campaign D-01: a malformed record id is a 404, never a 500,
on every person and pregnancy route (path and body ids). Synthetic data only."""

import uuid

import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.conftest import CSRF_HEADERS
from tests.factories import make_world

PASSWORD = "synthetic-password-123"


@pytest.fixture
def coord(db_session) -> TestClient:  # type: ignore[no-untyped-def]
    w = make_world(db_session, f"mi{uuid.uuid4().hex[:4]}")
    c = TestClient(app, raise_server_exceptions=False)
    assert c.post("/api/v1/auth/login", json={"username": w.coordinator.username, "password": PASSWORD}, headers=CSRF_HEADERS).status_code == 200
    return c


@pytest.mark.parametrize("url", ["/api/v1/pregnancy-episodes/not-a-uuid", "/api/v1/people/not-a-uuid", "/api/v1/people/not-a-uuid/episodes"])
def test_malformed_path_ids_are_404(coord, url):
    assert coord.get(url).status_code == 404


def test_malformed_body_ids_are_404(coord):
    r1 = coord.post("/api/v1/people", json={"full_name": "Synthetic Person", "facility_id": "not-a-uuid", "phone": "+919000000001"}, headers=CSRF_HEADERS)
    r2 = coord.post("/api/v1/pregnancy-episodes", json={"person_id": "not-a-uuid"}, headers=CSRF_HEADERS)
    assert (r1.status_code, r2.status_code) == (404, 404)

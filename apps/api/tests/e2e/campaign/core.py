"""Verification-campaign harness core (not collected by pytest).

Drives the RUNNING local API over real HTTP as each synthetic user, records
PASS/FAIL/PARTIAL/BLOCKED/NOT_TESTED per check with short evidence, tracks
which API routes were exercised, and reads the database READ-ONLY (app role)
to confirm persistence. Setup that the API cannot do (a second organisation,
disabling an account, a messaging channel) uses the migrator role and is
recorded as setup, never as a verified result.

Safety: refuses to run unless the DB target passes the project's fail-closed
local-only check and the database name is the disposable `matrisathi_verify`.
Synthetic data only. Never prints passwords.
"""

import json
import os
import re
import time
from pathlib import Path
from typing import Any

import httpx

from app.core.config import settings
from app.core.startup_checks import check_entry_point_settings

API = os.environ.get("VERIFY_API", "http://127.0.0.1:8001/api/v1")
CSRF = {"X-MatriSathi-Client": "web"}
ROOT = Path(__file__).resolve().parents[5]
EVIDENCE = ROOT / "docs" / "verification" / "e2e-week1-week5" / "evidence"
STATE = EVIDENCE / "campaign_state.json"
PASSWORD = os.environ.get("SEED_PASSWORD", "")


def guard() -> None:
    check_entry_point_settings(settings)
    if not settings.database_url_app.endswith("/matrisathi_verify") or "localhost" not in settings.database_url_app:
        raise SystemExit("Refusing: the campaign runs only against localhost .../matrisathi_verify")
    if not PASSWORD:
        raise SystemExit("Set SEED_PASSWORD")


# --- route coverage ---------------------------------------------------------------------

_ROUTES: list[tuple[str, re.Pattern[str], str]] = []


def _load_routes() -> None:
    spec = json.loads((EVIDENCE / "openapi.json").read_text(encoding="utf-8"))
    for path, ops in spec["paths"].items():
        rx = re.compile("^" + re.sub(r"\{[^}]+\}", "[^/]+", path) + "$")
        for meth in ops:
            _ROUTES.append((meth.upper(), rx, path))


HIT: set[tuple[str, str]] = set()


def _record_route(request: httpx.Request) -> None:
    path = request.url.path
    for meth, rx, tpl in _ROUTES:
        if meth == request.method and rx.match(path):
            HIT.add((meth, tpl))
            return


# --- results -------------------------------------------------------------------------------


class Results:
    def __init__(self, section: str) -> None:
        self.section = section
        self.rows: list[dict[str, Any]] = []

    def add(self, cid: str, area: str, workflow: str, desc: str, status: str, evidence: str = "") -> None:
        row = {"id": cid, "section": self.section, "area": area, "workflow": workflow, "check": desc,
               "status": status, "evidence": evidence[:300]}
        self.rows.append(row)
        print(f"{status:11s} {cid:10s} {desc}" + (f"  [{evidence[:140]}]" if evidence else ""))

    def check(self, cid: str, area: str, workflow: str, desc: str, ok: bool, evidence: str = "") -> bool:
        self.add(cid, area, workflow, desc, "PASS" if ok else "FAIL", evidence)
        return ok

    def save(self) -> None:
        EVIDENCE.mkdir(parents=True, exist_ok=True)
        (EVIDENCE / f"results_{self.section}.json").write_text(json.dumps(self.rows, indent=1), encoding="utf-8")
        cov = EVIDENCE / "route_coverage.json"
        prior = set(map(tuple, json.loads(cov.read_text())["hit"])) if cov.exists() else set()
        allr = sorted({(m, t) for m, _, t in _ROUTES})
        hit = sorted(prior | HIT)
        cov.write_text(json.dumps({"hit": hit, "all": allr}, indent=1), encoding="utf-8")
        counts: dict[str, int] = {}
        for r in self.rows:
            counts[r["status"]] = counts.get(r["status"], 0) + 1
        print(f"\n[{self.section}] {counts}  routes hit so far: {len(hit)}/{len(allr)}")


# --- HTTP sessions -------------------------------------------------------------------------


class User:
    def __init__(self, username: str, password: str | None = None) -> None:
        self.username = username
        self.http = httpx.Client(base_url=API, timeout=60, event_hooks={"request": [_record_route]})
        r = self.http.post("/auth/login", json={"username": username, "password": password or PASSWORD}, headers=CSRF)
        self.login_status = r.status_code
        self.me: dict[str, Any] = self.get("/auth/me").json() if r.status_code == 200 else {}

    @property
    def id(self) -> str:
        return self.me["id"]

    def get(self, url: str, **params: Any) -> httpx.Response:
        return self.http.get(url, params={k: v for k, v in params.items() if v is not None})

    def post(self, url: str, body: Any = None, **headers: str) -> httpx.Response:
        return self.http.post(url, json=body if body is not None else {}, headers={**CSRF, **headers})

    def put(self, url: str, body: Any) -> httpx.Response:
        return self.http.put(url, json=body, headers=CSRF)

    def delete(self, url: str) -> httpx.Response:
        return self.http.delete(url, headers=CSRF)

    def raw(self) -> httpx.Client:
        return self.http


def anon() -> httpx.Client:
    return httpx.Client(base_url=API, timeout=30, event_hooks={"request": [_record_route]})


# --- state between sections ----------------------------------------------------------------


def load_state() -> dict[str, Any]:
    return json.loads(STATE.read_text()) if STATE.exists() else {}


def save_state(s: dict[str, Any]) -> None:
    STATE.write_text(json.dumps(s, indent=1))


def db():  # type: ignore[no-untyped-def]
    """Read-only checks through the app role (same rights as the API)."""
    from app.core.db import SessionLocal

    return SessionLocal()


def short(r: httpx.Response) -> str:
    try:
        body = r.json()
        detail = body.get("detail") if isinstance(body, dict) else None
    except Exception:
        detail = None
    return f"HTTP {r.status_code}" + (f" {str(detail)[:120]}" if detail else "")


def init() -> None:
    guard()
    if not (EVIDENCE / "openapi.json").exists():
        from app.main import app

        (EVIDENCE / "openapi.json").write_text(json.dumps(app.openapi()), encoding="utf-8")
    _load_routes()


def stamp() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")

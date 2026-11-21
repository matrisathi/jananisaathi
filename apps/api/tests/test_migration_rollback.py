"""DATABASE-01 regression test (Week 1-3 audit P2-8): rolling migrations
back leaves no default privilege naming the app role, so 0002's DROP ROLE
can succeed, and the chain can be re-applied.

Runs in its own throwaway database on the same disposable local test
cluster as the rest of the suite (conftest pins localhost:5433). It stops at
0002 rather than base: the app role is cluster-wide and still owns grants in
the main test database, so dropping it here is verified separately on an
isolated cluster (docs/security/remediation-week1-week3/DATABASE_ROLLBACK_FIX.md).
"""

import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

import psycopg
import pytest

API_ROOT = Path(__file__).resolve().parents[1]
DB = "matrisathi_rollback_check"


def _admin_url() -> str:
    url = os.environ["DATABASE_URL_MIGRATOR"].replace("postgresql+psycopg://", "postgresql://")
    parts = urlsplit(url)
    # Safety: this test creates and drops a database; only ever on localhost.
    assert parts.hostname in ("localhost", "127.0.0.1", "::1"), "refusing: not a local test database"
    return url.rsplit("/", 1)[0] + "/postgres"


def _alembic(*args: str) -> None:
    env = os.environ.copy()
    env["DATABASE_URL_MIGRATOR"] = env["DATABASE_URL_MIGRATOR"].rsplit("/", 1)[0] + f"/{DB}"
    subprocess.run([sys.executable, "-m", "alembic", *args], cwd=API_ROOT, env=env, check=True, capture_output=True)


def _default_acls_for_app_role() -> list[tuple]:
    url = _admin_url().rsplit("/", 1)[0] + f"/{DB}"
    with psycopg.connect(url) as conn:
        return conn.execute(
            "SELECT defaclrole::regrole::text, defaclobjtype, defaclacl::text FROM pg_default_acl "
            "WHERE defaclacl::text LIKE '%matrisathi_app%'"
        ).fetchall()


@pytest.fixture
def rollback_db():  # type: ignore[no-untyped-def]
    with psycopg.connect(_admin_url(), autocommit=True) as conn:
        conn.execute(f"DROP DATABASE IF EXISTS {DB}")
        conn.execute(f"CREATE DATABASE {DB}")
    yield
    with psycopg.connect(_admin_url(), autocommit=True) as conn:
        conn.execute(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = %s AND pid <> pg_backend_pid()",
            (DB,),
        )
        conn.execute(f"DROP DATABASE IF EXISTS {DB}")


def test_single_head():
    out = subprocess.run(
        [sys.executable, "-m", "alembic", "heads"], cwd=API_ROOT, env=os.environ.copy(), check=True,
        capture_output=True, text=True,
    ).stdout
    assert len([line for line in out.splitlines() if line.strip()]) == 1, out


def test_rollback_to_0002_clears_the_app_role_default_privilege_and_reapplies(rollback_db):
    _alembic("upgrade", "79d282bcc5f3")
    # The state the audit found: 79d282bcc5f3 sets a default privilege.
    assert _default_acls_for_app_role(), "precondition: 79d282bcc5f3 sets a default privilege"

    _alembic("upgrade", "head")
    assert _default_acls_for_app_role() == []  # b9d0e2a7c3f1 removed it

    _alembic("downgrade", "0002_app_role_grants")
    assert _default_acls_for_app_role() == [], "a default privilege would block DROP ROLE in 0002's downgrade"

    _alembic("upgrade", "head")
    assert _default_acls_for_app_role() == []
    # Down to the point where the registration and security branches split,
    # then back up: walks every revision of both branches and the merge
    # revision b7c3e9d1f2a4. (A relative "-2" is ambiguous across a merge.)
    _alembic("downgrade", "d2b6e8f0a1c3")
    _alembic("upgrade", "head")

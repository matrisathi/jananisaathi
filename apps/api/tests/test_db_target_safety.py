"""Second remediation C1/C2: one database-target check for every entry point.

No test here opens a database connection. Every remote target is a reserved
`.invalid` name or a documentation address (203.0.113.0/24), so even a guard
failure could not reach a real server. The subprocess tests also assert that
the refusal happened *before* any connection attempt (no driver or DNS error).

Runs without a database: `pytest --noconftest tests/test_db_target_safety.py`.
"""

import os
import socket
import subprocess
import sys
from pathlib import Path

import pytest

from app.core import db_target
from app.core.config import Settings
from app.core.db_target import environment_target_problems, is_loopback_host, local_database_problems, url_target_problems
from app.core.startup_checks import UnsafeConfigurationError, check_entry_point_settings, check_runtime_settings

API_ROOT = Path(__file__).resolve().parents[1]
LOCAL = "postgresql+psycopg://u:synthetic@localhost:5433/matrisathi"
LOCAL_V4 = "postgresql+psycopg://u:synthetic@127.0.0.1:5433/matrisathi"
REMOTE_HOST = "shared-db.example.invalid"


def _problems(url: str) -> list[str]:
    return url_target_problems("database_url_app", url)


# --- URL forms ------------------------------------------------------------------------


@pytest.mark.parametrize(
    "url",
    [
        LOCAL,
        LOCAL_V4,
        "postgresql+psycopg://u:synthetic@127.8.9.10:5433/matrisathi",  # all of 127.0.0.0/8 is loopback
        "postgresql+psycopg://u:synthetic@[::1]:5433/matrisathi",
        "postgresql://u:synthetic@localhost/matrisathi",
        "postgresql+psycopg://u:synthetic@localhost:5433/matrisathi?sslmode=disable&application_name=dev",
        "postgresql+psycopg://u:synthetic@LOCALHOST:5433/matrisathi",
    ],
)
def test_provably_local_urls_are_accepted(url):
    assert _problems(url) == []


@pytest.mark.parametrize(
    "url,reason",
    [
        (f"postgresql+psycopg://u:p@{REMOTE_HOST}:6543/postgres", "this machine"),
        ("postgresql+psycopg://u:p@203.0.113.7:5432/db", "this machine"),
        # the C2 bypasses: URL names localhost, a query parameter redirects it
        (f"postgresql+psycopg://u:p@localhost:5433/db?host={REMOTE_HOST}", "host"),
        ("postgresql+psycopg://u:p@localhost:5433/db?hostaddr=203.0.113.7", "hostaddr"),
        ("postgresql+psycopg://u:p@localhost:5433/db?service=shared", "service"),
        (f"postgresql+psycopg://u:p@localhost/db?host=localhost&host={REMOTE_HOST}", "host"),  # multiple hosts
        ("postgresql+psycopg://u:p@localhost/db?options=-c%20x%3D1", "options"),  # any unknown parameter
        # host-less: libpq would use PGHOST, PGHOSTADDR or a Unix socket
        ("postgresql+psycopg://u:p@/db", "explicitly"),
        ("postgresql+psycopg:///db", "explicitly"),
        (f"postgresql+psycopg://u:p@/db?host={REMOTE_HOST}", "host"),
        ("postgresql+psycopg://u:p@/db?host=/var/run/postgresql", "host"),  # Unix socket: not provable here
        # multiple hosts in the authority part
        (f"postgresql+psycopg://u:p@localhost,{REMOTE_HOST}/db", ""),
        # text that merely looks local
        ("postgresql+psycopg://u:p@localhost.example.invalid/db", "this machine"),
        ("postgresql+psycopg://u:p@127.0.0.1.example.invalid/db", "this machine"),
        ("postgresql+psycopg://u:p@127.1/db", "this machine"),  # libpq would resolve it; we do not guess
        ("postgresql+psycopg://u:p@2130706433/db", "this machine"),
        ("postgresql+psycopg://u:p@%6cocalhost/db", ""),  # percent-encoded: refused, never decoded into trust
        # other dialects / drivers
        ("postgresql+asyncpg://u:p@localhost/db", "psycopg"),
        ("sqlite:///local.db", "psycopg"),
    ],
)
def test_ambiguous_or_remote_urls_are_refused(url, reason):
    problems = _problems(url)
    assert problems, url
    assert reason.lower() in " ".join(problems).lower()


@pytest.mark.parametrize(
    "url",
    ["", "   ", "host=localhost dbname=matrisathi", "not a url", "postgresql+psycopg://u:p@localhost:notaport/db", "://"],
)
def test_malformed_or_keyword_value_strings_are_refused(url):
    assert _problems(url)


def test_messages_never_contain_the_url_or_its_secrets():
    url = f"postgresql+psycopg://someone:not-a-real-password@localhost:5433/db?host={REMOTE_HOST}&service=svc"
    text = " ".join(_problems(url))
    for secret in ("someone", "not-a-real-password", REMOTE_HOST, "svc"):
        assert secret not in text
    assert "DATABASE_URL_APP" in text


# --- loopback decisions ------------------------------------------------------------------


@pytest.mark.parametrize("host", ["127.0.0.1", "127.255.0.1", "::1", "[::1]", "localhost", "LocalHost"])
def test_loopback_hosts(host):
    assert is_loopback_host(host)


@pytest.mark.parametrize(
    "host",
    ["0.0.0.0", "10.0.0.1", "203.0.113.7", "::", "fe80::1", "2001:db8::1", REMOTE_HOST, "localhost.", "local", ""],
)
def test_non_loopback_hosts(host):
    assert not is_loopback_host(host)


def test_localhost_that_resolves_elsewhere_is_refused(monkeypatch):
    """`localhost` is trusted only if the system resolves it to loopback
    only (a hosts-file override pointing it elsewhere is caught)."""

    def fake(name, *a, **k):  # type: ignore[no-untyped-def]
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("203.0.113.7", 0))]

    monkeypatch.setattr(db_target.socket, "getaddrinfo", fake)
    assert not is_loopback_host("localhost")
    assert _problems(LOCAL)


def test_localhost_that_cannot_be_resolved_is_refused(monkeypatch):
    def fail(*a, **k):  # type: ignore[no-untyped-def]
        raise socket.gaierror("synthetic")

    monkeypatch.setattr(db_target.socket, "getaddrinfo", fail)
    assert not is_loopback_host("localhost")


def test_localhost_with_mixed_loopback_and_remote_results_is_refused(monkeypatch):
    def mixed(*a, **k):  # type: ignore[no-untyped-def]
        return [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 0)),
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("203.0.113.7", 0)),
        ]

    monkeypatch.setattr(db_target.socket, "getaddrinfo", mixed)
    assert not is_loopback_host("localhost")


def test_ip_literals_are_decided_without_name_resolution(monkeypatch):
    def boom(*a, **k):  # type: ignore[no-untyped-def]
        raise AssertionError("no lookup expected for an IP literal or a non-localhost name")

    monkeypatch.setattr(db_target.socket, "getaddrinfo", boom)
    assert is_loopback_host("127.0.0.1") and is_loopback_host("::1")
    assert not is_loopback_host("203.0.113.7")
    assert not is_loopback_host(REMOTE_HOST)


# --- libpq environment -------------------------------------------------------------------


@pytest.mark.parametrize(
    "var,value",
    [
        ("PGHOST", REMOTE_HOST),
        ("PGHOST", "localhost"),  # conflicting sources are refused, even if both say local
        ("PGHOSTADDR", "203.0.113.7"),
        ("PGSERVICE", "shared"),
        ("PGSERVICEFILE", "C:/synthetic/pg_service.conf"),
        ("PGSYSCONFDIR", "C:/synthetic/etc"),
    ],
)
def test_libpq_target_environment_variables_are_refused(var, value):
    problems = environment_target_problems({var: value})
    assert problems and var in problems[0]
    assert value not in problems[0]


def test_conflicting_url_and_environment_are_refused():
    """URL says localhost; PGHOSTADDR (which libpq prefers over host) says remote."""
    assert local_database_problems({"database_url_app": LOCAL}, {"PGHOSTADDR": "203.0.113.7"})


def test_hostless_url_with_pghost_or_pghostaddr_is_refused():
    for env in ({"PGHOST": REMOTE_HOST}, {"PGHOSTADDR": "203.0.113.7"}, {"PGHOST": "localhost"}):
        assert local_database_problems({"database_url_app": "postgresql+psycopg:///db"}, env)


def test_empty_libpq_variables_and_unrelated_ones_are_allowed():
    assert environment_target_problems({"PGHOST": "", "PGPORT": "5433", "PGPASSWORD": "x", "PGDATABASE": "y"}) == []


# --- ENV handling for the entry-point check ------------------------------------------------


def _settings(**values: object) -> Settings:
    base = {"database_url_app": LOCAL, "database_url_migrator": LOCAL_V4}
    return Settings(_env_file=None, **{**base, **values})  # type: ignore[call-arg, arg-type]


@pytest.mark.parametrize("env", ["", "dev", "test", "prod", "unknown"])
def test_entry_point_check_refuses_missing_or_unsupported_env(env):
    with pytest.raises(UnsafeConfigurationError, match="ENV must be set"):
        check_entry_point_settings(_settings(env=env), environ={})


def test_entry_point_check_accepts_local_development():
    check_entry_point_settings(_settings(env="development"), environ={})


@pytest.mark.parametrize(
    "override,environ",
    [
        ({"database_url_migrator": f"postgresql+psycopg://u:p@{REMOTE_HOST}/db"}, {}),
        ({"database_url_migrator": f"postgresql+psycopg://u:p@localhost/db?host={REMOTE_HOST}"}, {}),
        ({"database_url_app": "postgresql+psycopg://u:p@/db"}, {"PGHOST": REMOTE_HOST}),
        ({}, {"PGSERVICE": "shared"}),
    ],
)
def test_development_against_a_remote_target_is_refused_by_both_checks(override, environ):
    s = _settings(env="development", **override)
    for check in (check_entry_point_settings, check_runtime_settings):
        with pytest.raises(UnsafeConfigurationError) as err:
            check(s, environ=environ)
        assert REMOTE_HOST not in str(err.value) and "shared" not in str(err.value)


@pytest.mark.parametrize("env", ["staging", "production"])
def test_entry_point_check_leaves_staging_and_production_rules_to_existing_checks(env):
    """Scripts and Alembic in staging/production legitimately use a hosted
    migrator URL; their existing protections (passwords, ENV=production
    refusals) are unchanged."""
    check_entry_point_settings(
        _settings(env=env, database_url_migrator=f"postgresql+psycopg://u:p@{REMOTE_HOST}/db"), environ={}
    )


# --- every entry point refuses before connecting (subprocess) ------------------------------

UNSAFE_CONFIGS = {
    "remote_host": {"DATABASE_URL_MIGRATOR": f"postgresql+psycopg://u:p@{REMOTE_HOST}:6543/db"},
    "host_query_bypass": {"DATABASE_URL_MIGRATOR": f"postgresql+psycopg://u:p@localhost:5433/db?host={REMOTE_HOST}"},
    "hostless_with_pghost": {"DATABASE_URL_MIGRATOR": "postgresql+psycopg://u:p@/db", "PGHOST": REMOTE_HOST},
    "pghostaddr_override": {"PGHOSTADDR": "203.0.113.7"},
}

ENTRY_POINTS = {
    "alembic": ["-m", "alembic", "current"],  # read-only command; the guard runs at env.py import
    "seed_dev": ["-m", "app.scripts.seed_dev"],
    "seed_registration_demo": ["-m", "app.scripts.seed_registration_demo"],
    "seed_placeholder_template": ["-m", "app.scripts.seed_placeholder_template"],
    "setup_messaging_sandbox": ["-m", "app.scripts.setup_messaging_sandbox", "--organization", "Synthetic", "--phone-number-id", "SYNTH"],
    "load_approved_content": ["-m", "app.scripts.load_approved_content", "does-not-exist.json"],
    "messaging_worker": ["-m", "app.scripts.messaging_worker", "--once"],
    "api_import": ["-c", "import app.main"],
}

# Signs that something tried to connect (the guard must fire before any of these).
CONNECTION_SIGNS = ("OperationalError", "could not translate host name", "Connection refused", "connection failed", "getaddrinfo failed")


def _run(args: list[str], extra: dict[str, str]) -> subprocess.CompletedProcess[str]:
    env = {
        "PATH": os.environ.get("PATH", ""),
        "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""),
        "ENV": "development",
        "DATABASE_URL_APP": LOCAL,
        "DATABASE_URL_MIGRATOR": LOCAL_V4,
        "SEED_PASSWORD": "synthetic-seed-password-ok",
        "MATRISATHI_APP_DB_PASSWORD": "matrisathi_app_dev_pw",
        "PYTHONDONTWRITEBYTECODE": "1",
        **extra,
    }
    return subprocess.run([sys.executable, *args], cwd=API_ROOT, env=env, capture_output=True, text=True, timeout=180)


@pytest.mark.parametrize("config", sorted(UNSAFE_CONFIGS))
@pytest.mark.parametrize("entry", sorted(ENTRY_POINTS))
def test_every_entry_point_refuses_an_unsafe_target_before_connecting(entry, config):
    proc = _run(ENTRY_POINTS[entry], UNSAFE_CONFIGS[config])
    output = proc.stdout + proc.stderr
    assert proc.returncode != 0, output[-800:]
    assert "UnsafeConfigurationError" in output, output[-800:]
    for sign in CONNECTION_SIGNS:
        assert sign not in output, f"{entry}/{config}: connection attempted: {output[-800:]}"
    for secret in (REMOTE_HOST, "203.0.113.7"):
        assert secret not in output


@pytest.mark.parametrize("entry", sorted(ENTRY_POINTS))
def test_every_entry_point_refuses_a_missing_env_before_connecting(entry):
    proc = _run(ENTRY_POINTS[entry], {"ENV": ""})
    output = proc.stdout + proc.stderr
    assert proc.returncode != 0
    assert "UnsafeConfigurationError" in output or "ENV must be development or staging" in output, output[-800:]
    for sign in CONNECTION_SIGNS:
        assert sign not in output


# --- pre-Week-4 F5: no database-opening script can be added without the guard ---------------
#
# ENTRY_POINTS above stays hand-written: each entry needs its own command line
# for the subprocess tests. What was missing is a check that the list is
# complete. The scan below finds every runnable module (everything in
# app/scripts, any module with a `__main__` block, and alembic/env.py), decides
# from its syntax tree whether it can open a database, and requires that such
# a module (1) calls the central guard itself and (2) is listed in
# ENTRY_POINTS, so the subprocess tests above exercise it. It reads source
# only: nothing is imported or run.

import ast  # noqa: E402

GUARDS = frozenset({"check_entry_point_settings", "check_runtime_settings"})
# Names whose use means a connection can be opened.
DB_NAMES = frozenset({"create_engine", "engine_from_config", "create_async_engine", "SessionLocal", "AuditSessionLocal", "TestClient"})
# Imports that give a module a connection (the API itself, the session
# factories, or a raw driver).
DB_IMPORTS = ("app.main", "app.core.db", "psycopg", "psycopg2", "asyncpg")


def _names_used(tree: ast.AST) -> set[str]:
    used: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            used.add(node.id)
        elif isinstance(node, ast.Attribute):
            used.add(node.attr)
        elif isinstance(node, ast.alias):
            used.add(node.asname or node.name.split(".")[-1])
    return used


def _imports(tree: ast.AST) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
    return found


def opens_database(source: str) -> bool:
    tree = ast.parse(source)
    if _names_used(tree) & DB_NAMES:
        return True
    return any(m == p or m.startswith(p + ".") for m in _imports(tree) for p in DB_IMPORTS)


def calls_guard(source: str) -> bool:
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call):
            fn = node.func
            name = fn.id if isinstance(fn, ast.Name) else fn.attr if isinstance(fn, ast.Attribute) else None
            if name in GUARDS:
                return True
    return False


def _is_main_module(source: str) -> bool:
    return '__name__ == "__main__"' in source or "__name__ == '__main__'" in source


def runnable_modules() -> dict[str, Path]:
    """Dotted name -> path of every module that can be run on its own."""
    found: dict[str, Path] = {"alembic": API_ROOT / "alembic" / "env.py"}
    for path in sorted((API_ROOT / "app").rglob("*.py")):
        if "__pycache__" in path.parts or path.name == "__init__.py":
            continue
        in_scripts = path.parent == API_ROOT / "app" / "scripts"
        if in_scripts or _is_main_module(path.read_text(encoding="utf-8")):
            found[".".join(path.relative_to(API_ROOT).with_suffix("").parts)] = path
    return found


def _listed_modules() -> set[str]:
    listed = set()
    for args in ENTRY_POINTS.values():
        if args[:1] == ["-m"]:
            listed.add("alembic" if args[1] == "alembic" else args[1])
        elif args[:1] == ["-c"] and args[1].startswith("import "):
            listed.add(args[1].removeprefix("import ").strip())
    return listed


@pytest.mark.parametrize(
    "source,db,guarded",
    [
        ("from sqlalchemy import create_engine\ne = create_engine('x')\n", True, False),
        ("from app.core.db import SessionLocal\ndb = SessionLocal()\n", True, False),
        ("import app.core.db as d\nd.SessionLocal()\n", True, False),
        ("import psycopg\npsycopg.connect('x')\n", True, False),
        ("def main():\n    from app.main import app\n", True, False),  # import inside a function counts
        ("from app.core.startup_checks import check_entry_point_settings\n"
         "from sqlalchemy import create_engine\ncheck_entry_point_settings(s)\ncreate_engine('x')\n", True, True),
        ("from app.core import startup_checks\nstartup_checks.check_runtime_settings(s)\nfrom app.core.db import SessionLocal\n", True, True),
        ("import json\nprint(json.dumps({}))\n", False, False),
        # Mentioning the guard without calling it does not count.
        ("from app.core.startup_checks import check_entry_point_settings\nfrom app.core.db import SessionLocal\n", True, False),
    ],
)
def test_the_scan_recognises_database_use_and_the_guard(source, db, guarded):
    """The detector itself, on synthetic scripts: a new unguarded script of
    any of these shapes would be caught."""
    assert opens_database(source) is db
    assert calls_guard(source) is guarded


def test_the_scan_finds_the_known_entry_points():
    """Sanity: if discovery broke and found nothing, the next test would
    pass vacuously."""
    found = runnable_modules()
    expected = {
        "alembic",
        "app.scripts.seed_dev",
        "app.scripts.seed_registration_demo",
        "app.scripts.seed_placeholder_template",
        "app.scripts.setup_messaging_sandbox",
        "app.scripts.load_approved_content",
        "app.scripts.messaging_worker",
    }
    assert expected <= set(found)
    assert all(opens_database(found[m].read_text(encoding="utf-8")) for m in expected)


def test_every_database_opening_script_calls_the_guard_and_is_listed():
    listed = _listed_modules()
    problems = []
    for module, path in runnable_modules().items():
        source = path.read_text(encoding="utf-8")
        if not opens_database(source):
            continue
        if not calls_guard(source):
            problems.append(f"{module}: opens a database but never calls check_entry_point_settings/check_runtime_settings")
        if module not in listed:
            problems.append(f"{module}: add it to ENTRY_POINTS so the refusal tests above run it")
    assert not problems, "\n".join(problems)

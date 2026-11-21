"""SECURITY-03 regression tests (Week 1-3 audit P0-5): safety configuration
fails closed.

Before the fix, ENV defaulted to "development", which skipped every startup
refusal, and ENV=development was accepted against a remote (shared) database.
These tests use only Settings objects and synthetic URLs; nothing connects
to any database.
"""

import subprocess
import sys
from pathlib import Path

import pytest

from app.core.config import Settings
from app.core.startup_checks import (
    UnsafeConfigurationError,
    check_runtime_settings,
    is_development,
    is_known_non_production,
)
from app.scripts import load_approved_content, seed_placeholder_template, setup_messaging_sandbox

API_ROOT = Path(__file__).resolve().parents[1]
LOCAL_APP = "postgresql+psycopg://matrisathi_app:pw@localhost:5433/matrisathi"
LOCAL_MIGRATOR = "postgresql+psycopg://matrisathi_migrator:pw@127.0.0.1:5433/matrisathi"
REMOTE = "postgresql+psycopg://someone:not-a-real-password@shared-db.example.invalid:6543/postgres"
STAGING_SAFE = {
    "jwt_secret": "s" * 40,
    "cookie_secure": True,
    "file_store_backend": "supabase",
    "supabase_url": "https://example.supabase.invalid",
    "supabase_service_role_key": "service-key-not-shown",
    "database_url_migrator": Settings.model_fields["database_url_migrator"].default,
}


def _settings(**values: object) -> Settings:
    return Settings(_env_file=None, **values)  # type: ignore[call-arg, arg-type]


def test_env_has_no_default():
    assert Settings.model_fields["env"].default == ""


@pytest.mark.parametrize("env", [None, "", "   "])
def test_missing_or_empty_env_refuses_to_start(env, monkeypatch):
    monkeypatch.delenv("ENV", raising=False)
    s = _settings() if env is None else _settings(env=env)
    with pytest.raises(UnsafeConfigurationError, match="ENV must be set"):
        check_runtime_settings(s, environ={})


@pytest.mark.parametrize("env", ["dev", "test", "prod", "developmentx", "local", "sk-live-looks-like-a-secret"])
def test_unrecognised_env_refuses_and_is_not_echoed(env):
    with pytest.raises(UnsafeConfigurationError) as err:
        check_runtime_settings(_settings(env=env, **STAGING_SAFE), environ={})
    # Always the same fixed text: the supplied value is never echoed.
    assert str(err.value) == (
        "Refusing to start: ENV must be set to one of development, staging, production "
        "(it is missing, empty or not recognised)"
    )


def test_missing_env_no_longer_skips_the_other_checks(monkeypatch):
    """The original fail-open path: no ENV + committed defaults started fine."""
    monkeypatch.delenv("ENV", raising=False)
    with pytest.raises(UnsafeConfigurationError):
        check_runtime_settings(_settings(database_url_app=LOCAL_APP, database_url_migrator=LOCAL_MIGRATOR), environ={})


@pytest.mark.parametrize("env", ["development", " Development ", "DEVELOPMENT"])
def test_explicit_development_with_local_databases_starts(env):
    check_runtime_settings(
        _settings(env=env, database_url_app=LOCAL_APP, database_url_migrator=LOCAL_MIGRATOR), environ={}
    )


def test_hostless_url_is_refused_in_development():
    """Second remediation (C2): a host-less URL used to be accepted as a
    "local Unix socket", but libpq resolves it from PGHOST/PGHOSTADDR or a
    service file, which may point anywhere. It is now refused."""
    with pytest.raises(UnsafeConfigurationError, match="must name its host explicitly"):
        check_runtime_settings(
            _settings(
                env="development",
                database_url_app="postgresql+psycopg://u@/matrisathi",
                database_url_migrator="postgresql+psycopg:///matrisathi",
            ),
            environ={},
        )


@pytest.mark.parametrize("field", ["database_url_app", "database_url_migrator"])
def test_development_against_a_remote_database_refuses_without_revealing_it(field):
    values = {"database_url_app": LOCAL_APP, "database_url_migrator": LOCAL_MIGRATOR, field: REMOTE}
    with pytest.raises(UnsafeConfigurationError) as err:
        check_runtime_settings(_settings(env="development", **values), environ={})
    text = str(err.value)
    assert field.upper() in text
    assert "shared-db" not in text and "not-a-real-password" not in text and "someone" not in text


def test_malformed_database_url_in_development_refuses():
    with pytest.raises(UnsafeConfigurationError):
        check_runtime_settings(
            _settings(env="development", database_url_app="::not a url::", database_url_migrator=LOCAL_MIGRATOR),
            environ={},
        )


def test_explicit_staging_with_safe_settings_starts():
    check_runtime_settings(_settings(env="staging", **STAGING_SAFE), environ={})


@pytest.mark.parametrize("env", ["staging", "production"])
@pytest.mark.parametrize(
    "unsafe",
    [
        {"jwt_secret": "dev-only-secret-change-me"},
        {"cookie_secure": False},
        {"file_store_backend": "local"},
        {"messaging_provider": "meta"},  # without its secrets
        {"messaging_provider": "something-else"},
    ],
)
def test_explicit_unsafe_values_refuse_outside_development(env, unsafe):
    with pytest.raises(UnsafeConfigurationError):
        check_runtime_settings(_settings(env=env, **{**STAGING_SAFE, **unsafe}), environ={})


def test_placeholder_templates_refused_in_production():
    with pytest.raises(UnsafeConfigurationError):
        check_runtime_settings(
            _settings(env="production", messaging_allow_placeholder_templates=True, **STAGING_SAFE), environ={}
        )


def test_env_helpers_fail_closed():
    for env in (None, "", "prod", "test", "production"):
        assert not is_known_non_production(env)
        assert not is_development(env)
    assert is_known_non_production("development") and is_known_non_production("Staging")


@pytest.mark.parametrize("env", ["", "production", "unknown"])
def test_content_scripts_refuse_without_an_explicit_non_production_env(env, monkeypatch, tmp_path):
    """These scripts write placeholder or synthetic content. Before the fix
    they refused only on an explicit ENV=production; a missing ENV ran them."""
    from app.core.config import settings

    monkeypatch.setattr(settings, "env", env)
    with pytest.raises(SystemExit, match="ENV must be development or staging"):
        seed_placeholder_template.main()
    monkeypatch.setattr(sys, "argv", ["x", "--organization", "Nope", "--phone-number-id", "X"])
    with pytest.raises(SystemExit, match="ENV must be development or staging"):
        setup_messaging_sandbox.main()
    with pytest.raises(SystemExit, match="ENV must be development or staging"):
        load_approved_content.main([str(tmp_path / "x.json"), "--synthetic-demo"])


@pytest.mark.parametrize("env_value", [None, "", "staging"])
def test_api_import_fails_at_startup_when_configuration_is_unsafe(env_value):
    """End to end: importing the app (what uvicorn does) refuses to start.
    Runs in a child process with no .env and only local/synthetic values."""
    env = {
        "PATH": "",
        "SYSTEMROOT": __import__("os").environ.get("SYSTEMROOT", ""),
        "DATABASE_URL_APP": LOCAL_APP,
    }
    if env_value is not None:
        env["ENV"] = env_value
    proc = subprocess.run(
        [sys.executable, "-c", "import app.main"],
        cwd=API_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode != 0
    assert "UnsafeConfigurationError" in proc.stderr
    assert "pw@" not in proc.stderr


def test_api_import_succeeds_with_explicit_local_development():
    env = {
        "PATH": "",
        "SYSTEMROOT": __import__("os").environ.get("SYSTEMROOT", ""),
        "ENV": "development",
        "DATABASE_URL_APP": LOCAL_APP,
        "DATABASE_URL_MIGRATOR": LOCAL_MIGRATOR,
    }
    proc = subprocess.run(
        [sys.executable, "-c", "import app.main"], cwd=API_ROOT, env=env, capture_output=True, text=True, timeout=120
    )
    assert proc.returncode == 0, proc.stderr[-500:]


def test_messaging_worker_runs_the_same_startup_checks(monkeypatch):
    from app.core.config import settings
    from app.scripts import messaging_worker

    monkeypatch.setattr(settings, "env", "")
    monkeypatch.setattr(sys, "argv", ["messaging_worker", "--once"])
    with pytest.raises(UnsafeConfigurationError):
        messaging_worker.main()

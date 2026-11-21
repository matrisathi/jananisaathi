"""Refuses to run the API with development defaults outside development.

Called once at import time from app/main.py and at messaging-worker start
(`check_runtime_settings`), and by Alembic and every script before it opens a
database connection (`check_entry_point_settings`).
Fails closed (SECURITY-03): ENV has no default and must name a known
environment, and the development relaxations apply only when ENV is
explicitly "development" *and* the database target is provably this machine
(app.core.db_target: the one authoritative check, never connects).
Deliberately NOT implemented as
a pydantic validator on Settings: a pydantic ValidationError prints the
input values, which would put database URLs and secrets into the startup
log. Every message here names the setting, never its value.
"""

import os
from collections.abc import Mapping

from app.core.config import Settings
from app.core.db_target import local_database_problems

DEVELOPMENT = "development"
STAGING = "staging"
PRODUCTION = "production"
KNOWN_ENVS = (DEVELOPMENT, STAGING, PRODUCTION)
# Development defaults (committed JWT secret, insecure cookies, local file
# store) are only acceptable against a database on this machine. The audit
# found ENV=development pointing at the shared team database (P0-5).
MIN_JWT_SECRET_LENGTH = 32


class UnsafeConfigurationError(RuntimeError):
    pass


def normalized_env(env: str | None) -> str:
    return (env or "").strip().lower()


def is_development(env: str | None) -> bool:
    return normalized_env(env) == DEVELOPMENT


def is_known_non_production(env: str | None) -> bool:
    """True only for an explicit development or staging ENV. Missing,
    empty or unrecognised values are treated like production: scripts that
    write synthetic or placeholder content refuse to run."""
    return normalized_env(env) in (DEVELOPMENT, STAGING)


def check_env(settings: Settings) -> None:
    """ENV must be set explicitly to a known environment. Never echoes an
    unrecognised value (it could be a mis-pasted secret)."""
    if normalized_env(settings.env) not in KNOWN_ENVS:
        raise UnsafeConfigurationError(
            "Refusing to start: ENV must be set to one of " + ", ".join(KNOWN_ENVS)
            + " (it is missing, empty or not recognised)"
        )


def check_development_settings(settings: Settings, environ: Mapping[str, str] | None = None) -> None:
    """Development relaxations only against a provably local database: both
    URLs and the libpq environment are checked (app.core.db_target). Names
    the setting, never its value. Never connects."""
    problems = local_database_problems(
        {"database_url_app": settings.database_url_app, "database_url_migrator": settings.database_url_migrator},
        os.environ if environ is None else environ,
    )
    if problems:
        raise UnsafeConfigurationError(
            "Refusing to start with ENV='development': " + "; ".join(problems)
            + ". Use a local database, or set ENV=staging with staging settings."
        )


def _field_default(name: str) -> object:
    return Settings.model_fields[name].default


def check_runtime_settings(settings: Settings, environ: Mapping[str, str] | None = None) -> None:
    """Raises UnsafeConfigurationError listing every unsafe setting, unless
    ENV is development (then only the local-database rule applies).
    `environ` defaults to the process environment."""
    check_env(settings)
    if is_development(settings.env):
        check_development_settings(settings, environ)
        return
    env_vars = os.environ if environ is None else environ

    problems: list[str] = []

    if settings.jwt_secret == _field_default("jwt_secret") or len(settings.jwt_secret) < MIN_JWT_SECRET_LENGTH:
        problems.append(
            f"JWT_SECRET must be set to a non-default value of at least {MIN_JWT_SECRET_LENGTH} characters"
        )

    # The API process must hold only the restricted app-role credentials.
    # Migrations run as a separate release step with migrator credentials.
    migrator_in_env = any(key.upper() == "DATABASE_URL_MIGRATOR" for key in env_vars)
    if migrator_in_env or settings.database_url_migrator != _field_default("database_url_migrator"):
        problems.append(
            "DATABASE_URL_MIGRATOR must not be configured for the API process "
            "(run migrations as a separate release step)"
        )

    if not settings.cookie_secure:
        problems.append("COOKIE_SECURE must be true")

    # Local disk on a hosted web service is temporary and shared by nothing;
    # private files must go to the configured private bucket (W2-A1).
    if settings.file_store_backend != "supabase" or not settings.supabase_url or not settings.supabase_service_role_key:
        problems.append(
            "FILE_STORE_BACKEND must be 'supabase' with SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY set"
        )

    # Messaging (SG3): an enabled provider needs every secret, so the webhook
    # can never run unsigned; and placeholder templates never go to real people.
    if settings.messaging_provider not in ("disabled", "meta"):
        problems.append("MESSAGING_PROVIDER must be 'disabled' or 'meta'")
    if settings.messaging_provider == "meta":
        for name in ("whatsapp_access_token", "whatsapp_app_secret", "whatsapp_verify_token"):
            if not getattr(settings, name):
                problems.append(f"{name.upper()} must be set when MESSAGING_PROVIDER is 'meta'")
    if settings.messaging_allow_placeholder_templates and normalized_env(settings.env) == PRODUCTION:
        problems.append("MESSAGING_ALLOW_PLACEHOLDER_TEMPLATES must be false in production")

    if problems:
        raise UnsafeConfigurationError(
            f"Refusing to start with ENV={settings.env.strip()!r}: " + "; ".join(problems)
        )


def check_entry_point_settings(settings: Settings, environ: Mapping[str, str] | None = None) -> None:
    """For Alembic and the scripts, which legitimately use the migrator URL:
    ENV must be explicit and known, and in development the database target
    must be provably local. Call before the first database connection.
    (Staging/production scripts keep their own existing rules.)"""
    check_env(settings)
    if is_development(settings.env):
        check_development_settings(settings, environ)

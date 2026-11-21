"""Where will this database URL actually connect? (SECURITY-03, C1/C2)

One authoritative check, used by every entry point that can open a database
connection (API, messaging worker, Alembic, seed and content scripts) when
ENV is "development". It never connects to a database. It only accepts a
target it can prove is this machine, and refuses anything ambiguous:

- the URL must parse, and use the PostgreSQL dialect with psycopg;
- the host must be written explicitly in the URL and be a loopback address
  (127.0.0.0/8 or ::1), or "localhost" when the operating system resolves it
  to loopback addresses only;
- query parameters are limited to a small allow-list: `host`, `hostaddr`,
  `service` and any other libpq keyword could redirect the connection;
- libpq environment variables that can change the destination (PGHOST,
  PGHOSTADDR, PGSERVICE, PGSERVICEFILE, PGSYSCONFDIR) must not be set;
- host-less URLs (which libpq resolves from PGHOST or a Unix socket) and
  multiple hosts are refused.

Messages name the setting and the reason, never the value: a URL may carry a
password.
"""

import ipaddress
import socket
from collections.abc import Mapping

from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError

ALLOWED_DRIVERNAMES = frozenset({"postgresql", "postgresql+psycopg"})
# Parameters that cannot change which server is contacted.
SAFE_QUERY_KEYS = frozenset({"sslmode", "connect_timeout", "application_name"})
# libpq reads these from the environment and can redirect a connection even
# when the URL names a host (PGHOSTADDR takes precedence over host; a
# service file can supply hostaddr).
LIBPQ_TARGET_ENV_VARS = ("PGHOST", "PGHOSTADDR", "PGSERVICE", "PGSERVICEFILE", "PGSYSCONFDIR")


def _resolves_only_to_loopback(name: str) -> bool:
    """Name resolution (not a database connection). Fails closed."""
    try:
        infos = socket.getaddrinfo(name, None)
    except (OSError, UnicodeError):
        return False
    if not infos:
        return False
    for info in infos:
        address = str(info[4][0]).split("%", 1)[0]
        try:
            if not ipaddress.ip_address(address).is_loopback:
                return False
        except ValueError:
            return False
    return True


def is_loopback_host(host: str) -> bool:
    """True only for a loopback IP literal, or "localhost" resolving to
    loopback addresses only. Any other name is refused without lookup."""
    candidate = host.strip()
    if candidate.startswith("[") and candidate.endswith("]"):
        candidate = candidate[1:-1]
    try:
        return ipaddress.ip_address(candidate).is_loopback
    except ValueError:
        pass
    return candidate.lower() == "localhost" and _resolves_only_to_loopback("localhost")


def url_target_problems(name: str, url: str | None) -> list[str]:
    """Reasons this URL is not provably a local database (empty if it is)."""
    label = name.upper()
    if not url or not url.strip():
        return [f"{label} must be set to a local database URL"]
    try:
        parsed = make_url(url)
    except (ArgumentError, ValueError, TypeError):
        return [f"{label} is not a valid database URL"]
    problems: list[str] = []
    if parsed.drivername not in ALLOWED_DRIVERNAMES:
        problems.append(f"{label} must use postgresql+psycopg")
    unexpected = sorted(set(parsed.query) - SAFE_QUERY_KEYS)
    if unexpected:
        problems.append(
            f"{label} has connection parameters that can change the target ({', '.join(unexpected)})"
        )
    host = parsed.host
    if not host:
        problems.append(f"{label} must name its host explicitly (localhost, 127.0.0.1 or ::1)")
    elif "," in host or "/" in host or "\\" in host:
        problems.append(f"{label} must name exactly one network host")
    elif not is_loopback_host(host):
        problems.append(f"{label} must point at a database on this machine (localhost, 127.0.0.1 or ::1)")
    return problems


def environment_target_problems(environ: Mapping[str, str]) -> list[str]:
    """libpq variables that could redirect a connection, if set."""
    return [
        f"{var} must not be set when ENV is 'development' (it can redirect database connections)"
        for var in LIBPQ_TARGET_ENV_VARS
        if (environ.get(var) or "").strip()
    ]


def local_database_problems(urls: Mapping[str, str | None], environ: Mapping[str, str]) -> list[str]:
    """All reasons the given URLs (setting name -> URL) plus the process
    environment are not provably a local database."""
    problems: list[str] = []
    for name, url in urls.items():
        problems.extend(url_target_problems(name, url))
    problems.extend(environment_target_problems(environ))
    return problems

# C1/C2: fail-closed database safety across all entry points

**Finding IDs:**
- **C2:** the local-DB check could be bypassed by URL forms.
- **C1:** alembic, `seed_dev` and the content scripts did not apply it.
- Related: committed seed password.

## Root cause
- `startup_checks._db_host_is_local` read only `make_url(url).host` and treated a missing host as "local Unix socket". psycopg/libpq take the real target from query parameters (`host`, `hostaddr`, `service`), from libpq environment variables (`PGHOST`, `PGHOSTADDR` — preferred over `host` — and `PGSERVICE` / `PGSERVICEFILE` / `PGSYSCONFDIR`, whose service file can supply `hostaddr`), and, for a hostless URL, from `PGHOST` or a socket.
- The check ran only from the API import and the worker. `alembic/env.py` and `seed_dev.py` had no check. The three content scripts checked only the ENV **name**, so `development` with a remote DB passed.

## Design: one authoritative validator, never connects
New `apps/api/app/core/db_target.py`. In development it accepts a target only if it can **prove** it is this machine, and refuses anything ambiguous.

| Rule | Behaviour |
|---|---|
| URL parses | Otherwise refused: malformed strings, keyword/value strings (`host=… dbname=…`), bad ports |
| Dialect | `postgresql` or `postgresql+psycopg` only (asyncpg, sqlite and others refused) |
| Query parameters | Allow-list `sslmode`, `connect_timeout`, `application_name`. Everything else (including `host`, `hostaddr`, `service`, `options`, repeated `host`) is refused, naming the key only |
| Host present | Required. Hostless URLs are refused: libpq would take the host from `PGHOST`, `PGHOSTADDR` or a socket. **Unix sockets are therefore not supported in development**; use `localhost`. |
| Single host | Comma, slash or backslash in the host is refused (multi-host, socket path) |
| Loopback | An IP literal must be loopback (127.0.0.0/8, ::1). `localhost` is accepted only if the OS resolves it to loopback addresses **only** (a hosts-file redirect is caught). Name resolution is not a database connection. Any other name is refused **without** lookup: `127.1`, decimal `2130706433`, percent-encoded names, `localhost.`, `localhost.example…` |
| libpq environment | Any non-empty `PGHOST`, `PGHOSTADDR`, `PGSERVICE`, `PGSERVICEFILE` or `PGSYSCONFDIR` is refused, even if it says local (conflicting sources are refused) |
| Messages | Name the setting and the reason, never the value (no host, user, password or service name) |

`startup_checks.py`:
- `check_development_settings(settings, environ)` now delegates to `db_target.local_database_problems` for **both** `DATABASE_URL_APP` and `DATABASE_URL_MIGRATOR` plus the environment.
- New `check_entry_point_settings(settings, environ)` = `check_env` + the development check, for Alembic and scripts. Scripts legitimately use the migrator URL, so the API-only staging rule against `DATABASE_URL_MIGRATOR` is not applied to them. Staging/production scripts keep their existing protections.

## Entry points covered
| Entry point | Check | Runs before |
|---|---|---|
| API (`app/main.py`) | `check_runtime_settings` (existing call, now with the new validator) | App creation; import time |
| Messaging worker | `check_runtime_settings` (existing, from stage 1) | Any session or provider |
| **Alembic** (`alembic/env.py`) | `check_entry_point_settings` right after `load_dotenv()`, so `PG*` values injected from `.env` are checked | Engine creation; covers online and offline (`--sql`) modes, and every alembic command, since all load `env.py` |
| **`seed_dev.py`** | `check_entry_point_settings` as the first line of `main()` | `SessionLocal()` |
| **`seed_placeholder_template.py`** | Existing ENV-name refusal, then `check_entry_point_settings` | `create_engine` |
| **`setup_messaging_sandbox.py`** | Same | `create_engine` |
| **`load_approved_content.py`** | `check_entry_point_settings` for **every** mode (dry runs also connect) | Reading the file / `create_engine` |
| `app/core/db.py` | Creates engines at import, which does not connect. Every process that imports it goes through one of the entries above. Test helpers are test-only. | — |

No other DB-capable module was found: searched `create_engine`, `SessionLocal`, `psycopg.connect` across `app/` and `alembic/`.

## Committed seed password
- **Before:** in development `seed_dev` created three accounts (coordinator, doctor, org admin) with the committed password `DEV_PASSWORD` and **printed** it.
- **Change, no account policy invented:**
  - `SEED_PASSWORD` is now required in **every** environment (at least 12 characters; the formerly committed value is refused).
  - No password is ever printed.
  - The refusal message does not echo ENV.
  - `DEV_PASSWORD` remains in the code only as a refused value.
- **Developer impact:** `README.md` and `docs/baseline/LOCAL_SETUP.md` each changed one line to say `SEED_PASSWORD` must be set.
- **Existing test replaced:** `test_staging_safety.py::test_seed_uses_committed_password_only_in_development`, which asserted the insecure behaviour, became `test_seed_never_uses_a_committed_or_missing_password_in_any_environment` (12 cases, including development).
- **Not changed (migration):** `0002_app_role_grants.resolve_app_role_password` still accepts the committed app-role password under development. Changing it means editing a migration, which needs approval (task §8). With this stage, Alembic in development can only reach a provably local database, so that password can only land on a local DB. See `RESIDUAL_RISK_AND_APPROVALS.md`.

## Tests: `apps/api/tests/test_db_target_safety.py` (new, 109 cases, no database)
- **URL forms accepted:** localhost, `127.0.0.1`, `127.8.9.10`, `[::1]`, uppercase LOCALHOST, safe query parameters.
- **URL forms refused:**
  - remote host, remote IP
  - `?host=`, `?hostaddr=`, `?service=`, multiple `?host=`, `?options=`
  - hostless; hostless plus `?host=`; Unix socket path
  - `localhost,remote` in the authority
  - lookalike names, `127.1`, decimal IP, percent-encoded host
  - asyncpg, sqlite
  - empty, keyword/value, garbage, bad port.
- **Loopback decisions:**
  - IPv4 and IPv6 loopback accepted
  - `0.0.0.0`, `::`, link-local, documentation addresses refused
  - `localhost` resolving to a remote address refused; resolution failure refused; mixed results refused
  - IP literals and other names decided **without** lookup (asserted).
- **Environment:**
  - `PGHOST` (remote and local), `PGHOSTADDR`, `PGSERVICE`, `PGSERVICEFILE`, `PGSYSCONFDIR` refused
  - URL-versus-env conflicts refused
  - hostless URL with `PGHOST` / `PGHOSTADDR` refused
  - empty or unrelated `PG*` variables allowed.
- **ENV:** missing or unsupported ENV refused by the entry-point check; local development accepted; development against remote targets refused by **both** the runtime and entry-point checks, with no value echoed; staging/production rules unchanged.
- **Subprocess, 7 entry points × 4 unsafe configurations, plus 7 × missing ENV:**
  - entry points: `alembic current`, `seed_dev`, the three content scripts, the worker, `import app.main`
  - unsafe configurations: remote host, `?host=` bypass, hostless + `PGHOST`, `PGHOSTADDR`
  - each asserts a non-zero exit, `UnsafeConfigurationError` (or the ENV refusal), **no** sign of a connection attempt (`OperationalError`, DNS or "connection refused" text), and no synthetic host or IP in the output.

Updated: `test_config_fail_closed.py::test_unix_socket_database_counts_as_local` asserted the bypass this stage closes. It is now `test_hostless_url_is_refused_in_development`.

## Execution
| What | Result |
|---|---|
| `pytest --noconftest tests/test_db_target_safety.py tests/test_config_fail_closed.py tests/test_meta_cloud_provider.py` plus the 3 seed tests | **208 passed** (109 + 39 + 44 + 16) |
| Environment check before running | No DB or `PG*` variables set; no PostgreSQL listening on 5432–5434; no `.env` |
| Mutation check, on a **scratch copy** of `apps/api` (worktree untouched): guard line removed from `alembic/env.py` and `seed_dev.py` | **10 of 10** selected tests failed (`-k "alembic or seed_dev"`). With the guard removed, the mutated copy did attempt connections: to the `.invalid` name (does not resolve), a documentation-range IP (unroutable), and an empty localhost port. No database exists at any of them. Scratch copy deleted. |
| ruff, mypy | Clean (73 files) |

## Remaining limitations
- No support for Unix-socket development databases. That is a deliberate fail-closed choice: use `localhost` over TCP.
- The check trusts the OS resolver for the single name `localhost`. Spoofing it would need control of this machine.
- Staging and production entry points rely on the existing rules (ENV=production refusals, password requirements). There is no allow-list of staging hosts; that needs an approved deployment inventory.
- `0002`'s committed app-role password under development: needs approval to change (migration).

## Human approval required
- Tech-lead review of `db_target.py` and the new entry-point calls (authentication/config boundary per `CLAUDE.md`).
- Acknowledgement of the developer workflow changes: `SEED_PASSWORD` is now required everywhere; no Unix sockets in development; `PG*` targeting variables are refused in development.

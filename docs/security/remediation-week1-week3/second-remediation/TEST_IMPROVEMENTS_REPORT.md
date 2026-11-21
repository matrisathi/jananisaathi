# Test improvements

## Weak tests from the independent review
| Test (before) | Problem | Now | Run? |
|---|---|---|---|
| `test_meta_cloud_provider.py::test_repr_of_the_adapter_does_not_leak_the_token` | Could not fail: the default `object.__repr__` never shows attributes | `test_token_never_appears_in_any_diagnostic_output` collects everything an operator would see when a send fails, across **6 failure modes** (429, 500, 401, malformed success, connect error, read timeout) and **2 media failures**: `repr`/`str` of the adapter, the **full traceback with chained httpx causes** of each raised error, and **DEBUG logs**. The provider error bodies deliberately **echo the token and recipient back**, so a regression that copied response text, URLs or headers into errors or logs would fail. It also asserts the token really was sent (`Authorization` header seen), so the check is not vacuous. Message body text is checked too. | **Run: passed** |
| `…::test_real_and_fake_providers_share_one_interface` | Checked only that attributes were callable | `test_real_and_fake_providers_match_the_production_protocol[send_template|send_text|download_media]` compares parameter **names, order and kinds** of `MetaCloudProvider` and `FakeProvider` with the `MessagingProvider` protocol, and the real adapter's **return annotations**. `test_both_providers_declare_a_name` keeps the `name` contract. | **Run: passed** |
| `test_security_admin_remediation.py` (lines that used `audit_service._scope` / `_Scope`) | Coupled to private state | The ambiguity unit test runs in `contextvars.Context()` (a fresh empty context, as each request gets) using only `note_authorized_scope` / `current_scope`. The leak test drives requests from inside a fresh context that has been authorized for org B through the public API. Assertions unchanged or stronger. | Unit test **run: passed**. Leak test DB-backed: **not run**. |

**Known remaining weakness (not hidden).** `MetaCloudProvider` keeps the token in `self.headers`, so `vars(adapter)` would show it. No code dumps `vars()`, and the new test checks real diagnostic channels. Wrapping the token in a redacting type would be a production change to the adapter and is proposed, not done.

## Tests changed because they asserted behaviour this stage removes
| Test | Asserted | Now |
|---|---|---|
| `test_config_fail_closed.py::test_unix_socket_database_counts_as_local` | That a hostless URL counts as local (the C2 bypass) | `test_hostless_url_is_refused_in_development` |
| `test_staging_safety.py::test_seed_uses_committed_password_only_in_development` | That development seeds with the committed password | `test_seed_never_uses_a_committed_or_missing_password_in_any_environment` (12 cases: 4 ENVs × 3 bad inputs; also checks the refused value is not echoed) |

Neither change weakens a security property. Both now assert the fail-closed behaviour.

## New tests
| File | Cases | Needs DB | Run in this task |
|---|---|---|---|
| `test_db_target_safety.py` | 109 | No | **Yes: 109 passed** |
| `test_audit_scope_second_remediation.py` | 13 | Yes | No (collected only) |
| `test_webhook_lock_deterministic.py` | 2 | Yes | No (collected only) |

## Execution record
**Environment checks before every run:**
- no `DATABASE_URL*`, `ENV` or `PG*` variables
- no PostgreSQL listening on 5432–5434
- no `.env` in `apps/api`
- `PYTHONDONTWRITEBYTECODE=1`; `-p no:cacheprovider`
- `--noconftest`, which skips the conftest that runs migrations.

| Command (from `apps/api`) | Result |
|---|---|
| `pytest --noconftest tests/test_db_target_safety.py tests/test_config_fail_closed.py tests/test_meta_cloud_provider.py tests/test_staging_safety.py::<3 seed tests>` | **208 passed** |
| `ENV=development DATABASE_URL_*=<localhost:5433, nothing listening> pytest --noconftest tests/test_security_admin_remediation.py -k two_organisations_in_one_context` | **1 passed.** This setting is only for the import-time check; importing creates engines but does not connect, and nothing listens on 5433. |
| Same environment, `pytest --collect-only --noconftest` on the three DB-backed changed files | 30 collected, no import errors |
| Same, whole suite | 681 collected |
| `ruff check .` | All checks passed |
| `python -m mypy app` | No issues in 73 files |
| Mutation (scratch copy): guards removed from `alembic/env.py` and `seed_dev.py` | 10 of 10 selected tests failed, as intended |

## Not run (blocked by this task's rules: no database may be started)
- **DB-backed tests:** all of them, including the 15 new ones, the stage-1 suite (543 when last run by the remediation author in stage 1), `test_db_grants`, and `test_migration_rollback`.
- **Before integration:** a tech lead must run the full suite on an isolated disposable database. Expected: 681 collected.

## CI
- All new files match `tests/test_*.py`, so CI's `uv run pytest -q` runs them, with the conftest and CI's own Postgres.
- The subprocess tests in `test_db_target_safety.py` pass `PATH` and `SYSTEMROOT` and run `sys.executable`. Verified on Windows only; Linux CI is **not verified**.
- The CI migrate step sets `ENV=development` and uses `localhost:5433`, which the new validator accepts. CI sets no `PG*` targeting variables. Inferred from `ci.yml`, not executed.

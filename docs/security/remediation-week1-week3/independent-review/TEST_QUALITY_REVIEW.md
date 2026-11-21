# Test quality review

**Scope:** the 5 new test files plus the 3 changed test files.

**Execution in this review:**

| Test files | Result |
|---|---|
| `test_meta_cloud_provider.py`, `test_config_fail_closed.py` (no database; run with `--noconftest`) | **80 passed** |
| All other new or changed tests | **Not executed, blocked by the review rules.** They depend on `conftest.py`'s session fixture, which runs `alembic upgrade head`, and this review may not run migrations. |

The remediation author's results (543 passed; mutation checks) are **claims, not re-verified here**.

Environment check before running the 80 non-DB tests:
- no `DATABASE_URL*`, `ENV`, `PGHOST` or `PGSERVICE` variables set
- no `.env` in `apps/api`
- no PostgreSQL listening on 5432–5434
- bytecode and pytest cache writes disabled
- working-tree status unchanged afterwards (30 entries)

## 1. Do the tests exercise production code?
| File | Production code reached | Assessment |
|---|---|---|
| `test_security_admin_remediation.py` | Real FastAPI app via `TestClient`, real routers, real `deps.py`, real database | Yes. Access is proved by `GET /api/v1/people/{id}` on a synthetic record (`_can_read`), not only by grant status codes. Audit isolation is checked at the API **and** by reading `audit_event.organization_id` from the database (`test_every_event_shown_belongs_to_the_organisation`). |
| `test_config_fail_closed.py` | Real `Settings`, real `check_runtime_settings`, real scripts' `main()`, and `import app.main` in a clean subprocess | Yes. The subprocess test is the strongest: it exercises the real import-time startup path. |
| `test_delivery_callback_race.py` | Real signed webhook route (HMAC computed in the test), real `outbox.run_once`, real database | Yes. Only the provider is faked. `CallbackBeforeCommitProvider` posts the real webhook *from inside* the provider call, which deterministically reproduces the window between the worker's two transactions. |
| `test_meta_cloud_provider.py` | The real `MetaCloudProvider` class, with `httpx.MockTransport` as its injected client | Yes. This is the production adapter, not a parallel mock; only the HTTP transport is replaced. |
| `test_migration_rollback.py` | Real alembic, against a throwaway database | Yes. It refuses non-localhost hosts (`_admin_url` assertion). |

## 2. Would the tests fail if each fix were reverted?
| Fix | Reasoning from code (this review) | Author's mutation claim |
|---|---|---|
| Self-grant refusal | `test_admin_cannot_grant_themselves…` asserts 403, no membership rows, record unreadable and 3 DENIED events. All four fail if `_refuse_own_access_change` is a no-op (the original code returns 201). | 2 of 4 fail |
| Audit org filter | Reverting `admin.py:353` to actor-based selection makes `test_shared_staff…` (B events visible to A) and `test_filters_pages…` (`has_more` true) fail. | 3 of 3 fail (scope disabled) |
| Scope reset middleware | `test_scope_set_by_the_calling_thread_never_reaches_a_request` pre-sets an org-B scope on the calling thread. Without the middleware the event becomes ambiguous (unscoped) and its scope assertion fails. | 1 of 1 fails |
| Fail-closed ENV | Restoring `env="development"` fails `test_env_has_no_default` and the subprocess tests. | 12 of 13 fail |
| Early-callback hold | With `reconcile_pending` a no-op, the deterministic race tests fail. | 5 of 6 fail |
| **Advisory lock** | **Not covered deterministically.** Removing `lock_provider_message_id` would most likely still pass every test. The deterministic test posts the webhook *before* step 3 begins, so the lock is never contended. The threaded test (`test_concurrent_…`, 5 iterations, `threading.Barrier`) only *may* hit the narrow window where step 3 has set the ID but not yet committed. Nothing asserts that the window was hit. | Not mutation-tested |
| Migration rollback | `test_rollback_to_0002…` fails without the 79d282 fix. It does **not** cover the 0001 enum fix (it stops at 0002). | — |

## 3. Gaps: bypass scenarios not tested
| Gap | Why it matters |
|---|---|
| Local-DB check bypass via URL query parameters (`?host=`, `?hostaddr=`, `?service=`) or hostless URLs with `PGHOST` | Reproduced in this review: the check passes while the connection target is remote. There is no test for these forms (0 occurrences in `test_config_fail_closed.py`). |
| `alembic`, `seed_dev.py` entry points under ENV=development with a remote DB | Not tested, and not protected (see the findings report). |
| `change_role` targeting a disabled account | Not tested. The code allows it, unlike `grant_membership`. |
| Inbox actions in the org audit view | Not tested. Static analysis indicates they are recorded unscoped and therefore absent from the view. |
| Race where the webhook runs *during* the worker's uncommitted step 3 | Only probabilistic coverage (see §2). |
| Two different admins of the same org granting each other access | Not tested. This is a policy question, not a defect, but it is worth a characterisation test once the policy is decided. |

## 4. Weak or fragile tests
| Test | Issue | Severity |
|---|---|---|
| `test_meta_cloud_provider.py::test_repr_of_the_adapter_does_not_leak_the_token` (line 305) | Cannot fail as written: the default `object.__repr__` never includes attributes. It documents intent but proves nothing. | Low |
| `test_meta_cloud_provider.py::test_real_and_fake_providers_share_one_interface` | Checks the `name` attribute and that methods are callable. It does not check signatures, so a protocol drift would pass. | Low |
| `test_security_admin_remediation.py` lines 385, 406, 414 | Use the private `audit_service._scope` / `_Scope`. Coupled to implementation details: a refactor breaks the tests, not the behaviour. | Low |
| `test_delivery_callback_race.py::test_concurrent_…` | Thread timing; `Barrier(timeout=10)` can raise on a slow CI runner (fails loudly rather than passing silently). | Low |
| `test_delivery_callback_race.py::test_invalid_callbacks…[timestamp]` | Accepts a held row, because an invalid timestamp falls back to "now". This **characterises** the behaviour rather than questioning it. | Info |
| `test_config_fail_closed.py` subprocess tests | Rely on `PATH=""` and `SYSTEMROOT` for Windows; may need adjusting on Linux CI. Passed here on Windows. Not verified on Linux. | Low |

## 5. Isolation, fixtures, CI
- **Synthetic data:** all names are `Synthetic …`, phones are `+9190000…` / `91900000099x`, the token is `synthetic-token-NOT-REAL…`, hosts are `*.invalid`. No real data found.
- **Isolation:** DB tests share the conftest-managed `matrisathi_test` database (truncated per test). `test_migration_rollback.py` creates and drops `matrisathi_rollback_check` and refuses non-local hosts. `test_org_admin.py` calls `require_org_admin` on the test thread, leaving audit scope set on it; the middleware neutralises this for requests. It was the cause of the author's first full-run failure, now covered by a test.
- **Discoverability / CI:** all files match `tests/test_*.py`. CI runs `uv run pytest -q` from `apps/api`, so they all run. `test_migration_rollback.py` needs `CREATE DATABASE`; CI's migrator is the container superuser.
- **Skipped tests:** none. The two `skip` text matches are in docstrings or test names.
- **Changed existing tests:**
  - `test_db_grants.py`: one entry added; the exact-match guard is preserved.
  - `conftest.py`: `ENV=development` added; the DB is still pinned to localhost.
  - `test_org_admin_console.py`, verified with `git diff -U0`:
    - A real in-org denied action (the admin's self-grant, asserted 403) was added.
    - The cross-org denied request is still made.
    - The assertion `any(outcome == "DENIED")` was **replaced** by the strictly stronger `any(outcome == "DENIED" and actor == admin)`.
    - Two new negative assertions were added: no DENIED event from the coordinator, and neither the other org's id nor its facility id appears in the response.
    - No other assertion changed. The original assertion could only pass because of the leak.

## Summary
The tests are mostly strong: real code paths, real database, outcome-based assertions, and synthetic data. The material weaknesses are:
- no deterministic test of the advisory lock
- no tests for the URL-form bypass or for the unprotected entry points (both are real gaps found in this review)
- three low-value assertions.

**Classification: Verified with limitations.**

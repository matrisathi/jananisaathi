# Test evidence: pre-Week-4 stabilization

**Run:** 2026-11-21, on the working tree on top of `7012a9f`. Windows 11, Python 3.12 venv, Node 26.8.1.

**Database:**
- The disposable local PostgreSQL 16 on `localhost:5433` (`_localdev/pgdata`, listening on localhost only; `pg_hba` allows 127.0.0.1 and ::1 only).
- The suite's `conftest.py` drops and recreates `matrisathi_test` and migrates it to head.
- No shared, staging or production database was contacted.

**Data:** all values are synthetic.

## 1. Results
| # | Check | Command (from `apps/api` unless noted) | Result |
|---|---|---|---|
| 1 | F1–F4 DB tests + related suites | `pytest tests/test_pre_week4_stabilization.py tests/test_registration.py tests/test_registration_integration.py tests/test_overview_trends.py tests/test_audit_scope_second_remediation.py` | **76 passed** |
| 2 | F4 + F11 no-DB tests | `pytest --noconftest tests/test_validation_patient_data.py tests/test_validation_error_sanitizing.py` | **46 passed** |
| 3 | F5 scan tests | `pytest --noconftest tests/test_db_target_safety.py -k "scan or every_database_opening"` | **11 passed** |
| 4 | Non-database suite | `pytest --noconftest tests/test_db_target_safety.py tests/test_validation_error_sanitizing.py tests/test_validation_patient_data.py tests/test_config_fail_closed.py tests/test_meta_cloud_provider.py` | **254 passed** (includes the subprocess refusal tests for every entry point) |
| 5 | **Full backend suite** (DB-backed) | `pytest` | **806 passed**, 0 failed, 1 third-party deprecation warning (13 min 43 s). Before the patch: 757 |
| 6 | Lint | `ruff check .` (the CI command) | **All checks passed** |
| 7 | Type check | `python -m mypy app` (the CI command) | **Success: no issues found in 79 source files** |
| 8 | Frontend type check | `npx tsc --noEmit -p .` (`apps/web`) | **exit 0** (frontend unchanged) |
| 9 | Frontend tests | `npx vitest run` (`apps/web`) | **143 passed** |
| 10 | Frontend build | `npm run build` (`apps/web`) | **built** |
| 11 | Migration heads | `alembic heads` | **`b7c3e9d1f2a4 (head)`**, single head; `git diff HEAD -- alembic` is empty |

## 2. Canaries (each new test can fail)
| Canary | How | Result |
|---|---|---|
| **F4** (old sanitiser) | The 10 payload shapes posted to a small app using the **HEAD** `validation_errors.py` | The old handler echoed synthetic values in **9 of 10** shapes. Model-level identity errors and the body-level check echoed name, ABHA, address, village, PIN, DOB, emergency contact, RCH and hospital number. The new handler echoes **0** |
| **F2/F3** (old router) | `tests/test_pre_week4_stabilization.py` run against the **HEAD** `registration.py` | **6 failed** (all draft-audit tests, both disabled-assignment tests), 13 passed. The F1 tests pass on both versions: they pin scoping that already existed. Current file restored and hash-verified |
| **F5** (unguarded script) | A temporary `app/scripts/zz_canary_unguarded.py` importing `SessionLocal` without a guard | The test **failed** with "opens a database but never calls check_entry_point_settings/check_runtime_settings" and "add it to ENTRY_POINTS". File removed afterwards |

## 3. Not run or not tested
| Item | Reason |
|---|---|
| CI on GitHub | The branch has not been pushed (needs approval) |
| `ruff format --check` | Not enforced by CI; 112 existing files are already unformatted. New code passes `ruff check` |
| `mypy` on `tests/` | CI checks `app` only; same here |
| Browser check (registration wizard errors, team picker) | Not in scope of a backend patch; recommended at review |
| Staging | Never deployed |
| Uvicorn access-log content | Out of F4 scope (see `REMAINING_RISKS.md` R1) |

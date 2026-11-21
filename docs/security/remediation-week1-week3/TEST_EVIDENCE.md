# Test evidence

**Verification code state:** worktree of branch `security/week1-week3-remediation`. Base commit `2610823`, plus the uncommitted changes listed in `CHANGE_INVENTORY.md` (no commit was created).
**Machine:** developer laptop, Windows 11.
**Toolchains (existing; nothing installed):**
- Python 3.12 virtualenv `jananisaathi/apps/api/.venv`, used with the worktree as working directory
- Node 26.8.1 from `_localdev`
- the existing `apps/web/node_modules`, through a junction.

## 1. Environment classification and database isolation
| Item | Finding |
|---|---|
| Effective config, main tree `apps/api/.env` | `ENV=development`. Both `DATABASE_URL_*` point at a **remote Supabase host (shared team DB)**. Credentials were never printed; only key names and a host classification were read. **Classified unsafe; never used.** |
| Remediation worktree | **No `.env`** (gitignored, not created). No `.env` in any parent directory up to the drive root (checked). |
| Test suite DB | `tests/conftest.py` pins `localhost:5433` before any app import. A **new disposable PostgreSQL 16.4 cluster** was created with `initdb` in the session scratch directory and started on `localhost:5433`, after checking the port was free. Verified via `inet_server_addr()` = `::1` and a scratch `data_directory`. |
| Migration cycle DB | A **second** disposable cluster in the scratch directory on `localhost:5434`. Databases `mig_orig`, `mig_fixed`, `mig_cycle` were created and dropped there. |
| Developer's `_localdev/pgdata` | Not started or touched. |
| Shared / staging / production DBs | **Never contacted.** No migration, seed or query ran against them. |
| WhatsApp | No network calls to any provider. Fake provider plus `httpx.MockTransport` to `*.invalid` hosts. **No real message sent.** |

## 2. Results
| # | Check | Command (from `apps/api` or `apps/web` in the worktree) | Result |
|---|---|---|---|
| 1 | Baseline backend at `2610823` | `python -m pytest -q -p no:cacheprovider` | **425 passed**, 1 warning (7 min 09 s). Matches the audit. |
| 2 | Backend full suite, this branch | `python -m pytest -q -p no:cacheprovider` | **543 passed, 0 failed**, 1 third-party deprecation warning (10 min 06 s). 425 existing + 118 new cases |
| 2a | Backend full suite, first run (before the middleware) | same | **7 failed, 535 passed** (9 min 54 s). All 7 were audit-scope tests that pass in isolation; root cause in §4 |
| 3 | New regression tests only | `python -m pytest -q tests/test_security_admin_remediation.py tests/test_config_fail_closed.py tests/test_delivery_callback_race.py tests/test_meta_cloud_provider.py tests/test_migration_rollback.py tests/test_org_admin_console.py` | All passed after the corrections in §4. Ordering repro `tests/test_org_admin.py tests/test_org_admin_console.py tests/test_security_admin_remediation.py`: **29 passed** |
| 4 | Ruff | `ruff check .` | **All checks passed!** |
| 5 | Mypy | `python -m mypy app` (`mypy.exe` is blocked by Windows Application Control, as the audit noted) | **Success: no issues found in 72 source files** |
| 6 | Frontend typecheck | `node node_modules/typescript/bin/tsc --noEmit` | **exit 0** |
| 7 | Frontend tests | `node node_modules/vitest/vitest.mjs run` | **12 files, 67 passed** |
| 8 | Frontend build | `tsc --noEmit && node node_modules/vite/bin/vite.js build --outDir <scratch>` | **Built OK** (largest chunk `index` 280.61 kB / 75.67 kB gzip). Output written to scratch, not the repo. |
| 9 | Migration reproduction, original code | `git archive 2610823 apps/api`, then `alembic upgrade head; alembic downgrade base` on `localhost:5434` | upgrade OK. **downgrade FAILS** at 0002 with `DependentObjectsStillExist` (reproduced) |
| 10 | Migration cycle, fixed code | upgrade head → downgrade base → upgrade head → downgrade -2 → upgrade head on `localhost:5434` | **All exit 0.** Base state: 1 table (`alembic_version`), 0 enums, role dropped, 0 default ACLs. Grants and columns identical after re-apply. See `DATABASE_ROLLBACK_FIX.md`. |
| 11 | Alembic heads | `tests/test_migration_rollback.py::test_single_head` | 1 head (`a6e9d4b2c8f1`) |

Not run:
- E2E / browser checks (no framework exists; out of scope): NOT RUN, infrastructure unavailable.
- Live provider tests: NOT RUN, requires approval (and D06).
- Staging: NOT RUN, infrastructure unavailable.
- Any shared-DB check for PRIVACY-01: NOT RUN, unsafe environment / requires owner.

## 3. Mutation checks (do the tests guard the boundary?)
A scratch-only pytest plugin, not in the repo, disabled one fix at a time in-process:

| Fix disabled | Tests run | Result |
|---|---|---|
| `_refuse_own_access_change` → no-op | `-k admin_cannot` (4) | **2 failed** (self-grant, own role). The 2 cross-org tests pass because the old code already enforced that boundary. |
| `reconcile_pending` → no-op | race, concurrency, out-of-order (6) | **5 failed**. The `sent` case passes because its expected state equals the pre-fix state. |
| `note_authorized_scope` → no-op | shared staff, every event, facility (3) | **3 failed** |
| `AuditScopeMiddleware` → pass-through | `-k never_reaches_a_request` (1) | **1 failed** |
| `check_env`, `check_development_settings` → no-op | missing, unrecognised, remote, malformed (13) | **12 failed**. `test_missing_env_no_longer_skips_the_other_checks` still passes: an empty ENV is non-development, so staging checks catch it. |

## 4. Failures found during the work, and how they were resolved
| Failure | Cause | Resolution |
|---|---|---|
| `test_org_admin_console.py::test_audit_view_scoped_…` (existing) | Its only DENIED event was a cross-org attempt that was visible only because of the leak | Replaced with an in-org DENIED event, plus **added** non-leak assertions (`CHANGE_INVENTORY.md`). No assertion removed. |
| New self-grant test expected 3 DENIED events, found 5 | The admin's own 404'd record reads are also DENIED events | Filtered to `action == "grant"` (the assertion is now more specific) |
| New ENV test, cases `dev` and `prod` | Those strings are substrings of the fixed message listing the valid values | Assert the exact fixed message instead (stronger) |
| New race test expected `run_once` → `{"SUBMITTED": 1}` | `run_once` correctly reports the state after reconciliation | Expect `{expected: 1}` |
| Full suite run 1: 7 audit-scope tests failed (pass in isolation) | `tests/test_org_admin.py` calls `require_org_admin` directly on the test thread, setting audit scope there; `TestClient` carried that context into later requests, so their events became ambiguous (unscoped). This is a real robustness gap in the design, not a test artefact. | Added `AuditScopeMiddleware` (reset per request) and a regression test for the leak; the scope unit test now starts from an empty scope as a request does |
| Fixed migrations: re-upgrade after base failed (`type "audit_outcome" already exists`) | Second pre-existing defect (0001 downgrade left enums) | Fixed in `0001` downgrade; cycle re-run green |

## 5. Quality-control checklist
- [x] Entire diff inspected.
- [x] No secrets introduced. Test tokens and passwords are synthetic, and the dev passwords already existed in the repo.
- [x] No patient data. All names and numbers are synthetic (`Synthetic …`, `+91900000…`).
- [x] No live WhatsApp calls.
- [x] No shared database accessed or modified.
- [x] No unrelated features changed: no frontend, clinical content, ANC template, urgent-help wording or D16 files.
- [x] Existing developer work intact. The main working tree, its branch, its uncommitted D16 files and the stash were not modified. All work is in a separate worktree.
- [x] Authorization not weakened. Safety checks not disabled. Tests not weakened.
- [x] Enforcement is server-side; the frontend is not relied on.

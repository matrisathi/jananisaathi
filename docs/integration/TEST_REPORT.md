# Test report: integrated baseline

**Branch:** `integration/w1-w3-consolidation` at `3492caa`, before this report commit.

**Environment:**
- Windows 11, Python 3.12 venv, Node 26.8.1.
- **Disposable PostgreSQL 16 clusters** on `localhost:5433` (test suite; integrated dev database) and `localhost:5434` (migration scenarios). Data directories are in the session scratch folder.
- No `.env` in the integration worktree; all URLs explicit and local.
- **No shared, staging or production database was contacted. No provider call was made.**

## Results (executed on this branch)
| Check | Command | Result |
|---|---|---|
| Backend full suite, run 1 | `pytest -q` (conftest: disposable `matrisathi_test`) | 756 passed, **1 failed**: `test_migration_rollback` relative `downgrade -2` → Alembic "Ambiguous walk" across the new merge revision (expected consequence of the approved history shape) |
| Fix | Test steps down to the branch point `d2b6e8f0a1c3` instead (covers more revisions) | Commit `3492caa` |
| Backend full suite, run 2 | `pytest -q` | **757 passed, 0 failed**, 1 third-party deprecation warning (17 min 05 s) |
| Ruff | `ruff check .` | All checks passed |
| Mypy | `python -m mypy app` | No issues in 79 source files |
| Frontend type check | `tsc --noEmit` | Clean |
| Frontend tests | `vitest run` | **16 files, 143 passed** |
| Frontend build | `vite build` (output to scratch) | OK. Main 293.25 kB (81.10 kB gzip); `RegistrationWizard` 42.07 kB and `RegistrationSummaryPanel` 11.85 kB lazy chunks |
| Migrations | Scenarios A–F (`MIGRATION_RECONCILIATION.md`) | All passed; one head `b7c3e9d1f2a4`; identical schema on every path |
| Live smoke, integrated servers | `uvicorn` + `vite` on the integrated dev database, seeded by `seed_dev` (with `SEED_PASSWORD`) and `seed_registration_demo` | All 11 checks passed (below) |

## Coverage by area (all inside the 757)
| Area | Test files (functions) |
|---|---|
| Security: authorization / admin | `test_security_admin_remediation` (16), `test_admin_membership`, `test_org_admin`, `test_org_admin_console`, `test_permissions` |
| Security: facility / organisation isolation | `test_access_isolation`, `test_person_pregnancy_authz`, `test_audit_scope_second_remediation` (13, **first run ever**) |
| Audit | `test_audit`, `test_db_grants` (exact grants for both branches' tables), audit-scope tests above |
| Fail-closed config / DB-target guard | `test_config_fail_closed` (16), `test_db_target_safety` (20 functions; subprocess refusal for **8** entry points incl. the registration demo seed), `test_staging_safety` |
| Validation sanitising | `test_validation_error_sanitizing` (12) |
| Registration | `test_registration` (19, D16), `test_registration_integration` (8), `test_person_search_and_intake`, `test_shared_phone`, `test_episode_model` |
| Messaging (mocked) / webhook / idempotency | `test_messaging_inbox` (18), `test_messaging_outbox` (17), `test_delivery_callback_race` (11), `test_webhook_lock_deterministic` (2, **first run ever**: `pg_locks`-proven contention), `test_meta_cloud_provider` (26), `test_idempotency_concurrency` |
| Migrations | `test_migration_rollback` (2) |
| Team #33 | `test_overview_trends` (7) |
| Care / records / next step (Week 2) | `test_care_api`, `test_records_api`, `test_next_step_api`, `test_sg2_acceptance`, others |

## Live smoke test on the integrated servers (synthetic data)
| # | Check | Result |
|---|---|---|
| 1 | API health; web app | 200 / 200 |
| 2 | Sign-in coordinator1, admin1, nurse1 (#34 user) | 200 / 200 / 200 |
| 3 | 422 sign-in without username: password echoed? | **No**; error still says `body.username missing` |
| 4 | `POST /registrations`, phoneless, unknown dating | ACTIVE episode; 6 pending items |
| 5 | Search by name finds the phoneless mother | 1 match |
| 6 | `/overview/trends` (#33) | 200 |
| 7 | Admin grants themselves a DOCTOR membership | **403** |
| 8 | Org audit view | Shows `registration.create`, `search`, the self-grant DENIED and `overview_trends` (the last only because of the integration fix) |
| 9 | `seed_dev` under the new rules | Created 5 users; printed no password |
| 10 | `seed_registration_demo` under the new rules | 2 synthetic registrations |
| 11 | Migration on the dev database | `e4c1a7b9d2f6, a6e9d4b2c8f1 -> b7c3e9d1f2a4` |

## Not run
| Check | Reason |
|---|---|
| Browser / E2E tests | No framework exists in the project (none added) |
| CI on this branch | Not pushed (no push authorised) |
| Live WhatsApp / provider | Forbidden; no provider (D06) |
| Staging acceptance scripts (SG1–SG3) | No staging environment |
| Frontend checks of the stash UI work | Not integrated by decision |

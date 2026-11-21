# Final verification matrix: Week 1–3 security remediation

**Legend for "Tests executed":**
- **DB-free run**: executed in this final pass without any database.
- **Stage-1 DB run**: executed once, in stage 1, on a disposable local PostgreSQL by the remediation author. Not re-run since, and the code has changed since.
- **NOT RUN**: implemented only; this pass may not start a database.

The full suite collects **708** tests. In this pass, **236** DB-free tests were executed and **all passed**.

| Finding | Fix present | Tests present | Tests executed | Result | Remaining limitation |
|---|---|---|---|---|---|
| **F1 / SECURITY-01** Admin self-grant | Yes: `admin.py` `_refuse_own_access_change` in `grant_membership` and `change_role` (403 + DENIED audit) | `test_security_admin_remediation.py` (9 SECURITY-01 tests) | Stage-1 DB run (passed then). **NOT RUN** in stage 2 or the final pass | Code present; DB verification **stale** | The second-account path (admin creates an account with a known password and a clinical role) is **policy**, not fixed (C3) |
| **F2 / SECURITY-02** Cross-org audit leakage | Yes: view filters on `AuditEvent.organization_id`; scope from passed access checks; per-request reset middleware. No actor subquery (grep: 0). | 7 isolation tests (list, id override, filters, paging, `has_more`, DB check, context leak) + 1 unit | Unit: **DB-free run, passed**. Others: stage-1 DB run; NOT RUN since | Isolation code unchanged since stage 1 except scope additions (F4) | No database-level enforcement (query-level only); multi-org policy |
| **F3 / SECURITY-03 + C1 + C2** Fail-closed DB configuration | Yes: `core/db_target.py`. Used by the API (`main.py`), worker, `alembic/env.py`, `seed_dev`, and all three content scripts (grep: one call each). ENV mandatory. | `test_db_target_safety.py` (109), `test_config_fail_closed.py` (39) | **DB-free run: 148 passed.** Includes 7 entry points × 4 unsafe configurations + missing ENV, refused before connecting. Mutation (stage 2): 10/10 failed with guards removed. | **Verified (no DB needed)** | Unix-socket development databases refused by design; staging/production rely on existing rules |
| **F4 / C4** Audit event scoping | Yes: inbox (`_item_for`, scope from the membership's facility), media, search and overview (single-org), same-org denials (`deps`). The scope helpers take no request input (grep: only a docstring mention). | `test_audit_scope_second_remediation.py` (11 C4 cases) | **NOT RUN** (DB) | **NOT VERIFIED** | Multi-org and cross-org events, sign-ins and historical rows stay unscoped (policy P-A to P-E) |
| **F5 / §4** Disabled-account role change | Yes: `change_role` → 409 for a disabled or missing account | 2 tests in `test_audit_scope_second_remediation.py` | **NOT RUN** (DB) | **NOT VERIFIED** | — |
| **F6 / RELIABILITY-01 + C7** Early webhook callback | Yes: `PendingDeliveryStatus` model + migration `a6e9d4b2c8f1`; `apply_status` holds unmatched callbacks per channel; `record_submission` / `reconcile_pending`; advisory lock; 7-day purge | `test_delivery_callback_race.py` (20), `test_webhook_lock_deterministic.py` (2, `pg_locks`-proven contention) | Race tests: stage-1 DB run (passed then). Deterministic: **NOT RUN** | Lock **not DB-verified** in its deterministic form | Event-loop blocking and cross-process deadlock-and-retry: documented only |
| **F7 / RELIABILITY-02** Real WhatsApp adapter | Tests only (an existing injection seam) | `test_meta_cloud_provider.py` (44); `MockTransport` ×4; 0 real provider hosts | **DB-free run: 44 passed** | **Verified (mocked HTTP)** | No live provider (D06). Mocked ≠ live integration. |
| **F8 / DATABASE-01** Migration rollback | Yes: downgrade-only edits in `0001` (enums), `0002` (default ACL before `DROP ROLE`), `79d282bcc5f3` (revoke default privilege). Migration diff unchanged since stage 1 (3 files, +44). | `test_migration_rollback.py` (2) | Stage-1 isolated apply → base → re-apply cycle (passed then). Not run since. | Code present; verification **stale** | Same-role assumption; no data-present rollback test; non-concurrent index; editing migration history needs tech-lead acceptance |
| **F9** Weak tests | Yes: diagnostic-output secret test; protocol signature contract; audit tests use public API only (grep: 0 private uses) | (are the tests) | Adapter: **DB-free run, passed.** Audit unit: **passed.** Leak test: NOT RUN (DB). | Verified where runnable | `vars(adapter)` still holds the token (no code dumps it) |
| **F10** Dev DB safety + seed credentials | Yes: guard on every entry point (F3). `SEED_PASSWORD` required in every ENV; committed value refused; nothing printed (grep: 0/0). Docs aligned: README, LOCAL_SETUP, `.env.example`, staging.md. | 16 seed cases | **DB-free run: passed** | **Verified** | Migration `0002` still accepts the committed app-role password under development, now only on a provably local DB (migration edit needs approval) |
| **F11 (new)** 422 echoes passwords and tokens | Yes: `core/validation_errors.py` API-wide handler (registered in `main.py`); `repr=False` on password fields | `test_validation_error_sanitizing.py` (27), including a canary proving FastAPI's default leaks | **DB-free run: 27 passed.** Mutation on a scratch copy: removing the handler → 3 endpoint tests failed. | **Verified** | `RequestValidationError.__str__` still contains raw inputs; any future error reporter must not log the raw exception |
| C3 Admin second account | **No: policy** | — | — | — | Manager decisions D-1 to D-6 |
| C6 Disabled-account 409 existence bit | Unchanged | — | — | — | Low; tied to O6 policy |
| C8 / C9 Rollback role assumption, non-concurrent index | Unchanged (migration edits need approval) | — | — | — | Tech-lead decision |
| C10 Historical audit rows | Unchanged (policy P-C) | — | — | — | Manager |
| C12 Media URL host allowlist | Unchanged (pre-existing) | Behaviour pinned by an adapter test | — | — | Separate hardening task |
| PRIVACY-01 Possibly real photo | Investigation docs only | — | — | — | **Owner action** |

## Static checks (this pass)
- `ruff check .`: all checks passed.
- `python -m mypy app`: no issues in 74 source files.
- `pytest --collect-only` (whole suite): 708 collected.

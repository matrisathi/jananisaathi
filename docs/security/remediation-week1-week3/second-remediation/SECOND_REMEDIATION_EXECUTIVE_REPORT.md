# Second remediation: executive report

**Date:** 21 Nov 2026. **Branch:** `security/week1-week3-remediation` (worktree `jananisaathi-remediation`), base `2610823`. Uncommitted; not pushed.

**Author note.** The same AI agent wrote the stage-1 remediation, the independent review and this stage. Human review is required.

## Starting state (verified)
- The working directory and branch were as expected.
- 30 working-tree entries from stage 1, unchanged before starting.
- No database variables set and no PostgreSQL listening.
- All prior reports were read: stage 1, `independent-review/`, `CLAUDE.md`.

## Per-finding summary
| Finding | Root cause | Files changed | Change | Why safe | Test added | Executed? | Result | Limitation | Approval |
|---|---|---|---|---|---|---|---|---|---|
| **C2** local-DB check bypass | Host-only check; libpq honours query parameters and environment | `core/db_target.py` (new), `core/startup_checks.py` | One validator: explicit loopback host proven, query allow-list, `PG*` targeting variables refused; never connects | Fails closed; only narrows what development accepts | `test_db_target_safety.py` (109) | **Yes** | **Passed** | No Unix sockets in development | Tech lead |
| **C1** entry points unguarded | Only the API and worker called the check | `alembic/env.py`, 4 scripts | `check_entry_point_settings` before any engine or connection | Same validator everywhere | Subprocess × 7 entry points | **Yes** | **Passed**; mutation 10/10 | — | Tech lead |
| Seed credential | Development used and printed the committed password | `seed_dev.py`, 2 doc lines, 1 test | `SEED_PASSWORD` required in every environment; committed value refused; never printed | No account policy invented; synthetic seed only | 16 seed cases | **Yes** | **Passed** | `0002` app-role dev password unchanged (migration) | Tech lead |
| **C4** unscoped audit events | Inbox, search and overview authorized without scope helpers; denials unscoped | `deps.py`, `inbox.py`, `people.py`, `overview.py` | Scope from validated memberships; same-org denials scoped; multi-org and cross-org left unscoped | No visibility restored across organisations; the view query is unchanged | 13 DB tests | **No** (no DB allowed) | — | Multi-org / cross-org policy (P-A to P-E) | Manager + tech lead |
| **§4** disabled-account role change | `change_role` created a new membership without an account check | `admin.py` | 409 for a disabled or missing account | Mirrors the existing grant rule; disabled accounts cannot sign in | 2 DB tests | **No** | — | — | Tech lead |
| **C7** lock not deterministically tested | Thread-timing test | `outbox.py` (extract `record_submission`, no logic change), new test | Contention proved via `pg_locks`, both orders | Production function under test | 2 DB tests | **No** | — | Assumptions about the `pg_locks` encoding to confirm on first run | Tech lead |
| Weak tests | Vacuous or coupled assertions | 2 test files | Diagnostics secret test; signature contract; public API only | Stronger assertions | — | Adapter **yes**; audit unit **yes**; leak test no | **Passed** | Token still in `vars(adapter)` | — |
| **C3** admin second account | Admin sets the password and grants a clinical role | — | **Not changed: policy.** Traced and documented, with options D-1 to D-6 | — | — | — | — | — | **Manager** |
| Low items (event loop, deadlock, index, rollback role) | — | — | Documented with proposals | Need a DB or a migration change | — | — | — | — | Tech lead |

## New finding in this stage
FastAPI's default 422 response **echoes a rejected password** (e.g. one that is too short) back to the caller in `input`. Low severity; a fix is proposed (D-6) and not implemented (global error contract).

## Tests
- **Executed (no database):**
  - 208 passed: `test_db_target_safety` 109, `test_config_fail_closed` 39, `test_meta_cloud_provider` 44, seed 16
  - plus 1 passed: the audit-scope unit test
  - `ruff` clean; `mypy` clean (73 files)
  - DB-backed files collect; the whole suite collects **681**.
- **Not executed:** every DB-backed test (15 new plus all existing), because this task forbids starting a database.
- **Mutation check** on a scratch copy: 10 of 10 failed as intended.

## Answers
| Question | Answer |
|---|---|
| Does database safety now cover all reviewed entry points? | **Yes, for development:** API, worker, Alembic (all commands), `seed_dev`, and the three content scripts, all through one validator. Verified without a DB. Staging/production rely on the existing rules. |
| Is audit scope complete? | **No.** Single-organisation events are now attributed. Multi-org, cross-org, sign-in and historical events remain unscoped pending policy. The new code is **unexecuted**. |
| Does admin account provisioning need policy approval? | **Yes** (C3, D-1 to D-6). |
| Is webhook concurrency deterministically tested? | A deterministic test is **implemented but not run**. Its determinism rests on observing `pg_locks`, not on timing. |
| Ready for a second human review? | **Yes.** |
| Ready for integration? | **No:** unexecuted DB tests, open policies, D16 migration heads, nothing committed. |

**Not claimed:** production readiness, staging acceptance, live WhatsApp verification, privacy resolution, D16 integration, human approval, or migration verification.

Details:
- `DATABASE_SAFETY_REMEDIATION.md`
- `AUDIT_EVENT_SCOPE_REVIEW.md`
- `ADMIN_ACCOUNT_POLICY_REVIEW.md`
- `WEBHOOK_CONCURRENCY_TEST_REVIEW.md`
- `TEST_IMPROVEMENTS_REPORT.md`
- `RESIDUAL_RISK_AND_APPROVALS.md`
- `CHANGE_INVENTORY.md`

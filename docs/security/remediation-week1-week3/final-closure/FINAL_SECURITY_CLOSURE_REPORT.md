# Week 1–3 security remediation: final closure report

**Date:** 21 Nov 2026.
**Branch:** `security/week1-week3-remediation`. Worktree `jananisaathi-remediation`; base `2610823`; all changes uncommitted.
**Author note:** one AI agent wrote both remediation rounds, the independent review and this closure. A human security review has **not** taken place.

## Overall status
- All technical items in scope are implemented.
- The fixes that can be proved without a database are verified: configuration safety, the adapter, password-leak sanitising and the seed credentials.
- Several database-backed fixes are implemented but **not verified**.
- Policy, privacy and D16 dependencies remain open.

## Findings addressed (fix present and verified in this pass)
| Finding | Evidence |
|---|---|
| F3 / F10: fail-closed development database targets on every entry point (API, worker, Alembic, `seed_dev`, three content scripts); ENV mandatory; seed credentials | 148 + 16 DB-free tests passed, including a subprocess refusal per entry point before any connection |
| F7: real adapter, mocked HTTP | 44 passed; no real hosts, credentials or messages |
| F9: strengthened tests | Passed (DB-free parts) |
| **F11: 422 responses echoing passwords and tokens (new)** | 27 passed; mutation confirmed |

## Findings addressed, verification incomplete
| Finding | Status |
|---|---|
| F1 admin self-grant; F2 cross-org audit isolation | Code present. DB tests passed in stage 1 (543 passed then). **Not re-run** since later changes. |
| F4 audit event scoping; F5 disabled-account role change | Code present and statically checked. **DB tests never run: NOT VERIFIED.** |
| F6 early callback | Code present. Race tests passed in stage 1. The deterministic lock tests (`pg_locks`) were **never run**, so the lock is not DB-verified. |
| F8 migration rollback | Downgrade-only edits present. The isolated apply → base → re-apply cycle passed in stage 1 only. Migration history edits await tech-lead acceptance. |

## Findings unresolved (decision required)
- **Admin second-account clinical path (C3):** manager decisions D-1 to D-6.
- **Audit visibility policy:** multi-org, cross-org denials, sign-ins, historical rows, platform auditor role (P-A to P-E).
- **Migration items:** concurrent index; rollback role assumption; the `0002` development app-role password.
- **Low webhook reliability items:** event-loop blocking; cross-process deadlock-and-retry.
- **Media URL host allowlist.**
- **PRIVACY-01.**
- **D16 migration conflict.**
- **Live WhatsApp (D06).**

## New fix in this pass: password and token leakage in validation errors (F11)
- **Problem.** FastAPI's default 422 handler returns each error's `input`. For an invalid password that is the password. For an error at a parent location, for example a **sign-in request missing `username`**, `input` is the **whole body, password included**. Both were confirmed without a database. The endpoint is unauthenticated.
- **Fix.** `app/core/validation_errors.py` is registered once for all routes. The response shape is unchanged (`{"detail": [...]}`), and `loc`, `msg`, `type` and numeric/boolean `ctx` (e.g. `min_length: 12`) are kept. Redaction:
  - `input` is replaced with `[redacted]` when the error location names a password, token, secret, authorization, cookie, credential, API key, OTP or PIN field. Textual `ctx` is dropped there too.
  - Everywhere else, values under such keys are redacted at any depth.
  - Non-sensitive inputs are still echoed (e.g. a bad `username` or `role`).
  - Password fields also get `repr=False`.
- **Tests (27, no DB):**
  - both leak cases at the endpoint
  - extra token and secret fields
  - logs and console captured at DEBUG
  - a non-sensitive echo kept
  - constraint feedback kept
  - token locations (cookie, header, query)
  - nested redaction
  - name false positives (`pincode_area`, `opinion`)
  - model `repr`
  - a **canary** that FastAPI's default handler leaks the same inputs.
- **Mutation:** with the handler unregistered, 3 endpoint tests failed.
- **Remaining:** `RequestValidationError.__str__` still holds raw inputs. Nothing logs it today; any future error reporter must scrub it.

## Bounded doc consistency (F10)
- `.env.example` now states that `ENV` is required and that its Option B (a hosted shared DB) is refused under `ENV=development`. The option itself is unchanged.
- `docs/delivery/staging.md` states that the seed refuses the committed password in every environment.

## Tests run in this pass (no database)
| Run | Result |
|---|---|
| No ENV: `test_db_target_safety` (109), `test_config_fail_closed` (39), `test_meta_cloud_provider` (44), seed tests (16) | **208 passed** |
| Explicit local-dev configuration (import only; never connects; nothing listening): `test_validation_error_sanitizing` (27) + audit-scope unit (1) | **28 passed** |
| `ruff check .` | Passed |
| `python -m mypy app` | No issues (74 files) |
| Collection, whole suite | 708 |

**Pre-run checks:**
- no `DATABASE_URL*`, `ENV` or `PG*` variables
- no `.env`
- no PostgreSQL listening on 5432–5434 (before and after)
- `--noconftest` (the suite's conftest runs migrations)
- no bytecode or pytest cache written.

## Tests not run
- **Every other collected test: 472 cases (708 collected − 236 run).** Almost all are DB-backed.
  - These include the 13 tests in `test_audit_scope_second_remediation.py` and the 2 in `test_webhook_lock_deterministic.py`, which have **never** run.
  - They also include all stage-1 DB tests, which last ran in stage 1.
- `test_migration_rollback.py`.
- The frontend checks: no frontend changes; last run in stage 1 (67 passed).

## Database verification limitations
- No database was started, created or contacted in stage 2 or in this pass.
- DB-backed claims rest on stage-1 runs (before later code changes) or on nothing.
- **Before integration**, a tech lead must run the full suite on an isolated disposable PostgreSQL (expected 708), and repeat the migration cycle (`DATABASE_ROLLBACK_FIX.md`).

## Privacy status
PRIVACY-01 is **unresolved** and needs owner action (`../PRIVACY_INVESTIGATION.md`). The file was not accessed in any round.

## Human approvals required
1. A human security and code review of the whole branch.
2. Tech lead:
   - the configuration and authentication-boundary changes
   - the edits to historical `downgrade()` bodies
   - running the database-backed suite and the migration cycle.
3. Manager: C3 (D-1 to D-6), audit visibility (P-A to P-E), the canonical repository, and commit or push.
4. Privacy owner: PRIVACY-01.
5. Developer and reviewer: the D16 merge order and alembic re-parenting.

## Integration readiness verdict
**A. READY FOR HUMAN SECURITY REVIEW**

Not B:
- database-backed verification is incomplete
- policy decisions are pending
- D16 is unresolved
- no human has reviewed the branch.

No new serious finding was discovered in this pass that would make it C.

**Next-week development** can proceed on a separate branch that does not depend on this one. The developer's local environment must first be moved to a local database (residual risk 10).

## Explicit statements
- No commits made.
- No pushes made.
- No migrations run (in this pass or in stage 2).
- No shared database accessed.
- No staging database accessed.
- No production database accessed.
- No live WhatsApp messages sent.
- PRIVACY-01 was not accessed.
- D16 was not inspected or modified.
- Not production-ready. No staging acceptance. No independent human approval. **No database-backed tests passed in this pass.**

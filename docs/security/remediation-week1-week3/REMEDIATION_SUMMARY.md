# Week 1–3 security remediation: summary

**Date:** 21 Nov 2026.
**Branch:** `security/week1-week3-remediation`, in a separate git worktree. Based on `2610823`. Uncommitted, not pushed.
**Scope:** the seven findings below only. This is **not** a production-readiness claim.

Details:
- `SECURITY_FIX_DETAILS.md`
- `MESSAGING_RELIABILITY_FIXES.md`
- `DATABASE_ROLLBACK_FIX.md`
- `PRIVACY_INVESTIGATION.md`
- `TEST_EVIDENCE.md`
- `CHANGE_INVENTORY.md`

| # | Finding (audit ref, level) | Root cause | Fix | Regression tests | Status |
|---|---|---|---|---|---|
| SECURITY-01 | Org admin self-grant (P1-1, High) | `grant_membership` / `change_role` accepted the caller as the target; a membership gives record access | Server-side refusal (403 + DENIED audit) when the target is the caller; disabled targets refused; revoking own membership still allowed | 9 tests, access checked by reading a synthetic record | **FIXED AND VERIFIED** |
| SECURITY-02 | Cross-org audit leakage (P1-2, High) | Audit view selected events by actor; `audit_event` had no organisation | Events record the org/facility whose access check passed (scope reset per request by middleware); the view filters on it; unscoped events never shown | 7 tests (list, id override, filters, pagination, `has_more`, DB-level check, scope unit, cross-context leak) | **FIXED AND VERIFIED** |
| SECURITY-03 | Fail-open safety config (P0-5, High) | `ENV` defaulted to development, which skipped every check; development accepted with a remote DB; scripts refused only on explicit production; the worker ran no checks | ENV mandatory and validated (not echoed); development only with localhost DBs; scripts fail closed; worker runs the checks | 39 cases incl. end-to-end app import in a subprocess | **FIXED AND VERIFIED** |
| RELIABILITY-01 | Early delivery callback lost (P1-7) | Callback before the worker committed `provider_message_id` was recorded as processed and dropped | Held in a bounded, channel-bound table under an advisory lock shared with the worker; reconciled when the ID is stored; expires after 7 days | 20 cases incl. deterministic race and threaded interleaving | **FIXED AND VERIFIED** (synthetic / fake provider only) |
| RELIABILITY-02 | Real adapter untested (P1-5) | No tests for `MetaCloudProvider` | Tests only, through `httpx.MockTransport` (existing seam; no production change) | 41 cases | **FIXED AND VERIFIED** (no live provider exists: D06) |
| DATABASE-01 | Downgrade to base fails (P2-8) | 79d282 downgrade left a default privilege (blocks `DROP ROLE`); 0001 downgrade left 5 enum types (blocks re-upgrade) | Downgrade bodies only: revoke the default privilege, clear app-role defaults before `DROP ROLE`, drop the named enums | 2 in-suite tests + full isolated up/base/up cycle | **FIXED AND VERIFIED** (isolated local cluster) |
| PRIVACY-01 | Possibly real uploaded photo (P0-6) | A file uploaded to the local dev store; metadata possibly written to the shared DB | Investigated by metadata only; nothing opened, moved or deleted | n/a | **NEEDS OWNER ACTION** |

## Test results (this branch)
Exact commands are in `TEST_EVIDENCE.md`.
- Backend: see `TEST_EVIDENCE.md` §2 (full suite, 543 collected).
- Frontend: 67 passed; typecheck clean; build OK (no frontend changes).
- ruff: clean. mypy: no issues (72 files).
- Migration cycle: isolated `upgrade head → downgrade base → upgrade head` OK.
- Mutation checks: disabling each fix makes its tests fail.

## Residual risks
1. **Policy (SECURITY-01):**
   - Two admins of one organisation can still grant each other memberships (audited, no two-person rule).
   - `POST /staff` lets an admin create an account whose password they know.
   - Cross-org staff policy (O6) is still open.
2. **Policy (SECURITY-02):**
   - Pre-migration audit rows, sign-ins and denied cross-org attempts are shown in no org view.
   - Decide whether a target org should see attempts against it.
3. **Developer environment:** the developer's local `.env` (development + shared remote DB) will now refuse to start. They must move to a local database (intended).
4. **Messaging:**
   - Concurrent opposite-order webhooks may deadlock and retry (no loss).
   - An `UNKNOWN` send cannot be matched.
   - Not observed against real Meta timing.
   - Media download size and host trust are noted for follow-up.
5. **Migrations:**
   - Downgrade bodies of 0001, 0002 and 79d282 were edited (reviewer to accept).
   - Not run on Supabase.
   - Never downgrade the shared DB.
6. **Integration:**
   - The uncommitted D16 migration `e4c1a7b9d2f6` also revises `d2b6e8f0a1c3`; it must be re-parented onto `a6e9d4b2c8f1` when combined.
   - `tests/test_db_grants.py` will need a trivial merge.
7. **Privacy:** owner action outstanding (see `PRIVACY_INVESTIGATION.md`).
8. **Repository:** Week 3 code still lives only on the personal fork (audit P0-2). This branch is based on that code and is not in the team repository.

## Approval required
- Code review of every file in `CHANGE_INVENTORY.md` by a second developer / tech lead (CLAUDE.md: AI review does not replace it).
- Approval for the authentication-boundary changes (CLAUDE.md "Permissions"): the admin authorisation rule and the startup refusal rules.
- Decisions on the policy points above (manager; D04 / F004 / F037 follow-ups).
- Acceptance of edited downgrade bodies in existing migrations.
- Commit and push (not done; each needs explicit approval), and which repository (fork or team) receives this branch.
- Privacy owner: PRIVACY-01 actions.

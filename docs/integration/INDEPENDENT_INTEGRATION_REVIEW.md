# Independent review of the W1–W3 consolidation

**Branch:** `integration/w1-w3-consolidation` @ `baca700` (local only, not pushed)
**Date:** 2026-11-21
**Scope:** integration diff, registration/security interplay, conflict resolutions, Alembic merge, DB-target guards, audit scoping, authn/authz, 422 sanitising, registration and search, webhook/idempotency, seed safety, tests changed during consolidation, and commit structure.

## 0. Independence and method
- **Conflict of interest:** the same assistant session that built the consolidation also wrote this review. To reduce that bias:
  - a **blind sub-agent** reviewed the diff. It was given the code but not my conclusions.
  - **I re-checked every finding below myself** with commands. Nothing is reported only because the sub-agent said so.
- **Each statement is labelled:**
  - **Verified:** I checked it with a command or by running code on this machine.
  - **Claim:** it comes from earlier reports or commit messages and was not re-executed in this review.
  - **Assumption:** stated explicitly.
- **No database was used for this review.** The F4 check ran pydantic plus the sanitiser in-process with dummy localhost DB URLs.

## 1. Branch structure (Verified)
| Item | Value |
|---|---|
| Base | `2610823` (feat/d05-content-w3-messaging) |
| Team main merged | `773fb25` (#33 `/overview/trends`, #34 nurse1/asha1 seed) |
| Registration | `feat/registration-redesign` @ `827f703` |
| Security | `security/week1-week3-remediation` @ `3c268cb` |
| Consolidation commits | `598c29a`, `13f75ec`, `2299a82`, `db5e417`, `507da86`, `3492caa`, `baca700` |
| Migration head | single head `b7c3e9d1f2a4`, a merge of `e4c1a7b9d2f6` + `a6e9d4b2c8f1` |
| Not included | team PR #35 `feat/team-accounts` (open); UI-polish stash, kept as `preserve/ui-polish-stash-2026-11-07` → `463aaec` |
| Remote | nothing pushed; team `main` untouched |

## 2. Were any security fixes lost or weakened? — **No (Verified)**
- Each of these files at `baca700` is **byte-identical** to the security branch `3c268cb`:
  - `admin.py`, `deps.py`, `audit_service.py`, `validation_errors.py`, `db_target.py`, `startup_checks.py`, `outbox.py`, `inbound.py`
- `main.py` differs only by the added registration router.
- `overview.py` (team #33) differs from team main only by two added `note_scope_for_facilities` calls. Those calls scope the new trends audit events.
- The migrations `e4c1…`, `f3a8…` and `a6e9…` are identical to their source branches. The merge revision only joins the heads.
- The blind agent ran a line-survival check: every line added by the security branch is present at the tip, except lines that were deliberately superseded.
- **Every security fix is present:**
  - admin self-grant refusal
  - disabled-account refusal (grant and role change)
  - org-scoped audit view
  - fail-closed DB target on all six entry points
  - `SEED_PASSWORD` required
  - 422 password redaction
  - early-callback hold with advisory lock
  - Meta adapter tests
  - downgrade fixes

## 3. Conflict resolutions (Verified)
| Conflict | Resolution | Check |
|---|---|---|
| `apps/web/src/api/client.ts` (end of file) | Both API groups kept. The first attempt lost `inboxApi`'s closing `};`, which was fixed before commit | `tsc` + vitest 143 pass (Claim: run during the consolidation) |
| Two Alembic heads | Merge revision `b7c3e9d1f2a4` | `test_single_head`; scenarios A–F (Claim: run during the consolidation) |
| `test_migration_rollback` relative `downgrade -2` | Relative steps across a merge are an "Ambiguous walk". Changed to `downgrade d2b6e8f0a1c3` then `upgrade head` (`3492caa`) | Test intent kept: the round trip still covers the security migrations |
| `seed_registration_demo` (new script) | Guard added and listed in `test_db_target_safety.ENTRY_POINTS` (`db5e417`) | Verified: all 6 DB scripts are guarded |

**Test totals:** backend 757 and frontend 143 passed on a disposable local DB during the consolidation (**Claim**; not re-run in this review). CI has **not** run on this branch.

## 4. Findings
None of these were introduced by a merge conflict. They are gaps between the security model and newly integrated code (registration, team #33). **None is fixed in this review.** Fixes need your approval.

| # | Severity | Finding | Status |
|---|---|---|---|
| F1 | Medium | No test checks the audit **scope** (`organization_id`) of `/overview/trends` events or registration events. `test_overview_trends.py`, `test_registration.py` and `test_registration_integration.py` have 0 `organization_id` references. The scoping code exists, but a regression would not be caught. | **Verified** (grep) |
| F2 | Medium | Draft endpoints in `registration.py`: `_my_draft` uses `find_active_membership` without noting the audit scope. `get_draft`, `update_draft` and `list_drafts` write no audit event. `discard_draft` audits `registration.draft_discard` **unscoped**, so org admins cannot see it. `create_draft` is scoped correctly. Drafts can contain identity data, so reads should be audited like other patient reads. | **Verified** (code read) |
| F3 | Medium | Care-assignment `_assignment_ids` (`registration.py`, about lines 148–165) checks membership and role but not `StaffUser.active`. A **disabled** account can be assigned as ASHA/nurse on a new registration. This conflicts with the security branch's disabled-account rule for grants and role changes. | **Verified** (code read) |
| F4 | **High (privacy)** | The 422 sanitiser redacts secret-like **field names** only. For `POST /registrations`, a model-level validator error carries the whole `identity` object in `input`. In the sanitised response, the **patient name and ABHA id are echoed** (phone was not echoed in the test case). The error stays useful (`loc ('body','identity')`, `value_error`). | **Verified by execution** with synthetic data: `'Synthetic Zeta Patient'` echoed: True, `'SYN-ABHA-9'` echoed: True, phone: False |
| F5 | Low | `test_db_target_safety.ENTRY_POINTS` is hand-maintained. A new script that opens a DB connection is not caught unless someone adds it to the list. All 6 current scripts are guarded. | **Verified** |
| F6 | Info | An idempotent replay of `POST /registrations` (same key) returns the original record without a new audit event. Arguably correct, but undocumented. | Claim (blind agent), consistent with code read |
| F7 | Info | `update_draft` does not re-check `REGISTER_MOTHER` on each save, only at creation. The final submit does check it. | Claim (blind agent), consistent with code read |
| F8 | — | No sensitive fragments (PRIVACY-01 details, credentials) in committed docs at the tip | **Verified** (script compare; see transition report) |

**Historical migrations:** the only edits to old migrations are the downgrade fixes from `3c268cb`. No upgrade path was changed (**Verified**, diff).

## 5. Claimed complete but not sufficiently verified
| Item | Why it is insufficient |
|---|---|
| "757/143 tests pass" | Run once locally during the consolidation, not by CI, and not re-run after the last doc-only commits |
| Webhook / outbox correctness | Simulated provider and MockTransport only. No live provider (D06) |
| Frontend screens (registration wizard, trends, inbox) | `tsc`, vitest and build only. No systematic browser check, just a local smoke test of the registration wizard |
| Staging fail-closed config | Tested in unit tests. Never deployed |
| Migration scenarios A–F | Local disposable DB only |
| Clinical rules (EDD = LMP + 280, trimester, risk values) | Implemented as specified in D16; **not clinically signed off** |

## 6. Recommended follow-ups (not implemented)
1. **F4** (before any staging use with real-like data): drop `input`/`ctx` from 422 errors whose `loc` is under patient-identity models, or drop `input` from all 422 errors. Add a test using the synthetic payload above.
2. **F3:** require `StaffUser.active` in `_assignment_ids`. Add a test.
3. **F2:** route draft endpoints through `roles_at_facility` (scope) and audit reads and discards.
4. **F1:** add `organization_id` assertions for trends and registration events.
5. **F5:** derive the entry-point list by scanning `app/scripts` for DB use, or assert that every script imports the guard.
6. Run CI on the branch once it is pushed (needs your approval).

**Verdict:** the consolidation **preserved every security fix** and is a sound baseline. **F4 should be fixed before staging with real-like data.** F2/F3 should be fixed before Week 4 code builds on registration and assignments.

# Week 1–3 consolidated verification (integrated baseline)

**Code:** `integration/w1-w3-consolidation`. Evidence comes from runs on this branch only: the full backend suite, frontend tests and build, the migration scenarios, and a live smoke test on running servers. See `TEST_REPORT.md`. Earlier per-branch results are cited only as history.

**Human review:**
- **No task or gate on this page has had the human review the tracker requires**: no Saturday review, no second-developer review, no tech-lead review.
- "Verified" below means *automated or locally executed evidence*, never "accepted".
- **SG1, SG2 and SG3 remain NOT ACCEPTED.**

## 1. Acceptance tests and pilot checks
| AT / P | Implementation (integrated) | Actual verification | Evidence | Remaining gaps | Dependencies | Human review |
|---|---|---|---|---|---|---|
| AT01 sessions | Implemented | Automated pass | `test_auth.py`, `test_staging_safety.py` (CSRF, refresh) | Staging not run | Staging (W1-A4) | None |
| AT02 isolation | Implemented, **strengthened** (admin self-grant blocked; org-scoped audit; disabled accounts) | Automated pass; live smoke (self-grant 403; org audit view scoped) | `test_access_isolation.py`, `test_org_admin*.py`, `test_security_admin_remediation.py`, `test_audit_scope_second_remediation.py` | Admin second-account path (policy C3); multi-org audit policy | Manager (D-1..D-6, P-A..P-E) | None |
| AT03 shared phone | Implemented; search now one row per person | Automated pass | `test_shared_phone.py`, `test_registration.py::test_two_mothers_on_one_phone…`, `test_registration_integration.py` | — | — | None |
| AT04 audit integrity | Implemented (append-only grants) + org scope | Automated pass | `test_audit.py`, `test_db_grants.py` (exact grants incl. both branches' tables) | Historical rows unscoped (policy) | Manager (P-C) | None |
| AT05 repeatable foundation | Fresh setup + migrations reproducible locally | Local pass: fresh → head; base → head; branch-head upgrades (`MIGRATION_RECONCILIATION.md`) | Migration scenarios A–F; CI config | **Staging never deployed**; CI not run for this branch (not pushed) | W1-A4, W1-B2 | None |
| AT06–AT10 (SG2 care) | Implemented (API + screens); registration redesign adds structured baseline | Automated (API) pass; screens: logic tests + live smoke only | `test_sg2_acceptance.py`, `test_care_api.py`, `test_records_api.py`, `test_next_step_api.py`, `test_public_urgent_help.py` | **Clinical content is placeholder (D05)**; SG2.md manual scripts not run; no browser tests | Doctor (D05), staging | None |
| AT11 real outbound | Adapter implemented; tested with a mocked transport | **Not passed** (a mock does not count) | `test_meta_cloud_provider.py` (mocked) | No provider, credentials, templates | Manager (D06) | None |
| AT12 retries / stale sends | Implemented; early-callback hold added | Simulated pass | `test_messaging_outbox.py`, `test_delivery_callback_race.py`, `test_webhook_lock_deterministic.py` | Not live | D06 | None |
| AT13 inbound media / identity | Implemented | Simulated pass | `test_messaging_inbox.py` | Not live; no handsets | D06 | None |
| AT14 audio and preferences | Preferences, opt-out implemented | Partial (preferences only) | `test_messaging_outbox.py` opt-out tests | **No approved audio** | Doctor/manager (D08, M023) | None |
| AT28 patient / caregiver | Staff-managed caregiver grants; patient access switched off | Model/API level pass | `test_caregiver_access.py`, `test_caregiver_grants_api.py` | Patient/caregiver sign-in not built | Manager (D07) | None |
| AT30 durable jobs (SG5, early) | Lease, retry, crash → UNKNOWN | Simulated pass | Worker tests in `test_messaging_outbox.py` | Not live | D06 | None |
| P01 / P03 | Covered by AT02/AT03; **P01's "one has no phone" is now supported** (phoneless registration + name search) | Automated pass | `test_registration_integration.py::test_a_mother_without_a_phone_is_found_by_name` | Staging | Staging | None |
| P02, P05, P08–P10 | Mapped in SG2.md | Automated only | SG2 tests | Manual scripts not run | Staging | None |
| P04 | Model level | Blocked | — | D07 | Manager | None |
| P06, P07 | Simulated | Not run on handsets | — | D06 | Manager | None |

## 2. Gates
| Gate | Status | Why not accepted |
|---|---|---|
| SG1 (Week 1) | **Not accepted** | No staging run (AT05); no review |
| SG2 (Week 2) | **Not accepted** | Clinical content unapproved (D05); manual scripts not run; no review |
| SG3 (Week 3) | **Not accepted** | No live provider (D06): "a mock connector does not pass" |

## 3. Tracker tasks (28 planned + 4 extra)
**Status words:**
- *Implemented*: in the integrated code.
- *Auto*: automated tests on this branch pass.
- *Live*: works on the running integrated servers (smoke).

| Task | Title (short) | Implementation | Verification on this branch | Gaps / dependencies | Review |
|---|---|---|---|---|---|
| W1-A1 | Protect main, CI tied to SHA | Partial | CI config present; not run for this branch | Branch protection unproven (D03, D15) | None |
| W1-A2 | Backend CI findings | Implemented | ruff, mypy, pytest pass | — | None |
| W1-A3 | D04 auth/tenant/audit proposal | Implemented (doc) | — | Needs review (D04) | None |
| W1-A4 | Synthetic staging backend | Hardened code (fail-closed ENV, DB-target guard, `SEED_PASSWORD`) | Auto (config tests) | **Not deployed** | None |
| W1-A5 | Episode model | Implemented | Auto (`test_episode_model.py`; one active per mother via registration too) | D13 (developer decision) | None |
| W1-A6 | Revoke app-role `alembic_version` | Implemented | Auto (`test_staging_safety.py`) | — | None |
| W1-B1 | SG1 PRs, web CI | Implemented | tsc, vitest, build pass | — | None |
| W1-B2 | Vercel staging | Config only | — | **Not deployed** | None |
| W1-B3 | AT01–AT05 on staging | Not done | — | Staging | None |
| W1-B4 | Refresh status.md | Stale | — | Needs update (see FINAL status) | None |
| W1-B5 | WhatsApp comparison | Doc | — | Manager (D06) | None |
| W1-B6 | Doctor intake packet | Doc | — | Doctor (M008) | None |
| W1-B7 | UI foundation | Implemented | Build; live smoke | No visual/browser tests | None |
| W1-B8 | D13–D15 proposals | Doc | — | Manager | None |
| W2-A1 | Plan/task model, private files | Implemented | Auto | — | None |
| W2-A2 | Patient/caregiver access (D07) | Staff-managed grants only | Auto (model/API) | D07 | None |
| W2-A3 | Dating, plan, appointments, tasks API | Implemented (+ D16 dating basis) | Auto | D05 content; D16 dating rule needs doctor | None |
| W2-A4 | Reports, prescriptions, observations, referrals, contacts | Implemented | Auto | — | None |
| W2-A5 | Next action, birth plan, caregiver | Implemented | Auto | — | None |
| W2-B1 | Dating/plan/calendar/Today screens | Implemented | Build only | No browser tests | None |
| W2-B2 | Reports/prescriptions/referrals screens | Implemented | Build only | No browser tests | None |
| W2-B3 | Next step, birth plan, urgent help | Partial | Auto (API), build | Urgent wording (D05) | None |
| W2-B4 | Synthetic scenarios, SG2 tests | Implemented | Auto | Manual scripts not run | None |
| W2-B5 | Doctor packet (ANC, urgent wording) | Doc | — | Doctor (D05) | None |
| W3-A1 | Adapter, signed webhook, outbox | Implemented | Auto (mocked adapter; signed webhook; outbox) | **Live: D06** | None |
| W3-A2 | Media privacy, inbox access | Implemented (+ audit scope) | Auto | — | None |
| W3-A3 | Templates, delivery states | Implemented (+ early-callback hold, lock) | Auto (DB-backed; the lock test is deterministic via `pg_locks`) | Live: D06 | None |
| W3-A4 | Inbound becomes inbox items | Implemented | Auto (simulated) | Live: D06 | None |
| W3-B1 | Staff inbox UI | Implemented | Build only | No browser tests | None |
| W3-B2 | Audio, preferences, opt-out, fallback | Partial | Auto (preferences, opt-out) | Audio (D08) | None |
| W3-B3 | Duplicate webhook, failed send, opt-out, shared phone, bad file tests | Implemented | Auto | Handset scripts not run | None |
| W3-B4 | Doctor packet (audio, templates) | Doc | — | Doctor (M023) | None |
| X F004/F015/F037/F038 | Role table, family access, admin console, handover | Implemented (+ security fixes to F004/F037) | Auto | Policy C3 | None |
| X D05 path | Approved-content loader | Implemented (+ fail-closed guard) | Auto | Doctor approval | None |
| X D16 | Structured registration (backend) | Implemented | Auto (`test_registration.py`) | **Doctor sign-off (EDD rule, trimester, risk values)** | None |
| X Registration redesign | Wizard, Registration tab, search | Implemented | Auto (frontend + backend integration); live smoke | No browser tests | None |
| X Security remediation | Rounds 1–3 | Implemented | Auto (all DB-backed security tests now run, see TEST_REPORT) | Policies C3, P-A..P-E | None |

# Week 1–3 acceptance readiness (consolidated baseline)

**Baseline:** `integration/w1-w3-consolidation` @ `baca700`. The per-item evidence detail is in `W1-W3_CONSOLIDATED_VERIFICATION.md`; this page adds what each item still needs **to be accepted**.

**Rules (from the tracker and `CLAUDE.md`):**
- A task is accepted only when it is merged, demoed at the Saturday review, peer-reviewed, and has its evidence linked.
- A gate is accepted only by its required human review.
- **No item below is accepted.** "Verification status" describes executed evidence only.

**Verification status words:**

| Status | Meaning |
|---|---|
| **Auto ✓** | Automated tests pass on this baseline (backend 757 / frontend 143, run on a disposable DB) |
| **Live ✓** | Exercised on the running integrated servers (local smoke) |
| **Sim ✓** | Passes with the simulated provider only |
| **Not run** | — |
| **Blocked** | — |

## 1. Gates
| Gate | Required for acceptance | Have | Missing | Gate status |
|---|---|---|---|---|
| **SG1** (Week 1) | AT01–AT05 on staging; branch protection; reviews | AT01–AT04 Auto ✓; local fresh setup/migrations ✓ | **Staging run (AT05)**, branch protection evidence (D03/D15), Saturday review, peer review | **NOT ACCEPTED**, ready for review except staging |
| **SG2** (Week 2) | AT06–AT10 incl. SG2.md manual script; clinician-approved ANC plan | AT06–AT10 Auto ✓ (API); screens build | **D05 clinical approval**, SG2.md on staging, browser checks, reviews; AT28/P04 blocked by D07 | **NOT ACCEPTED** |
| **SG3** (Week 3) | AT11–AT14 with a **real provider** ("a mock connector does not pass") | AT12/AT13 Sim ✓; AT11 adapter mocked; preferences/opt-out Auto ✓ | **D06 provider**, approved templates/audio (D08, M023), handset scripts, reviews | **NOT ACCEPTED** (Blocked: D06 and more) |

## 2. Acceptance tests and pilot checks
| Item | Actual implementation | Test evidence | Verification status | Remaining gap | Human review required | Gate |
|---|---|---|---|---|---|---|
| AT01 sessions | Cookie sessions, refresh, CSRF | `test_auth`, `test_staging_safety` | Auto ✓, Live ✓ (sign-in) | Staging | Peer + Saturday | SG1 |
| AT02 isolation | Facility/org checks; admin self-grant blocked; org-scoped audit | `test_access_isolation`, `test_org_admin*`, `test_security_admin_remediation`, `test_audit_scope_second_remediation` | Auto ✓, Live ✓ (self-grant 403, scoped audit) | Policies C3, P-A..P-E | Peer + tech lead (auth boundary) | SG1 |
| AT03 shared phone | Never merged by phone; search one row per person | `test_shared_phone`, `test_registration*` | Auto ✓ | — | Peer | SG1 |
| AT04 audit integrity | Append-only grants; org scope | `test_audit`, `test_db_grants` | Auto ✓ | Historical rows unscoped (P-C) | Peer | SG1 |
| AT05 repeatable foundation | Fresh setup, migrations, CI config | Migration scenarios A–F; `test_migration_rollback` | Local ✓; **CI not run on this branch; staging Not run** | Staging; push/CI | Tech lead | SG1 |
| AT06–AT10 | Dating, plan, appointments, tasks, reports, next step, urgent help | `test_sg2_acceptance`, `test_care_api`, `test_records_api`, `test_next_step_api`, `test_public_urgent_help` | Auto ✓ (API) | D05 content; SG2.md; browser | Doctor (D05) + peer | SG2 |
| AT28 patient/caregiver | Staff-managed grants; patient access off | `test_caregiver_access`, `test_caregiver_grants_api` | Auto ✓ (model/API) | **D07** | Manager | SG2 |
| AT11 real outbound | Meta adapter | `test_meta_cloud_provider` (mocked) | **Blocked** (mock does not count) | D06 | Manager | SG3 |
| AT12 retries/stale | Outbox lease, retry, UNKNOWN, early-callback hold + lock | `test_messaging_outbox`, `test_delivery_callback_race`, `test_webhook_lock_deterministic` | Sim ✓ | Live provider | Peer | SG3 |
| AT13 inbound media/identity | Signed webhook, dedupe, unlinked queue, link with identity check | `test_messaging_inbox` | Sim ✓ | Live provider; handsets | Peer | SG3 |
| AT14 audio/preferences | Preferences, opt-out, call-instead | Outbox/inbox tests | Partial: preferences Auto ✓; **audio Blocked** | D08, M023 | Doctor/manager | SG3 |
| AT30 durable jobs | Worker lease and crash handling | Outbox tests | Sim ✓ | Live | Peer | (SG5 early) |
| P01 / P03 | Shared phone; **phoneless mother now registrable and findable** | `test_registration_integration` | Auto ✓ | Staging | Peer | SG1/SG2 |
| P02, P05, P08–P10 | Mapped in SG2.md | SG2 tests | Auto (partial) | Manual scripts | Peer | SG2 |
| P04 | Model level | — | **Blocked: D07** | D07 | Manager | SG2 |
| P06, P07 | Simulated | — | **Not run on handsets** | D06 | Manager | SG3 |

## 3. Tracker tasks
| Task | Actual implementation | Verification status | Remaining gap | Human review required | Gate |
|---|---|---|---|---|---|
| W1-A1 Protect main, CI per SHA | CI config | Not run for this branch | Branch protection evidence (D03, D15) | Tech lead | SG1 |
| W1-A2 Backend CI findings | Done | Auto ✓ (ruff, mypy, pytest) | — | Peer | SG1 |
| W1-A3 D04 proposal | Doc | n/a | Review of D04 | Manager/tech lead | SG1 |
| W1-A4 Staging backend | Fail-closed config in code | Auto ✓ (config tests) | **Not deployed** | Tech lead | SG1 |
| W1-A5 Episode model | Done | Auto ✓ | D13 confirmation | Manager | SG1 |
| W1-A6 Revoke `alembic_version` | Done | Auto ✓ | — | Peer | SG1 |
| W1-B1 SG1 PRs / web CI | Done | Auto ✓ (tsc, vitest, build) | — | Peer | SG1 |
| W1-B2 Vercel staging | Config | Not run | **Not deployed** | Tech lead | SG1 |
| W1-B3 AT01–AT05 on staging | — | Not run | Staging | Tech lead | SG1 |
| W1-B4 status.md | Stale | — | Update `status.md`, `phases.md`, `progress.md` | Peer | SG1 |
| W1-B5 WhatsApp comparison | Doc | n/a | D06 | Manager | SG1 |
| W1-B6 Doctor intake packet | Doc | n/a | M008 answers | Doctor | SG1 |
| W2-A1 Plan/task model, files | Done | Auto ✓ | — | Peer | SG2 |
| W2-A2 Patient/caregiver access | Staff grants only | Auto ✓ | D07 | Manager | SG2 |
| W2-A3 Dating/plan/appointments/tasks API | Done (+ D16 dating basis) | Auto ✓ | D05; D16 dating rule | Doctor + peer | SG2 |
| W2-A4 Reports/prescriptions/referrals API | Done | Auto ✓ | — | Peer | SG2 |
| W2-A5 Next action/birth plan API | Done | Auto ✓ | — | Peer | SG2 |
| W2-B1 Dating/plan/calendar/Today screens | Done | Build only | Browser checks | Peer | SG2 |
| W2-B2 Reports/prescriptions/referrals screens | Done | Build only | Browser checks | Peer | SG2 |
| W2-B3 Next step/birth plan/urgent help | Partial | Auto ✓ (API) | D05 wording | Doctor | SG2 |
| W2-B4 Synthetic SG2 tests | Done | Auto ✓ | Manual scripts | Peer | SG2 |
| W2-B5 Doctor packet D05 | Doc | n/a | D05 | Doctor | SG2 |
| W3-A1 Adapter/webhook/outbox | Done | Auto ✓ (mocked) | D06 live | Manager + peer | SG3 |
| W3-A2 Media privacy, inbox access | Done (+ audit scope) | Auto ✓ | — | Peer | SG3 |
| W3-A3 Templates, delivery states | Done (+ early-callback hold) | Auto ✓ / Sim ✓ | D06 live | Peer | SG3 |
| W3-A4 Inbound to inbox items | Done | Sim ✓ | D06 live | Peer | SG3 |
| W3-B1 Staff inbox UI | Done | Build only | Browser checks | Peer | SG3 |
| W3-B2 Audio/preferences/opt-out | Partial | Auto ✓ (preferences) | D08 audio | Doctor/manager | SG3 |
| W3-B3 Duplicate/failed/opt-out/shared-phone/bad-file tests | Done | Auto ✓ | Handset scripts | Peer | SG3 |
| W3-B4 Doctor packet audio/templates | Doc | n/a | M023 | Doctor | SG3 |
| (extra) F004/F015/F037/F038 | Done (+ security fixes) | Auto ✓ | Policy C3 | Tech lead | — |
| (extra) D16 structured registration | Done | Auto ✓ | **Doctor sign-off** (EDD, trimester, risk values) | Doctor + manager | — |
| (extra) Registration redesign | Done | Auto ✓, Live ✓ | Browser checks | Peer | — |
| (extra) Security remediation | Done | Auto ✓ (all security tests run) | Policies; review | Tech lead | — |

## 4. What a reviewer needs to accept SG1 soonest
SG1 has the shortest path. To close it:
1. Deploy staging (W1-A4/W1-B2) from the reviewed baseline.
2. Run AT01–AT05 there and record the SHA.
3. Evidence branch protection.
4. Hold the Saturday review with a second-developer peer review.

# Tracker verification matrix (Weeks 1–5)

**Legend:**
- **VERIFIED:** automated tests pass on this branch and, where noted, the live local API walkthrough.
- **IMPLEMENTED_NOT_VERIFIED:** built but not exercised by an automated or live check.
- **PARTIALLY_IMPLEMENTED**
- **MISSING**
- **BLOCKED:** by a named decision or resource.
- **OUT_OF_SCOPE:** not Claude's task.

**Notes:**
- "Verified" here never means *accepted*. Every gate needs human review.
- The Week 1–3 rows are re-checked by the full backend suite on this branch, plus the frontend tests and the live walkthrough. Their detail is in `docs/integration/W1-W3_ACCEPTANCE_READINESS.md`.

## Weeks 1–3 (regression on this branch)
| Task | Area | Status | Evidence / gap |
|---|---|---|---|
| W1-A1 | Protect main, CI per SHA | BLOCKED | Branch protection evidence (D03/D15); CI not run (not pushed) |
| W1-A2 | Backend CI checks | VERIFIED | ruff, mypy, pytest (full suite) |
| W1-A3 | D04 proposal | OUT_OF_SCOPE | Review by the manager or tech lead |
| W1-A4 / W1-B2 | Staging backend and frontend | BLOCKED | Never deployed |
| W1-A5 | Episode model | VERIFIED | `test_episode_model` |
| W1-A6 | `alembic_version` revoked | VERIFIED | `test_db_grants` |
| W1-B1 | Web CI | VERIFIED | tsc, vitest, build |
| W1-B3 | AT01–AT05 on staging | BLOCKED | Staging |
| W1-B4 | status.md | PARTIALLY_IMPLEMENTED | `progress.md`/`phases.md` updated in this work; `status.md` still old |
| W2-A1…A5 | Plans, dating, appointments, tasks, reports, next step | VERIFIED | `test_care_api`, `test_records_api`, `test_next_step_api`, `test_sg2_acceptance` |
| W2-A2 | Patient/caregiver access | BLOCKED | D07 (staff-managed grants only) |
| W2-B1…B4 | Screens and SG2 tests | IMPLEMENTED_NOT_VERIFIED (screens) / VERIFIED (API) | No browser automation |
| W3-A1…A4 | Adapter, webhook, outbox, inbox | VERIFIED (simulated) | Live provider BLOCKED on D06 |
| W3-B1…B3 | Inbox UI, preferences, tests | VERIFIED (API) / IMPLEMENTED_NOT_VERIFIED (UI) | Audio BLOCKED (D08, M023) |
| Registration redesign, D16, security remediation, pre-Week-4 F1–F5 | — | VERIFIED | Full suite; live walkthrough steps 2–3 |

## Week 4 (SG4)
| Task | Status | Evidence | Gap |
|---|---|---|---|
| W4-A1 / M025 data model | VERIFIED | Migration round trip; twins, independent-history and no-episode tests | Paediatric review of event meaning |
| W4-A2 / M026 design | IMPLEMENTED_NOT_VERIFIED (review) | `docs/decisions/M026-pause-transfer.md`; concurrency tests | Human review required |
| W4-A3 / M027 birth, twins, discharge | VERIFIED | AT15, AT16, AT29 tests; live steps 6–8 | Approved discharge instructions |
| W4-A4 / M028 loss, transfer, readmission | VERIFIED (simulated provider) | AT17, AT18 tests; live steps 10–11 | Live provider (D06); M031 wording |
| W4-B1 screens: birth, twins, discharge | IMPLEMENTED_NOT_VERIFIED | tsc, build, vitest helpers | Browser check |
| W4-B2 screens: loss, transfer, readmission | IMPLEMENTED_NOT_VERIFIED | tsc, build | Browser check; wording placeholder |
| W4-B3 / M029 follow-up, concerns, FP | VERIFIED (API) | F024/F025/FP tests; live step 9 | Approved postnatal schedule; after-hours route |
| W4-B4 / M032 tests + SG4.md | VERIFIED | 28 tests; `test-scripts/SG4.md` | Tester run on staging |
| M030 field scenarios | OUT_OF_SCOPE | — | Team lead |
| M031 clinical review | OUT_OF_SCOPE / BLOCKS acceptance | — | Doctor and paediatric reviewer |

## Week 5 (SG5 part 1)
| Task | Status | Evidence | Gap |
|---|---|---|---|
| W5-A1 / M033/M036 offline draft rules | VERIFIED | AT20 tests (replay, stale, unassigned, revoked); live 14–16 | Tech-lead approval of device and data rules |
| W5-A2 child plan, guardian, withdrawal controls | VERIFIED | Plan versioning, guardian lifecycle, withdrawal tests | Approved schedule (M039); D07 |
| W5-A3 / M035 infancy workflows, vaccines, measurements | VERIFIED | AT19 tests; live 12–13 | Paediatric review |
| W5-A4 / M037 guardian permissions, content | VERIFIED (mechanics) | AT21, AT29 guardian tests | 12 packages (M038); approvals |
| W5-B1 child care screens | IMPLEMENTED_NOT_VERIFIED | tsc, build | Browser check |
| W5-B2 offline drafts in the browser | PARTIALLY VERIFIED | `drafts.test.ts` (7); service worker in build | **Real browser offline reload not run** |
| W5-B3 content and guardian screens | IMPLEMENTED_NOT_VERIFIED | tsc, build | Browser check |
| W5-B4 / M040 low-end Android test | BLOCKED | — | Needs a device and tester |
| M038 / M039 | OUT_OF_SCOPE | — | Manager; doctor and paediatric reviewer |

## Acceptance tests
| AT | Status (engineering) | Human acceptance |
|---|---|---|
| AT15, AT16, AT18, AT29 | VERIFIED on synthetic data | Pending (paediatric reviewer, doctor) |
| AT17 | VERIFIED with the simulated provider | Pending (doctor). Live provider needed for real messages |
| AT19 | VERIFIED | Pending (paediatric reviewer) |
| AT20 | VERIFIED (server and client logic) | Pending (tech lead). Device test outstanding |
| AT21 | PARTIALLY: mechanics verified; 12 packages not produced | Pending (doctor, paediatric reviewer) |

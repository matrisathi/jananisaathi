# Final status: Weeks 4–5

**Status: READY FOR HUMAN REVIEW.** The complete backend regression with Week 5 code passed: **849/849**, run in five sequential resource-conscious chunks (2026-11-21/22). See `WEEK5_TEST_EVIDENCE.md` §5.

- **Branch:** local `w4/sg4-sg5-part1` from `b29c48a`.
- **State:** uncommitted, not pushed, not merged.
- **No gate is accepted:** SG4 and the AT19–AT21 interim check are ready for review; SG1–SG3 are still unaccepted.

## Done
- **Week 4 (SG4):**
  - birth and twins as separate people;
  - a child without an episode;
  - per-subject discharge, readmission, loss with a subject-scoped message pause, and transfer with an accept step;
  - postnatal and newborn follow-up with missed-contact tasks;
  - private concerns and family-planning notes;
  - screens for all of the above;
  - `M026` design and `SG4.md` script.
- **Week 5 (SG5 part 1):**
  - clinician-approved versioned child plan;
  - vaccine doses (planned / given here / reported / unknown, verified, no duplicates);
  - raw measurements; reported milestones; child referrals;
  - guardian lifecycle with a single access check;
  - content approval, publish and withdraw with send-time and public-link enforcement;
  - offline visit drafts: once-per-operation sync, conflicts for human review, assignment re-checked at sync, app-shell service worker, IndexedDB drafts cleared on sign-out after a warning;
  - closing the maternal episode without affecting children.

## Verified
| Check | Result |
|---|---|
| Full backend suite at the Week 4 checkpoint | **834 passed** |
| Week 5 tests | **26 passed** |
| Full suite with Week 5 | **849 passed** in 5 sequential chunks (not one uninterrupted run) |
| ruff, mypy (90 files) | Clean |
| tsc, vitest | **156 passed** |
| Build | Succeeded |
| Migrations | Single head `2b3c4d5e6f02`; round trips and `alembic check` clean |
| Live end-to-end against a running local API | **22/22** |

## Owed before merge
1. Your approval to commit, then push for CI.

## Human decisions and reviews outstanding
Details are in `WEEK4_REVIEW_CHECKLIST.md` and `REMAINING_GAPS_AND_RISKS.md`.
- **Doctor and paediatric reviewer (M031, M039):**
  - event meaning;
  - who may discharge;
  - loss and discharge wording (all placeholder);
  - approved postnatal and vaccine schedules.
- **Tech lead:**
  - M026 concurrency;
  - offline device and data rules (T016);
  - new capabilities;
  - R-1 access-log query strings.
- **Manager:**
  - entry at risk (SG1–SG3 not accepted);
  - D06, D07, G11/G12;
  - M038 content packages;
  - the W5-B4 device test.

## Not done (by design or blocked)
- No push, deployment, merge, live messages or real data.
- No browser automation.
- No device test.
- No content-send UI.
- No audio upload.
- See the gaps list.

**Next action:** decide on committing (one commit per week or per task) and on pushing for CI; then the human reviews in `WEEK4_REVIEW_CHECKLIST.md`.

# JananiSaathi (MatriSathi): executive status, Weeks 1–3

**Audit date:** Friday 20 Nov 2026. This is the end of Week 3 on the original tracker dates (16–20 Nov). The team's own `progress.md` shifted the plan by one week, which would make today the end of Week 2.
**Method:** read-only inspection of the repository, plus test runs on exported copies against a throwaway local database.
**Baseline audited:** commit `2610823`, the newest commit (8 Nov).

## 1. Project overview
JananiSaathi is a web application for facility staff (doctors, nurses, ANMs, coordinators, ASHAs) in rural and semi-urban India. It is meant to track a mother's pregnancy, coordinate care tasks, and communicate with families over WhatsApp. It is deliberately "assistive only": it makes no diagnoses, risk scores or clinical interpretations.

The stack is a single Python/FastAPI service with PostgreSQL, a React web app, and a separate background worker for WhatsApp.

## 2. What has been developed
- **Week 1 (foundation):**
  - Staff sign-in with secure sessions.
  - Facility- and organisation-level data isolation.
  - Mother registration, search and shared-phone safety.
  - Pregnancy records (one active pregnancy per mother).
  - Append-only audit trail and CI.
  - Staging hardening code (not deployed).
- **Week 2 (pregnancy care):**
  - Pregnancy dating (unknown, provisional, doctor-confirmed).
  - ANC plan publishing, appointments, owned follow-up tasks.
  - Report upload with "received ≠ reviewed".
  - Prescriptions, observations, referrals, local contacts.
  - Next-step view, birth plan with print, and a public urgent-help page.
  - Staff-managed family access.
- **Week 3 (messaging):**
  - The full WhatsApp machinery is written: provider adapter, signed webhook, duplicate-proof inbound processing, durable outbox with retries, delivery tracking, opt-out, and a "call instead" fallback.
  - A staff inbox with voice and photo playback, owner and backup, manual linking with an identity check, and replies.
  - Contact preferences.
- **Extra work outside the tracker:**
  - Role capability table, admin console, workload handover, dashboard polish.
  - An uncommitted six-step structured registration (15 Nov).

## 3. What genuinely works today
Run locally, all of the following work against a real database:
- staff sign-in
- registering and finding a mother
- pregnancy records and dating
- care plans (with placeholder content), appointments and tasks
- reports, prescriptions, referrals
- birth plan and urgent help
- inbox and preference screens

Automated tests: **backend 425 passed** and **frontend 67 passed** at HEAD in this audit, with type checks clean and the build OK.

## 4. What is not real yet
| Area | Reality |
|---|---|
| WhatsApp | **Simulated only.** No provider account, credentials, approved templates or real message has ever been sent or received. The tracker states a mock does not pass Week 3. |
| Staging | **Never deployed.** It exists only as a runbook. |
| Clinical content | ANC template and urgent-help wording are **synthetic placeholders**, awaiting the doctor (D05). There is no approved audio (D08). |
| Patient / caregiver access | **Not built.** Switched off pending D07. |
| Browser verification | None recorded for Week 2–3 screens. |
| Insights and Children pages | Show **sample** numbers. |

## 5. Week 1–3 progress
Measured against the 28 Dev A and Dev B tasks in the tracker (124 planned hours):

| Measure | Result | How it was calculated |
|---|---|---|
| Accepted (the tracker's definition) | **0 of 28 tasks (0%)** | Merged + demoed at the Saturday review + peer-reviewed + evidence linked. No review has taken place. |
| Gates passed (SG1, SG2, SG3) | **0 of 3** | No staging run, no reviews, no live messaging |
| Code built (planned-hours weighted) | **≈ 85%** (105.5 of 124 h) | Implemented / not verified / needs-review = full credit; partial or blocked = half credit |
| Verified by executed tests | **≈ 35%** (43 of 124 h) | Hours of tasks rated "Implemented and verified" |

By lane:

| Lane | Built | Verified |
|---|---|---|
| Dev A (62 h) | ≈ 87% | ≈ 45% |
| Dev B (62 h) | ≈ 83% | ≈ 24% |

Dev B's lower verified share reflects the absence of any browser or E2E evidence.

**Can Weeks 1–3 be considered complete? No.** The engineering is largely done and well-tested at the code level. But by the plan's own definition no task or gate is complete: there are no reviews, no staging, no live WhatsApp, and the clinical and management decisions are still open.

## 6. Major gaps
1. **Week 3 code lives only on a personal GitHub fork.** It is not in the team repository; the developer had no push access. The two repositories have diverged.
2. **No live WhatsApp provider.** D06 (provider, budget, numbers) is undecided, so the Week 3 gate cannot pass.
3. **No staging environment.** No acceptance script has been run outside a developer laptop.
4. **Management and clinical decisions pending:**
   - D01–D08 are all still "Open" in the tracker.
   - Several decisions were made by the developer alone and need confirmation: D07, D13, D16.
5. **Status documents and the tracker contradict reality.** The tracker says "Not started" everywhere; the repo docs say Week 3 is "uncommitted".

## 7. Risks
| Risk | Level |
|---|---|
| Security: an organisation admin can grant themselves access to patient records | High |
| Security: the admin audit view can show activity from another organisation | High |
| Configuration: safety checks switch off unless the environment is explicitly set, and the developer's local configuration points at a shared team database (US-hosted) | High |
| Privacy: the local logs show an upload named like a real phone photo. The audit did not open it; someone needs to confirm it is synthetic. | Medium–High |
| Delivery: the WhatsApp adapter has never been tested against Meta, even with a mock. A first live run may surface defects late. | Medium |
| Delivery: about 6,200 lines of uncommitted registration work could be lost. It also contains clinical calculations needing doctor sign-off. | Medium |

## 8. Recommended immediate next steps
1. **Manager:**
   - Pick the canonical repository and give the developer write access.
   - Decide D06 and start Meta business verification now.
   - Decide D03, D07 and D15.
2. **Developer:**
   - Merge the fork into the team repository at one green SHA.
   - Fix the two admin authorization defects and the fail-open configuration.
   - Put the uncommitted registration work on its own branch.
3. **Developer:** deploy synthetic-only staging and run the SG1/SG2 scripts there, with browser checks.
4. **Doctor:**
   - Answer D05 (ANC template, urgent wording) and M023 (templates and audio).
   - Review D16 before it is merged.
5. **Hold a Saturday review** to accept or reject Weeks 1–2, and then Week 3 once a real message has been sent and received.
6. **Do not start Week 4** until the Week 3 gate is accepted.

Details: `TASK_IMPLEMENTATION_MAPPING.md`, `GAPS_AND_BLOCKERS.md`, `NEXT_DEVELOPMENT_RECOMMENDATION.md`.

# Week 4–5 implementation plan: source scope, task map and sequence

**Baseline:** `integration/w1-w3-consolidation` @ `b29c48a`.
**Work branch:** local `w4/sg4-sg5-part1`. Not pushed.

**Decided by the user on 2026-11-21:**
- one local branch;
- the subject-tagged loss pause;
- offline with no new dependency (hand-written service worker + IndexedDB, drafts cleared on sign-out after a warning);
- Week 5 authorised **at risk**.

**Source documents (the tracker wins over the execution plan):**
- `docs/specifications/MatriSathi_Stage_Gate_Task_Tracker_with_FS_and_TS.xlsx` (Tasks M025–M037, Acceptance AT15–AT21 and AT29, Gates SG4/SG5, Functional F021–F034, Technical T014–T017);
- `docs/delivery/CLAUDE_BUILD_PLAN.md` (W4-A1…W5-B4);
- `docs/delivery/PHASE_PLAN.md`.

## 1. Entry conditions (from the tracker)
| Week | Tracker entry criterion | State on 2026-11-21 | Decision |
|---|---|---|---|
| 4 (SG4) | Phase 2 gate accepted, or blocked only on the live provider | SG1–SG3 not accepted | **Started at risk** on the user's explicit instruction |
| 5 (SG5 part 1) | Phase 3 gate (SG4) accepted | SG4 not accepted | **Authorised at risk** by the user (2026-11-21). SG4 stays "ready for review" |

## 2. Acceptance tests (exact tracker wording, abridged)
| AT | Gate | Workflow | Expected |
|---|---|---|---|
| AT15 | SG4 | Record a birth with two children; update one child and leave the other unchanged | Distinct identities and histories; unknown facts allowed; siblings unaffected |
| AT16 | SG4 | Mother and each child discharged on different dates with approved follow-up | Each approval and its instructions independent; no metric automatically clears discharge |
| AT17 | SG4 | Report a loss while incompatible messages are queued; confirm the outcome; one twin affected | Pause applies immediately to unsent incompatible messages; final send rechecks; in-flight limit logged; maternal support and sibling retained |
| AT18 | SG4 | Transfer with open tasks and a receiving owner; record a readmission and the original service dates | Authorized sharing; no silent closure; handover accepted; historical dates/source preserved |
| AT29 | SG4 | Register an existing child without known pregnancy dates or episode; verify guardian authority | No fabricated pregnancy/history; explicit mother/guardian links; unverified guardian cannot view child records |
| AT19 | SG5 | Add an unknown/outside dose; verify; clinician changes the plan; close the maternal episode | No duplicate dose/reminder; raw measurements only; child work continues independently |
| AT20 | SG5 | Assigned worker drafts offline; a newer online plan exists; retry sync; log out | One visit per operation ID; conflict cannot overwrite the clinical plan; visible pending/failed; local data cleared as designed |
| AT21 | SG5 | Review 12 topic packages; publish/withdraw one version; use previously cached public content | Only approved versions newly distributed; text/audio and language match; cache expiry/withdrawal follows documented limits |

## 3. Task → feature → code → tests
| Task | Feature (spec) | Code (this branch) | Tests |
|---|---|---|---|
| W4-A1 / M025 | Child as its own subject; birth event; per-subject events; child without episode (F021, F022, T014) | `app/models/birth.py`; migration `1a2b3c4d5e01` | `test_sg4_birth.py` (AT15, AT29) |
| W4-A2 / M026 | Pause and transfer concurrency design | `docs/decisions/M026-pause-transfer.md` | Concurrency cases in `test_sg4_birth.py` |
| W4-A3 / M027 | Birth, twins, child linking, separate discharge (F021, F023) | `app/api/routers/birth.py` (birth, children, discharge) | AT15, AT16 tests |
| W4-A4 / M028 | Loss pause, transfer, readmission (F026–F028, T015) | `app/services/message_pause.py`, outbox hooks, transfer/readmission endpoints | AT17, AT18 tests |
| W4-B1 | Birth and twin screens, child pages, discharge cards | `components/birth/PostpartumPanel.tsx`, `SubjectCards.tsx`, `pages/ChildView.tsx` | build, vitest helpers |
| W4-B2 | Loss, transfer and readmission screens | `SubjectCards.tsx`, `pages/Transfers.tsx` | build |
| W4-B3 / M029 | Postpartum/newborn follow-up; missed contacts; private concern; family-planning note (F024, F025) | follow-up contacts, concerns, FP notes in `birth.py`; UI cards | F024/F025 tests |
| W4-B4 / M032 | Test cases + `SG4.md` | `tests/test_sg4_birth.py`, `docs/delivery/test-scripts/SG4.md` | — |
| W5-A1 / M033, M036 | Offline draft rules (F033, T016) | `app/api/routers/sync.py`; `sync_operation`, `sync_conflict` | AT20 tests |
| W5-A2 / M033, M034 | Child plan boundaries; guardian and withdrawal controls | `child_plan`, `guardian_link`, `content_version`; `services/guardian_access.py`, `services/content_service.py` | AT19, AT29, AT21 tests |
| W5-A3 / M035 | Infancy workflows, vaccines, measurements (F029–F031) | `app/api/routers/child_care.py` | AT19 tests |
| W5-A4 / M037 | Guardian permissions; content publish/withdraw (F032, F034) | `child_care.py` (guardians), `content.py` | AT21, AT29 tests |
| W5-B1 | Child care screens with no interpretation | `components/child/ChildCarePanel.tsx` | build |
| W5-B2 | Offline drafts in the browser (PWA) | `public/sw.js`, `lib/offline/drafts.ts`, `pages/FieldVisits.tsx`, sign-out cleanup | `drafts.test.ts` |
| W5-B3 | Content and guardian screens | `pages/ContentPage.tsx`, guardian card | build |
| W5-B4 / M040 | Low-end Android device test | **Not done**: needs a device (see remaining gaps) | — |

**Not Claude's tasks (owners named by the tracker):**
- **Week 4:** M030 (team lead: field scenarios); M031 (doctor and paediatric reviewer).
- **Week 5:** M038 (manager: 12 topic packages); M039 (doctor and paediatric reviewer).

## 4. Conflicts between the execution plan and the tracker (the tracker followed)
| Topic | Execution plan | Tracker | Done |
|---|---|---|---|
| Postnatal schedule | "postpartum follow-up tracking" | "using the local approved schedule (placeholder until approved)" | No schedule generated. Staff enter dates from the approved plan; marked "awaits approval" |
| Vaccine plan | "vaccination recording" | "clinician-approved and versioned; due/given/unknown against the approved plan" | Planned doses exist only from a clinician-approved plan version |
| Offline dependency | "use existing approved pattern" | "Add vite-plugin-pwa (needs approval)" | User chose a hand-written service worker (no new dependency) |
| Content audio | "content publishing" | "matching text and audio" | Audio is a reference with a language that must match. There is no media upload store (gap) |

## 5. Sequence followed
| Stage | Content |
|---|---|
| 0 | Inspection and decisions |
| 1 | Week 4 data model and API |
| 2 | Week 4 UI |
| 3 | Week 4 tests: full suite, checkpoint |
| 4 | Week 5 data model and API |
| 5 | Offline sync |
| 6 | Week 5 UI and tests |
| 7 | Full regression and synthetic end-to-end run on a live local API |

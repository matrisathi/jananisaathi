# Change inventory (Weeks 4–5)

- **Branch:** local `w4/sg4-sg5-part1` from `b29c48a`.
- **State:** everything is in the working tree, uncommitted and not pushed.
- **Size:** 22 modified files (+740/−41) plus about 50 new files (about 10,900 lines including tests and docs).
- **Not touched:**
  - no new dependency;
  - no `.env` or data file;
  - no change to the DB-target guard, seed safety, the 422 sanitiser or earlier migrations.

## Backend: new
| File | Purpose |
|---|---|
| `alembic/versions/1a2b3c4d5e01_sg4_birth_children_and_per_subject_.py` | SG4 tables; care_task child subject; outbox subject tag (additive, with grants) |
| `alembic/versions/2b3c4d5e6f02_sg5_child_care_content_sync.py` | SG5 tables; `outbox_message.content_version_id`; `pregnancy_episode.closure_reason` |
| `app/models/birth.py` | Child, birth event and outcomes, discharge, readmission, loss report, message pause, transfer, follow-up contact, private concern, family-planning note |
| `app/models/child_care.py` | Child plan, vaccine dose, measurement, milestone, child referral, guardian link, content version, sync operation and conflict |
| `app/api/routers/birth.py` | SG4 API |
| `app/api/routers/child_care.py` | SG5 child care, guardians, episode close |
| `app/api/routers/content.py` | Content governance and public read |
| `app/api/routers/sync.py` | Offline visit-draft sync and conflicts |
| `app/schemas/birth.py`, `app/schemas/child_care.py` | Request and response shapes |
| `app/services/message_pause.py` | Subject-scoped pause (start, enqueue refusal, send-time check) |
| `app/services/guardian_access.py` | The single guardian access check |
| `app/services/content_service.py` | Published/withdrawn/expired check; cache limit |

## Backend: modified
| File | Change |
|---|---|
| `app/models/care.py` | `CareTask.child_id`; nullable `episode_id`; one-subject check; `MISSED_CONTACT` |
| `app/models/messaging.py` | `MessageSubject`; subject columns and indexes; `content_version_id` |
| `app/models/pregnancy.py` | `closure_reason` |
| `app/models/__init__.py` | Registers the new models |
| `app/domain/permissions.py` | New capabilities and groups (FACILITY_CARE, CONTENT_EDITING) |
| `app/services/messaging/outbox.py` | Subject on enqueue; pause and content checks at send time; child call tasks; paused messages not listed as failures |
| `app/api/routers/care.py`, `app/schemas/care.py` | Task output names the child subject |
| `app/main.py` | Registers four routers |

## Backend: tests
| File | Purpose |
|---|---|
| `tests/test_sg4_birth.py` (new) | 28 tests: AT15–AT18, AT29, F024, F025, FP |
| `tests/test_sg5_child_care.py` (new) | 16 tests: AT19–AT21, AT29 guardian, F031 |
| `tests/e2e/run_e2e_demo.py` (new) | Live end-to-end walkthrough (not collected by pytest) |
| `tests/test_db_grants.py` | Exact grants for the 20 new tables |
| `tests/test_permissions.py` | Updated to the extended role table and asserts the new clinical-only and not-ASHA capabilities. Stricter assertions; none removed |

## Frontend
| File | Purpose |
|---|---|
| `src/api/birth.ts`, `src/api/childCare.ts` (new) | API clients |
| `src/components/birth/{shared,SubjectCards,PostpartumPanel}.tsx` (new) | SG4 cards and tab |
| `src/components/child/ChildCarePanel.tsx` (new) | Plan, vaccines, measurements, milestones, referrals, guardians |
| `src/pages/{ChildView,ChildrenPage,Transfers,FieldVisits,ContentPage}.tsx` (new) | Pages |
| `src/lib/offline/drafts.ts` (+ test, new) | IndexedDB draft store and sync engine |
| `public/sw.js` (new) | App-shell service worker |
| `src/main.tsx` | Service worker registration (production only) |
| `src/App.tsx` | Routes; sign-out deletes this user's drafts after a warning |
| `src/api/client.ts` | `request`/`post`/`put` exported; `CareTask` subject fields |
| `src/lib/nav.ts`, `src/lib/worklist.ts`, `src/pages/Overview.tsx`, `src/pages/PregnancyView.tsx`, `src/components/care/TaskList.tsx` | Navigation, child task grouping and links, new tab |
| `src/locales/en.json` | `sg4.*`, `sg5.*`, nav and task kind |
| Tests | `nav.test.ts` (new pages; children no longer a preview), `worklist.test.ts`, `components/birth/shared.test.ts` |

## Documentation
| File | Purpose |
|---|---|
| `docs/decisions/M026-pause-transfer.md` | W4-A2 design |
| `docs/delivery/test-scripts/SG4.md` | W4-B4 |
| `docs/development/week4-week5/*` | The 12 deliverables |
| `docs/delivery/progress.md`, `docs/delivery/phases.md` | Status updated |

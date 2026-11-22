# Week 4 (SG4: birth and early postpartum): implementation report

- **Branch:** local `w4/sg4-sg5-part1` (from `b29c48a`). Uncommitted and not pushed.
- **Gate status:** SG4 is **READY FOR REVIEW**. It is not accepted; see `WEEK4_REVIEW_CHECKLIST.md`.
- **Built at risk:** SG1–SG3 are not accepted. The user directed this work on 2026-11-21.

## 1. What was built
| Area | Behaviour | Spec |
|---|---|---|
| **Child as its own subject** | `child` = a `person` plus a child record. It has an explicit, optional mother link and an optional pregnancy episode. The facility is set by the server. Missing dates stay NULL with precision UNKNOWN; nothing is invented | W4-A1, F022, T014, AT29 |
| **Birth event** | One current `birth_event` per episode. It records date and precision, an optional time (exact dates only), place, source, baby count and a facility summary. A correction adds a new row and marks the old one superseded | W4-A3, F021 |
| **Twins** | One `birth_outcome` row per baby. Every live birth gets its own person and child record, linked to the mother and the episode. A stillbirth has no child record. Idempotent with `Idempotency-Key`; a second birth on the same episode is 409 | AT15 |
| **Update one child** | `PUT /children/{id}` changes only that child and its person. A version check applies | AT15 |
| **Existing child, incomplete history** | `POST /children`: no episode, mother or date required. Any mother or episode link must belong to the same facility | AT29 |
| **Discharge** | Recorded per subject (`episode_id` XOR `child_id`, enforced by the database), doctor only. It carries instructions and version, summary, outstanding results, teaching acknowledgement, follow-up note and responsible clinician. **There are no metric fields.** Corrections supersede | W4-A3, F023, AT16 |
| **Readmission and special care** | Per subject, clinician only. Earlier birth and discharge records are untouched | F028, AT18 |
| **Reported loss and message pause** | **Report** (any member, including an ASHA) pauses at once: the subject's QUEUED messages become BLOCKED `PAUSED_AFTER_LOSS` under a row lock. In-flight messages are counted.<br>**Enforcement:** new messages about the subject are refused at enqueue, and the pause is re-checked inside the send transaction.<br>**Not paused:** messages about the mother's own care and about the sibling.<br>**Repeats:** a repeated report returns the open one.<br>**Afterwards:** a doctor confirms (or does not confirm) and, separately, lifts the pause. Lifting re-queues nothing.<br>A recorded stillbirth also pauses the pregnancy's messages | W4-A2, W4-A4, F026, T015, AT17 |
| **Message subject** | `outbox_message.subject_kind` (PREGNANCY / MOTHER / CHILD) with `subject_episode_id` / `subject_child_id`. The migration back-fills existing rows. Paused messages are excluded from "message failures" | F026 |
| **Transfer** | **Request:** to a named, active receiving owner at another active facility of the **same organisation**. One pending per subject. The sender keeps everything until acceptance.<br>**Accept** (named owner, or a coordinator/clinician there; locked and idempotent): moves open tasks (NEW becomes ASSIGNED), planned contacts, and the subject's facility. For a mother it also moves open appointments and open referrals. Dates and history are unchanged.<br>**Decline or cancel:** nothing moves | F027, AT18 |
| **Postnatal and newborn follow-up** | `follow_up_contact` per subject: label from the local plan, type, planned date, owner and backup (active and at the facility). Complete, missed (exactly one `MISSED_CONTACT` task, idempotent), cancel with reason, and a reminder with its subject tag. Idempotency-Key on create. No schedule is generated | W4-B3, F024 |
| **Child tasks** | `care_task` may now be about a child (`episode_id` XOR `child_id`). The worklist, Today and Overview show and link the child | T014 |
| **Private concern** | Routed to a named coordinator or clinician (`VIEW_PRIVATE_CONCERNS`). Others see only a hidden count. The audit holds no text or category. No score | F025 |
| **Family-planning note** | Administrative note; doctor, nurse and ANM only | W4-B3 |
| **Capabilities** | See `WEEK4_REVIEW_CHECKLIST.md` S2 | — |

## 2. API (all under `/api/v1`, CSRF on writes)
| Area | Endpoints |
|---|---|
| Birth | `GET/POST /pregnancy-episodes/{id}/birth` · `POST …/birth/correct` |
| Children | `POST /children` · `GET /children?facility_id=&q=` · `GET/PUT /children/{id}` · `GET /pregnancy-episodes/{id}/postpartum` |
| Discharge and readmission | `POST /pregnancy-episodes/{id}/discharges` · `POST /children/{id}/discharges` · `POST /discharges/{id}/correct` · `POST …/readmissions` (both subjects) |
| Loss | `POST …/loss-reports` (both subjects) · `POST /loss-reports/{id}/confirm` · `POST /message-pauses/{id}/lift` |
| Transfer | `GET /transfer-destinations?from_facility_id=` · `POST …/transfers` (both subjects) · `GET /transfers/incoming` · `POST /transfers/{id}/accept\|decline\|cancel` |
| Follow-up contacts | `POST …/follow-up-contacts` (both subjects) · `GET /follow-up-contacts` (my caseload) · `PUT /follow-up-contacts/{id}` · `POST /follow-up-contacts/{id}/complete\|missed\|cancel\|reminders` |
| Concerns | `GET/POST /pregnancy-episodes/{id}/concerns` · `GET /concerns/mine` · `POST /concerns/{id}/close` |
| Family planning | `GET/POST /pregnancy-episodes/{id}/family-planning-notes` |

## 3. Data (migration `1a2b3c4d5e01`, additive)
- **New tables:**
  - `child`, `birth_event`, `birth_outcome`
  - `discharge`, `readmission`
  - `loss_report`, `message_pause`
  - `transfer`
  - `follow_up_contact`, `private_concern`, `family_planning_note`
- **Changed tables:**
  - `care_task`: `child_id` added; `episode_id` nullable; one-subject check.
  - `outbox_message`: subject columns plus back-fill.
  - `task_kind`: `MISSED_CONTACT` added.
- **Grants:** explicit, with no DELETE on history tables.
- **Round trip:** checked on a disposable database (upgrade, downgrade, upgrade, `alembic check`).

## 4. UI
| Screen | What it shows |
|---|---|
| **Birth and after** tab on the pregnancy record | Birth entry for 1–6 babies (placeholder names) and the birth summary with links to each child. Then cards for the mother's discharge, postnatal contacts, loss and pause status (with an in-flight disclosure), transfer, readmission, private concerns, family-planning notes, and closing the record (Week 5) |
| **Child page** `/children/:id` | Child details with edit, siblings, a follow-up tab and a discharge/events tab |
| **Transfers** `/transfers` | Incoming handovers, with accept or decline and a reason |
| **Children** `/children` | Was a sample preview; now the real list, with "add an existing child" |
| **Everywhere** | Loss wording and the postnatal schedule are marked "awaits approval" |

## 5. Acceptance mapping
| AT | Automated evidence | Status |
|---|---|---|
| AT15 | `test_AT15_*` (4 tests), plus idempotency and correction | Passes (synthetic). Paediatric review pending |
| AT16 | `test_AT16_*` (2 tests) and correction | Passes. Doctor/paediatric review pending; approved instructions missing |
| AT17 | `test_AT17_*` (5 tests), confirmation/lift, stillbirth auto-pause | Passes with the **simulated** provider only. Doctor review pending |
| AT18 | `test_AT18_*` (4 tests) | Passes. Facility procedure confirmation pending |
| AT29 | `test_AT29_child_without_episode…` (Week 4); guardian part in Week 5 (`test_AT29_unverified_guardian…`) | Passes. D07 still governs any guardian sign-in |

Test counts and results are in `WEEK4_TEST_EVIDENCE.md`.

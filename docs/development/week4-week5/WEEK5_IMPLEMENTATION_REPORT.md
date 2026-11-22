# Week 5 (SG5 part 1: child care, offline drafts, content): implementation report

- **Branch:** local `w4/sg4-sg5-part1`. Uncommitted and not pushed.
- **Authorisation:** Week 5 was authorised **at risk** by the user on 2026-11-21. SG4 is not accepted.
- **Gate status:** the tracker calls Week 5 "an interim check, not a gate". AT19–AT21 are **READY FOR REVIEW**. The SG5 gate itself is Week 6.

## 1. What was built
| Area | Behaviour | Spec |
|---|---|---|
| **Child plan** | Versioned and approved by a clinician (doctor). A new version supersedes the old one:<br>• planned doses are updated in place;<br>• removed planned doses become CANCELLED;<br>• given, reported and unknown doses are never changed or duplicated.<br>It records the approved schedule reference. **The app proposes no schedule and never picks UIP/IAP** | W5-A2, F029 |
| **Vaccine doses** | Four distinct states:<br>• **PLANNED:** from the approved plan;<br>• **ADMINISTERED:** given here; nurse, ANM or doctor; verified on entry;<br>• **REPORTED:** given outside; source, evidence and provider; UNVERIFIED until verified with documentary evidence;<br>• **UNKNOWN:** no date and no evidence.<br>One live row per child, vaccine and dose (database unique index). A planned row is updated, never duplicated, and a recorded dose cannot be recorded twice (409). Idempotency-Key on create. Mark in error restores the planned row | F029, AT19 |
| **Measurements** | Raw value, unit, date and source (measured here / Anganwadi / outside record / family report). The unit must fit the kind (structural only). **Every response states `interpretation: NONE`; there is no percentile, z-score or label.** Corrections supersede and keep the original | F030, AT19 |
| **Milestones** | Recorded as reported (seen / not yet / unknown); no normal or delayed label | F031 |
| **Child referrals** | Clinician's destination and instruction, follow-up owner, and steps to a closure with a reason. Idempotency-Key | W5-B1 |
| **Continuity** | `POST /pregnancy-episodes/{id}/close` (doctor; reason recorded; **G11 closure states are still open**). Child records, plans, doses, contacts and referrals are unaffected. Open maternal tasks are not closed silently | F031, AT19 |
| **Guardians** | A claimed relationship (UNVERIFIED) grants nothing. Verification needs evidence and a verifier (coordinator or clinician) and expires. Revocation is immediate. `guardian_access()` is the single server check (verified, unexpired, unrevoked, scope); staff call it before sharing (D07 option 3: there is no guardian sign-in). No phone is taken | F032, AT29 |
| **Content** | Text and audio reference per topic, stage and language, with source:<br>• audio language must equal text language;<br>• language review recorded, then clinical approval (doctor);<br>• publish only when APPROVED; a newer publish supersedes the old;<br>• withdraw: queued messages carrying it become BLOCKED `CONTENT_WITHDRAWN`, and the public link returns **410** with `no-store`.<br>Send time re-checks published, unexpired status. Public copies carry `Cache-Control: public, max-age=3600` (the documented limit). The organisation is derived from the caller's facility | F034, T017, AT21 |
| **Offline drafts and sync** | See `OFFLINE_SYNC_DESIGN.md`. Each draft is applied once per operation ID. Authorization is re-checked at sync (assigned only). A stale base version gives a conflict for human review (never an overwrite). Measurements sync with the visit | W5-A1, F033, T016, AT20 |
| **PWA** | Hand-written `public/sw.js`, caching the app shell only. IndexedDB drafts and caseload per user. Auto-send on reconnect; one-draft retry; honest states; delete on sign-out after a warning | W5-B2 |
| **Capability** | `RESOLVE_SYNC_CONFLICT` added to FACILITY_CARE (coordinator, doctor, nurse, ANM) | — |

## 2. API (under `/api/v1`)
| Area | Endpoints |
|---|---|
| Child care | `GET /children/{id}/care` · `POST /children/{id}/plan` · `POST /children/{id}/doses` · `POST /doses/{id}/verify` · `POST /doses/{id}/entered-in-error` · `POST /children/{id}/measurements` · `POST /measurements/{id}/correct` · `POST /children/{id}/milestones` · `POST /children/{id}/referrals` · `POST /child-referrals/{id}/step` |
| Guardians | `GET/POST /children/{id}/guardians` · `POST /guardian-links/{id}/verify\|revoke` · `GET /guardian-links/{id}/check?scope=` |
| Episode | `POST /pregnancy-episodes/{id}/close` |
| Content | `GET/POST /content-versions` (`facility_id`) · `POST /content-versions/{id}/language-review\|approve\|publish\|withdraw` · `GET /public/content/{id}` (no sign-in) |
| Sync | `POST /sync/visit-drafts` · `GET /sync/conflicts?facility_id=` · `POST /sync/conflicts/{id}/resolve` |

## 3. Data (migration `2b3c4d5e6f02`, additive)
- **New tables:**
  - `child_plan`, `vaccine_dose`
  - `child_measurement`, `child_milestone`, `child_referral`
  - `guardian_link`, `content_version`
  - `sync_operation` (append-only ledger), `sync_conflict`
- **New nullable columns:**
  - `outbox_message.content_version_id`
  - `pregnancy_episode.closure_reason`
- **Checks:** grants are explicit and tested. Round trip and `alembic check` pass on a disposable database. Single head is `2b3c4d5e6f02`.

## 4. UI
| Screen | What it shows |
|---|---|
| Child page → **Child care** tab | Plan (approve or change with dose rows), vaccines list (planned/given/reported/unknown with verification), raw measurements table, milestones, child referrals and guardians (add / verify / revoke / "check before sharing") |
| **Field visits** `/field-visits` | Online/offline banner, my assigned visits (cached caseload), draft a visit (with raw measurements for children), drafts with honest states, Send now, Retry and remove, and a conflicts queue for coordinators and clinicians |
| **Content** `/content` | Versions with review, approve, publish and withdraw by role; the cache and withdrawal rule is stated |
| Pregnancy record → Birth and after | **Close the pregnancy record** card (clinician) |
| Sign-out | Warns about unsent drafts, then deletes this user's local drafts |

## 5. Acceptance mapping
| AT | Evidence | Status |
|---|---|---|
| AT19 | `test_AT19_*` (5 tests); E2E steps 12–13 | Passes (synthetic). Paediatric review, approved schedule and M039 pending |
| AT20 | `test_AT20_*` (4) + `drafts.test.ts` (7) + E2E steps 14–16 | Passes for server and client logic. **Low-end Android device test (W5-B4/M040) not run** |
| AT21 | `test_AT21_*` (2) + supersede test | Passes for mechanics. **The 12 topic packages (M038) and their approvals do not exist yet**; no content send path from the UI (see gaps) |
| AT29 (guardian part) | `test_AT29_unverified_guardian…` | Passes. D07 governs any guardian sign-in |

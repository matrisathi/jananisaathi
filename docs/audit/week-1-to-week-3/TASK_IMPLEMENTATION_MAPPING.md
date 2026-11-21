# Task implementation mapping: Weeks 1–3 (Dev A and Dev B)

**Audit date:** 2026-11-20. **Read-only audit.** No source, schema or configuration was changed.
**Expected scope:** `JananiSaathi_Two_Dev_Task_Tracker.xlsx` (sheet *Role Tasks*, rows W1-A1 … W3-B4). The copy audited is the one in the user's Downloads folder, last saved 2026-11-07. Every task's *Status* cell in that workbook still reads **Not started**, and no *Evidence*, *Reviewed by* or *% accepted* cell is filled.
**Evidence:** the repository at `C:\Users\Lenovo\Documents\MCH\jananisaathi`.

## Code states audited

| Label | What it is | Where |
|---|---|---|
| **HEAD** | Commit `2610823` on branch `feat/d05-content-w3-messaging`, the newest commit (8 Nov 2026) | Local, plus fork `personal/main` (`695852b`, merged via fork PR #2) |
| **origin/main** | Team repository `matrisathi/jananisaathi`, `773fb25` (PR #34, 7 Nov). It does **not** contain F004/F015/F037/F038 or any Week 3 code. | GitHub (read with `gh api`, no fetch) |
| **WT** | HEAD plus uncommitted changes (D16 structured registration, 15 Nov) | Local working tree only |

## Status classifications

| Classification | Meaning |
|---|---|
| IMPLEMENTED AND VERIFIED | The code exists, and automated tests for it **were executed in this audit and passed**, or are CI-green at a recorded SHA |
| IMPLEMENTED, NOT VERIFIED | The code exists, but there is no executable or demonstrated evidence for the part that matters (for example a browser check or a live provider) |
| PARTIALLY IMPLEMENTED | Some requirements of the task are missing |
| NOT IMPLEMENTED | Absent |
| BLOCKED / DEPENDENCY PENDING | Cannot be completed until a decision or external prerequisite is met |
| NEEDS REVIEW | A document or proposal exists. Acceptance belongs to the manager, doctor or tech lead. |

**None of the 28 tasks is "Accepted" under the tracker's definition**: merged with green CI, demonstrated at the Saturday review, peer-reviewed by the other developer, and evidence linked. There is no record of any Saturday review, and no peer review by a second developer. `docs/delivery/progress.md` states that "the developer approves and merges every PR".

Test results quoted below come from the audit's own run at HEAD; see `TESTING_AND_VERIFICATION_REPORT.md` §2. Backend: pytest **425 passed**, ruff and mypy clean (WT: 454 passed). Frontend: vitest **67 passed**, `tsc` clean, build OK.

---

## Summary table

| Task | Wk | Owner | Planned h | Status | Confidence |
|---|---|---|---|---|---|
| W1-A1 | 1 | Dev A | 6 | PARTIALLY IMPLEMENTED | High |
| W1-A2 | 1 | Dev A | 4 | IMPLEMENTED AND VERIFIED | High |
| W1-A3 | 1 | Dev A | 5 | NEEDS REVIEW | High |
| W1-A4 | 1 | Dev A | 6 | PARTIALLY IMPLEMENTED (not deployed) | High |
| W1-B1 | 1 | Dev B | 5 | IMPLEMENTED AND VERIFIED | High |
| W1-B2 | 1 | Dev B | 3 | PARTIALLY IMPLEMENTED (not deployed) | High |
| W1-B3 | 1 | Dev B | 6 | PARTIALLY IMPLEMENTED | High |
| W1-B4 | 1 | Dev B | 2 | NEEDS REVIEW (docs now stale) | High |
| W1-B5 | 1 | Dev B | 4 | NEEDS REVIEW | High |
| W1-B6 | 1 | Dev B | 2 | NEEDS REVIEW | Medium |
| W2-A1 | 2 | Dev A | 4 | IMPLEMENTED AND VERIFIED | High |
| W2-A2 | 2 | Dev A | 4 | BLOCKED / DEPENDENCY PENDING (D07) | High |
| W2-A3 | 2 | Dev A | 5 | IMPLEMENTED AND VERIFIED (API); clinical content blocked by D05 | High |
| W2-A4 | 2 | Dev A | 6 | IMPLEMENTED AND VERIFIED | High |
| W2-A5 | 2 | Dev A | 2 | IMPLEMENTED AND VERIFIED (staff-facing) | High |
| W2-B1 | 2 | Dev B | 4 | IMPLEMENTED, NOT VERIFIED | Medium |
| W2-B2 | 2 | Dev B | 4 | IMPLEMENTED, NOT VERIFIED | Medium |
| W2-B3 | 2 | Dev B | 6 | PARTIALLY IMPLEMENTED | High |
| W2-B4 | 2 | Dev B | 5 | IMPLEMENTED AND VERIFIED (automated); manual staging scripts not run | High |
| W2-B5 | 2 | Dev B | 1 | NEEDS REVIEW | High |
| W3-A1 | 3 | Dev A | 7 | IMPLEMENTED, NOT VERIFIED (live); BLOCKED: D06 | High |
| W3-A2 | 3 | Dev A | 3 | IMPLEMENTED AND VERIFIED (simulated media) | High |
| W3-A3 | 3 | Dev A | 6 | IMPLEMENTED, NOT VERIFIED (live); BLOCKED: D06 | High |
| W3-A4 | 3 | Dev A | 4 | IMPLEMENTED AND VERIFIED (simulated webhooks); live not run | High |
| W3-B1 | 3 | Dev B | 8 | IMPLEMENTED, NOT VERIFIED | Medium |
| W3-B2 | 3 | Dev B | 6 | PARTIALLY IMPLEMENTED | High |
| W3-B3 | 3 | Dev B | 5 | IMPLEMENTED AND VERIFIED (automated); handset scripts not run | High |
| W3-B4 | 3 | Dev B | 1 | NEEDS REVIEW | High |

**Cross-cutting fact for all of Week 3:**
- All W3 code is in HEAD and in the personal fork's `main`. It is **not** in the team repository `matrisathi/jananisaathi` (whose `main` ends at PR #34).
- The local API log of 14 Nov (`_localdev/api.log`) shows `relation "inbox_item" does not exist` and `relation "contact_preference" does not exist`. The database used for the local run had **not** been migrated to the W3 schema (`d2b6e8f0a1c3`).

---

## Week 1 (gate SG0 + SG1)

### W1-A1: Protect main, task branches, first green CI run tied to a commit SHA (M002, AT05)
- **Status:** PARTIALLY IMPLEMENTED.
- **Implementation:**
  - Task branches `w1/*` and `w2/*` exist on the team remote, and PRs #1–#34 were merged through them.
  - CI workflow: `.github/workflows/ci.yml`.
  - PR template: `.github/pull_request_template.md`.
  - Branching policy: `docs/delivery/branching.md`.
- **Evidence:**
  - `gh run list` shows green CI runs tied to SHAs on the team repo (for example the PR #34 push on `main`) and on the fork (`42470637018` at `695852b`).
  - `progress.md` lists the run IDs for PRs #1–#27.
- **Verification:**
  - CI runs: green, observed via `gh` in this audit.
  - Branch protection: `gh api …/branches/main/protection` returns **"Branch not protected"** on the fork, and **404** on the team repo. The 404 is consistent with either no protection or no admin rights; the user's account had no push access (403, per `progress.md`).
- **Missing:**
  - Branch protection is not evidenced on either remote.
  - There is no independent approver. D03 and D15 are still open, so every PR was self-approved.
  - Week 3 work bypassed the team repo entirely: it went through a fork PR.
- **Dependencies:** D03 (merge approver), D15 (review rule), and write/admin access to the team repo.
- **Confidence:** High.

### W1-A2: Fix backend CI findings (pytest, ruff, mypy)
- **Status:** IMPLEMENTED AND VERIFIED.
- **Implementation:**
  - The CI backend job (`ci.yml`) runs migrations, `ruff check`, `mypy app` and `pytest`.
  - Lint and type configuration are in `apps/api/pyproject.toml`.
- **Evidence:** green backend jobs on PRs #1–#34 (team) and #2 (fork).
- **Verification:**
  - This audit, at HEAD: **ruff clean**, **mypy clean (72 files)** and **pytest 425 passed**.
  - Green in CI at `695852b`.
- **Missing:** nothing for the task as written.
- **Dependencies:** none.
- **Confidence:** High.

### W1-A3: Review identity, auth, tenant and audit design; write the D04 proposal (M003)
- **Status:** NEEDS REVIEW.
- **Implementation:** `docs/decisions/D04-auth-runtime.md`, marked "Status: Proposed", with seven findings F1–F7.
- **Code check of the findings:**

  | Finding | State | Location |
  |---|---|---|
  | F1 (CSRF on login/refresh) | Fixed | `apps/api/app/api/routers/auth.py` |
  | F2 (throttle is per-username only, so a lockout DoS is possible) | Open | |
  | F3 (`Idempotency-Key` optional) | Open | |
  | F4 (no test for the reuse-detected audit row) | Open | |
  | F5 (stale comment) | Open | `app/models/audit.py:20` |
  | F6 (access JWT valid 15 min after logout) | Open / accepted | |
  | F7 (CORS methods) | Fixed for PUT | |

- **Verification:** the document exists. **No tech-lead or manager approval is recorded.**
- **Missing:** a D04 decision and the resolution of F2–F6.
- **Dependencies:** manager / tech lead (D04).
- **Confidence:** High.

### W1-A4: Deploy synthetic-only backend staging on Render + Supabase
- **Status:** PARTIALLY IMPLEMENTED. The hardening is done; the deployment was **never made**.
- **Implementation:**
  - `apps/api/app/core/startup_checks.py` refuses to start outside development when it finds:
    - the default or a short JWT secret
    - migrator credentials in the API process
    - `COOKIE_SECURE=false`
    - a non-Supabase file store
    - incomplete messaging secrets
  - Seed and migration password guards.
  - `/health` returns an environment label.
  - Runbook: `docs/delivery/staging.md`.
- **Evidence:** `apps/api/tests/test_staging_safety.py` (17 tests, passing).
- **Verification:**
  - There is no Render or Vercel URL anywhere in the repo.
  - `gh api …/deployments` returns 0 on both remotes.
  - `docs/delivery/evidence/SG1/report.md` says "Staging: Not run: staging not deployed".
  - The `staging.md` §6 verification table is unfilled.
- **Missing:**
  - Separate staging Supabase project, Render service, private storage bucket, and the recorded §6 checks.
  - The safety checks are **skipped whenever `ENV` is unset or `development`**. This is the default (`config.py`).
- **Dependencies:** a developer with hosting accounts; D09 for any real data (staging is synthetic only).
- **Confidence:** High.

### W1-B1: Commit staged SG1 work as reviewed PRs; fix web CI findings (typecheck, vitest, build)
- **Status:** IMPLEMENTED AND VERIFIED.
- **Implementation:** the SG1 work is merged through PRs #1–#14. The CI frontend job runs `npm ci`, typecheck, `vitest run` and build.
- **Evidence:** green frontend jobs in CI.
- **Verification:** this audit at HEAD: `tsc --noEmit` clean, **vitest 67 passed (12 files)**, `vite build` OK.
- **Missing:** "Reviewed" PRs were self-reviewed only (see W1-A1).
- **Dependencies:** D15.
- **Confidence:** High.

### W1-B2: Deploy the frontend to Vercel, labelled staging everywhere
- **Status:** PARTIALLY IMPLEMENTED. Not deployed.
- **Implementation:**
  - `apps/web/vercel.json` contains an SPA rewrite and security headers.
  - `apps/web/src/components/EnvBanner.tsx` and `apps/web/src/lib/env.ts` (banner on every non-production build, including Login and `/urgent-help`).
  - `VITE_ENV_LABEL` is documented in `apps/web/.env.example`.
- **Evidence:** `apps/web/src/lib/env.test.ts` (3 tests, pass).
- **Verification:** no deployment exists.
- **Missing:**
  - The Vercel deployment.
  - "Labelled staging everywhere" is incomplete: the banner is `print:hidden`, so the printed birth plan has no staging mark, and the `<title>` is fixed.
- **Dependencies:** W1-A4 (API URL, CORS).
- **Confidence:** High.

### W1-B3: Run AT01–AT05 on staging; assemble the SG1 evidence pack
- **Status:** PARTIALLY IMPLEMENTED. `progress.md` itself says "In progress".
- **Implementation:**
  - `docs/delivery/evidence/SG1/report.md`
  - `docs/delivery/evidence/SG1/local-run-48f6e0e.txt`
  - One screenshot at 1280 px.
- **Evidence:** AT01–AT04, P01 and P03 pass in automated tests (`test_auth.py`, `test_access_isolation.py`, `test_shared_phone.py`, `test_audit.py`, and others), green in CI.
- **Verification:** local and CI only. **AT05 on staging was not run**, and the 360 px screenshots are missing.
- **Missing:** staging runs of AT01–AT05, and manager acceptance of the pack. Tracker feedback row F01 is only the template's example row.
- **Dependencies:** W1-A4 and W1-B2.
- **Confidence:** High.

### W1-B4: Refresh `docs/status.md`
- **Status:** NEEDS REVIEW. The document was refreshed on 7 Nov but is **stale now**.
- **Implementation:** `docs/status.md`, `docs/delivery/progress.md`, `docs/delivery/phases.md`.
- **Verification:** the documents conflict with the code:
  - `status.md` still lists "No … ApprovedContent or MessagingEvent tables" and "WhatsApp/BSP vendor: not chosen".
  - `progress.md` says the W3 work is "uncommitted", but it was committed (`2610823`) and merged on the fork.
  - `phases.md` shows Phase 2 "Not started".
- **Missing:** an update reflecting the W3 code, the fork divergence and the D16 work.
- **Dependencies:** none.
- **Confidence:** High.

### W1-B5: Draft the WhatsApp provider comparison for the manager (M007, D06)
- **Status:** NEEDS REVIEW.
- **Implementation:** `docs/decisions/D06-whatsapp-provider.md`, "Status: Proposed". It recommends Meta Cloud API direct, with Gupshup as fallback.
- **Verification:** the document exists. **No manager decision is recorded.**
- **Missing:** the D06 decision, business verification, test numbers and budget.
- **Dependencies:** manager.
- **Confidence:** High.

### W1-B6: Send the intake-field review packet to the doctor (M008)
- **Status:** NEEDS REVIEW.
- **Implementation:** `docs/review/M008-intake-and-roles.md`.
- **Verification:** the packet exists. There is **no evidence it was sent** and no doctor response recorded. The tracker's W1-W4 doctor row is "Not started".
- **Missing:** the doctor's answers. `progress.md` says the role table "keeps today's rules until the doctor answers M008 Q9–12".
- **Dependencies:** doctor.
- **Confidence:** Medium. Sending may have happened outside the repo.

---

## Week 2 (gate SG2)

### W2-A1: Plan and task state model, private file storage (M009)
- **Status:** IMPLEMENTED AND VERIFIED.
- **Implementation:**
  - Models: `apps/api/app/models/care.py` (care_plan_template, care_plan, appointment, care_task, investigation) and `app/models/files.py`.
  - Transition rules and doctor-only clinical moves: `app/domain/transitions.py`.
  - Private file storage: `app/services/file_store.py`, with local and Supabase backends, content sniffing and a 10 MB cap.
  - File endpoints: `app/api/routers/files.py` (`POST /api/v1/files`, `GET /api/v1/files/{id}` with a facility check, `no-store`).
  - Migrations `d5e7a2b9c104` and `e6f1b3c8d205`.
- **Tests:** `test_transitions.py` (11), `test_care_records.py` (9), `test_file_store.py` (9), `test_files_api.py` (9). All pass.
- **Missing:**
  - The Supabase bucket has never been exercised outside `httpx.MockTransport`.
  - Any facility member, including an ASHA, can download any scanned report at their facility: there is no role check on `GET /files/{id}`.
- **Dependencies:** none (staging bucket: W1-A4).
- **Confidence:** High.

### W2-A2: Patient and caregiver access mechanism; propose D07 (M010)
- **Status:** BLOCKED / DEPENDENCY PENDING (D07).
- **Implementation:**
  - Decision document: `docs/decisions/D07-patient-access.md`. Option 3 was "chosen by the developer" on 8 Nov and is awaiting the manager.
  - Model: `app/models/caregiver.py` (`caregiver_grant`).
  - Access check: `app/services/caregiver_access.py`. It is hard-off through `PATIENT_ACCESS_ENABLED=false`.
  - Staff-managed grants: `app/api/routers/caregivers.py`:
    - `GET` and `POST /people/{id}/caregiver-grants`
    - `POST /caregiver-grants/{id}/revoke`
  - Migrations `c3a91f7b2d04` and `b9d0e2a7c3f1`.
- **Tests:** `test_caregiver_access.py` (10), `test_caregiver_grants_api.py` (4), `test_db_grants.py`. All pass.
- **Missing:**
  - **No patient or caregiver authentication and no patient-facing endpoint.** `caregiver_access_allowed` is not called by any route.
  - AT28 and P04 are recorded "Blocked: D07".
- **Dependencies:** D07 (manager + tech lead).
- **Confidence:** High.

### W2-A3: API for dating, ANC plan, appointments, owned tasks, F005–F008 (M011)
- **Status:** IMPLEMENTED AND VERIFIED at API level. The clinical template content is blocked by D05.
- **Implementation:** `app/api/routers/care.py`:
  - Dating: `/pregnancy-episodes/{id}/dating`, plus `confirm` and `correct`, which are doctor-only and audited.
  - Plans: `/care-plan-templates` and `/pregnancy-episodes/{id}/care-plan` (publish from an approved template, doctor-only).
  - Appointments: `/appointments/{id}/transition` and `/reschedule`.
  - Tasks: `/tasks` and `/tasks/{id}/assign|attempt|close`.
  - A missed visit creates exactly one owned follow-up.
- **Tests:** `test_care_api.py` (18) and `test_sg2_acceptance.py::test_AT06_*` / `test_AT07_*`. All pass.
- **Missing:**
  - Only a **synthetic placeholder template** exists (`app/scripts/seed_placeholder_template.py`).
  - Week-timed items are skipped until the D05 week rule exists (`test_week_timed_items_wait_for_an_approved_rule`).
  - The tracker's SG2 pass condition needs a "clinician-approved ANC plan", which does not exist.
- **Dependencies:** D05 (doctor).
- **Confidence:** High.

### W2-A4: API for reports, prescriptions, observations, referrals, contacts, F009–F012, F044 (M012)
- **Status:** IMPLEMENTED AND VERIFIED.
- **Implementation:** `app/api/routers/records.py`:
  - Investigations: RECEIVED ≠ REVIEWED, with doctor-only review and the DB constraint `ck_investigation_review_attributed`.
  - Prescriptions: the original is kept; a reminder follows only after the doctor confirms.
  - Observations: stored as text, with correction history.
  - Referrals: SENT → … → FOLLOW_UP_COMPLETED / CLOSED with a reason.
  - Local contacts: with verifier and stale flag.
  - Migration `f7a2c4d9e306`.
- **Tests:** `test_records_api.py` (12) and `test_sg2_acceptance.py::test_AT08_*` / `test_AT09_*`. All pass.
- **Missing:** no role restriction on reading investigations, observations or files, beyond facility membership.
- **Dependencies:** D05 (observation list and units).
- **Confidence:** High.

### W2-A5: API support for next-action view, birth plan, caregiver access (M013)
- **Status:** IMPLEMENTED AND VERIFIED for the staff-facing scope.
- **Implementation:**
  - `app/api/routers/next_step.py`:
    - `GET /pregnancy-episodes/{id}/next-action`
    - `POST /appointments/{id}/family-report`
    - Birth plan: `GET`, `PUT`, `verify` and `family-report`
  - `app/api/routers/public.py`: `GET /public/urgent-help/{facility_id}`, with no auth and verified numbers only.
  - Migration `a8b3d5e1f407`.
- **Tests:** `test_next_step_api.py` (11), `test_public_urgent_help.py` (2), and `test_AT10_*`. All pass.
- **Missing:**
  - The "caregiver access" part is not reachable by caregivers (D07).
  - Preparation text is a placeholder.
  - The urgent-help wording waits for D05.
- **Dependencies:** D05, D07.
- **Confidence:** High.

### W2-B1: Screens for dating, ANC plan, appointment calendar, task list (M011)
- **Status:** IMPLEMENTED, NOT VERIFIED.
- **Implementation:**
  - Components in `apps/web/src/components/care/`: `DatingCard.tsx`, `CarePlanPanel.tsx`, `AppointmentList.tsx`, `TaskList.tsx`, `EpisodeTasks.tsx`.
  - Pages: `apps/web/src/pages/Today.tsx`, `Overview.tsx`.
  - All use the real API.
- **Tests:** `apps/web/src/lib/care.test.ts` (7) and `worklist.test.ts` (7). These are logic-only tests. **There are no component, browser or E2E tests.**
- **Verification:**
  - `progress.md` lists the "360 px browser check" as pending.
  - **The appointment "calendar" is a dated list**, not a calendar grid. A reviewer should confirm this meets the requirement.
- **Missing:** browser evidence, and a calendar view if one is required.
- **Dependencies:** none.
- **Confidence:** Medium.

### W2-B2: Screens for report upload with visible pending review, prescriptions, referrals, contacts (M012)
- **Status:** IMPLEMENTED, NOT VERIFIED.
- **Implementation:**
  - `apps/web/src/components/records/`: `ReportsPanel.tsx` (amber "Pending review" while RECEIVED), `PrescriptionsPanel.tsx`, `ObservationsPanel.tsx`, `ReferralsPanel.tsx`, `FilePicker.tsx`.
  - `apps/web/src/pages/LocalContacts.tsx`.
- **Tests:** `lib/records.test.ts` (5).
- **Verification:** the author reports an E2E walk-through on a running API. **No recorded artifact exists**, such as screenshots or a script with Actual results.
- **Missing:** browser evidence at 360 px and 1280 px.
- **Dependencies:** none.
- **Confidence:** Medium.

### W2-B3: Next-action view, birth plan, public urgent help, caregiver access, F006, F013–F015 (M013)
- **Status:** PARTIALLY IMPLEMENTED.
- **Implementation:**
  - `apps/web/src/pages/NextStep.tsx`. It is staff-assisted, not patient-facing.
  - `components/care/BirthPlanPanel.tsx` and `pages/BirthPlanPrint.tsx`.
  - `pages/UrgentHelp.tsx`: a public route that never requests geolocation (no `geolocation` anywhere in `apps/web/src`).
  - `components/care/FamilyAccessPanel.tsx`: **staff-side** grant and revoke only.
- **Tests:** `lib/urgent.test.ts` (2), plus the backend tests above.
- **Missing:**
  - **There is no caregiver- or patient-facing screen or sign-in** (D07).
  - Urgent-help wording is "pending" until D05 is loaded.
  - The audio slot on My next step is empty until D08.
  - The signed-out, Slow-3G browser check has not been run.
- **Dependencies:** D05, D07, D08.
- **Confidence:** High.

### W2-B4: Synthetic test cases for AT01–AT10 and AT28 (M016)
- **Status:** IMPLEMENTED AND VERIFIED for the automated part.
- **Implementation:**
  - `apps/api/tests/factories.py` (named synthetic scenarios).
  - `apps/api/tests/test_sg2_acceptance.py` (6 tests: AT06–AT10, plus AT28 at model level).
  - `docs/delivery/test-scripts/SG2.md` (manual scripts with an Actual column).
- **Verification:**
  - All automated tests pass.
  - **The manual SG2 scripts were never run.** The Actual columns are empty, because there is no staging.
  - AT28 is recorded Blocked (D07).
- **Missing:** a staging execution of SG2.md.
- **Dependencies:** W1-A4 and D07.
- **Confidence:** High.

### W2-B5: Doctor packet for the ANC template and urgent wording
- **Status:** NEEDS REVIEW.
- **Implementation:**
  - `docs/review/D05-anc-template-urgent-wording.md`. It was modified in the working tree (uncommitted, +5 lines, D16-related).
  - The approval-ingestion path: `apps/api/app/scripts/load_approved_content.py`, `docs/review/D05-approved-content.example.json`, and `tests/test_approved_content.py` (6, pass).
- **Verification:** **D05 is not approved.** `progress.md` says: "The approval itself is still with the doctor".
- **Missing:** the doctor's signed answers, and the content loaded through the migrator.
- **Dependencies:** doctor (D05 / M015).
- **Confidence:** High.

---

## Week 3 (gate SG3)

The SG3 pass condition in the tracker says that **AT11–AT14 must pass on consenting staff numbers, and "A mock connector does not pass."** The audit found:
- No provider credentials are configured. The local `.env` has no `MESSAGING_PROVIDER`, so the default is `disabled`.
- No messaging channel exists outside tests.
- There is no evidence of any message sent or received through Meta.
- `docs/delivery/test-scripts/SG3.md` has empty Actual columns.

The only "live-like" activity is `_localdev/demo/simulate_whatsapp.py`. It is outside the repo, and it posts a locally signed fake webhook to `localhost`.

### W3-A1: Provider adapter, signed webhook, durable outbox (M017)
- **Status:** IMPLEMENTED, NOT VERIFIED against the live provider. **BLOCKED: D06.**
- **Implementation:**
  - Adapter: `apps/api/app/services/messaging/provider.py` (`MetaCloudProvider`, with transient / permanent / unknown-outcome error classes).
  - Webhook: `app/api/routers/webhooks.py`:
    - `GET /api/v1/webhooks/whatsapp` (verify token).
    - `POST` with `X-Hub-Signature-256` HMAC, which returns 401 if unsigned and 503 when messaging is disabled.
  - Outbox: `app/services/messaging/outbox.py` (same-transaction enqueue, `FOR UPDATE SKIP LOCKED` and a lease, SENDING→UNKNOWN on worker death, bounded backoff).
  - Worker: `app/scripts/messaging_worker.py`.
  - Migration: `d2b6e8f0a1c3`.
- **Tests:** these run against a **fake provider** (`tests/messaging_helpers.py`), and all pass:
  - `test_messaging_outbox.py`: `test_two_workers_never_send_the_same_message_twice`, `test_a_worker_that_stops_mid_send_leaves_unknown_not_a_resend`, `test_transient_errors_retry_with_backoff_then_fail_with_a_call_task`
  - `test_messaging_inbox.py`: `test_unsigned_or_wrongly_signed_webhooks_are_rejected_and_store_nothing`
- **Missing:**
  - **`MetaCloudProvider` itself has zero tests**, not even with `httpx.MockTransport`. Its HTTP requests, error mapping and media download have never been exercised.
  - No live send.
  - The W3 code is not in the team repo.
  - Not deployed.
- **Dependencies:** D06 (provider, budget, test numbers), Meta business verification, W1-A4 staging.
- **Confidence:** High.

### W3-A2: Media privacy and inbox access rules (M018)
- **Status:** IMPLEMENTED AND VERIFIED with simulated media.
- **Implementation:**
  - `app/services/messaging/inbound.py::fetch_pending_media`: the worker downloads media into private storage. The provider URL is used once and never stored. Media is checked by content sniffing (`util.py`) with a 10 MB cap.
  - `app/api/routers/inbox.py`:
    - `GET /inbox/{id}/media` is authenticated and audited, and returns `Cache-Control: no-store`.
    - Unlinked items are visible only with `TRIAGE_UNLINKED_INBOX` (coordinator).
    - Linked items are visible to the whole facility.
- **Tests:** these pass:
  - `test_voice_notes_are_stored_privately_and_served_only_to_those_who_may_see_them`
  - `test_unlinked_messages_are_visible_only_to_coordinators`
  - `test_unsupported_or_oversized_files_are_not_kept`
- **Missing:**
  - Real Meta media has not been tested.
  - Any facility member who can see an item can close or reassign it: there is no capability check on `assign` or `close`.
  - `download_media` reads the whole body before its size check when `file_size` is absent.
- **Dependencies:** D06.
- **Confidence:** High.

### W3-A3: Outbound templates with delivery callbacks; 4 delivery states kept distinct (M019)
- **Status:** IMPLEMENTED, NOT VERIFIED (live). **BLOCKED: D06.**
- **Implementation:**
  - Outbox states: QUEUED / SENDING / SUBMITTED / DELIVERED / READ / FAILED / UNKNOWN / BLOCKED.
  - `outbox.apply_status` only moves forward, and "failed" always wins.
  - Send-time checks in `check_at_send_time`: consent, opt-out, number usable, channel active, template approved, 24 h window for free text, appointment unchanged, and safe hours.
  - Routes: `app/api/routers/messaging.py`:
    - `POST /appointments/{id}/reminders`
    - `/messages/{id}/resolve` and `/messages/{id}/call-instead`
    - `/facilities/{id}/message-failures`
    - `/message-templates`
- **Tests:** these pass:
  - `test_delivery_callbacks_only_move_forward_and_failed_wins`
  - `test_status_callbacks_update_the_message_once`
  - `test_a_provider_timeout_is_unknown_never_delivered_and_never_resent`
  - `test_placeholder_templates_are_not_sendable_unless_allowed_for_staff_tests`
- **Missing:**
  - Real delivery callbacks have never been received.
  - **No approved templates exist.** Only the placeholders from `setup_messaging_sandbox.py` do, and the M023 packet is unanswered.
  - Design risk: a status callback that arrives before the worker commits `provider_message_id` is recorded as processed and then dropped (`inbound.handle_webhook` → `apply_status` returns `None`). The message stays SUBMITTED.
- **Dependencies:** D06, M023 (doctor), Meta template approval.
- **Confidence:** High.

### W3-A4: Inbound text, voice and photo become inbox items; one event makes one item (M020 API)
- **Status:** IMPLEMENTED AND VERIFIED with simulated webhooks. The live provider has not been run.
- **Implementation:**
  - `inbound.handle_webhook` and `_handle_message`:
    - `inbound_event` uses `ON CONFLICT DO NOTHING`.
    - Items are never auto-linked. A single-facility number match only routes the item; it does not link it.
    - STOP / UNSUBSCRIBE opts out everyone on the number.
- **Tests:** these pass:
  - `test_AT13_the_same_webhook_twice_makes_one_unlinked_item`
  - `test_concurrent_deliveries_of_one_event_still_make_one_item`
  - `test_stop_opts_out_everyone_on_that_number_at_once`
  - `test_other_message_types_are_recorded_as_not_accepted`
- **Missing:** a real provider payload. Events for unknown channels are dropped with only a count.
- **Dependencies:** D06.
- **Confidence:** High.

### W3-B1: Staff inbox for text, voice and photo, with owner, backup and manual linking (M020)
- **Status:** IMPLEMENTED, NOT VERIFIED.
- **Implementation:**
  - `apps/web/src/pages/Inbox.tsx`: views open / unlinked / mine / overdue / closed, plus a failed-message card.
  - `apps/web/src/pages/InboxItem.tsx`:
    - `<audio controls>` via an authenticated blob URL, and `<img>` for photos.
    - Owner and backup assignment.
    - Link to a person with a mandatory identity check.
    - Reply (free text inside 24 h, otherwise a template).
    - Close with an outcome.
  - Shell badge in `components/AppShell.tsx`.
- **Tests:** `lib/outbox.test.ts` (7, logic only). There are no UI tests.
- **Verification:** `progress.md` says "Not yet checked in a browser". No real inbound message has ever reached it. Locally, the inbox tables were missing on 14 Nov (see the API log).
- **Missing:** a browser verification, and a live message.
- **Dependencies:** W3-A1 (live), D06.
- **Confidence:** Medium.

### W3-B2: Audio playback, contact preferences, opt-out and phone fallback (M021)
- **Status:** PARTIALLY IMPLEMENTED.
- **Implementation:**
  - `apps/web/src/components/messaging/ContactPreferencesPanel.tsx`:
    - Consent with who and when.
    - Language, safe hours, detail level, prefers-call.
    - Opt-out with its source (STOP vs staff).
    - Message history.
  - `components/care/AppointmentList.tsx`: Send reminder and Call instead.
  - `components/messaging/MessageFailures.tsx`: Call instead / Resolve.
  - Inbound voice-note playback is in `InboxItem.tsx`.
- **Tests:** `test_her_preferences_change_what_is_sent`, `test_preferences_require_both_safe_hours_and_record_who_consented`, `test_AT14_opt_out_between_queueing_and_sending_blocks_the_send`. All pass.
- **Missing:**
  - **There is no approved outbound audio.** The audio slot shows "not yet approved" until D08, and AT14 requires playing approved audio.
  - The failure "Call instead" queue appears only on the Inbox page.
  - No browser check.
- **Dependencies:** D08 (narrator), M023 (doctor).
- **Confidence:** High.

### W3-B3: Test cases for duplicate webhook, failed send, opt-out, shared phone, bad file (M024)
- **Status:** IMPLEMENTED AND VERIFIED for the automated part. The handset scripts have not been run.
- **Implementation:**
  - `apps/api/tests/test_messaging_inbox.py` (18), `test_messaging_outbox.py` (17), `test_messaging_config.py` (4).
  - Manual script: `docs/delivery/test-scripts/SG3.md`.
- **Verification:**
  - All 39 automated messaging tests pass in this audit.
  - The SG3.md Actual columns are empty.
  - P06 and P07 have not been run.
- **Missing:** an execution on consenting staff handsets.
- **Dependencies:** D06, staging.
- **Confidence:** High.

### W3-B4: Doctor packet for the first audio batch and templates
- **Status:** NEEDS REVIEW.
- **Implementation:** `docs/review/M023-templates-audio.md`.
- **Verification:** there is no evidence it was sent or answered.
- **Missing:** the doctor's review (M023), the narrator (D08), and the audio files themselves. **No audio content exists in the repo.**
- **Dependencies:** doctor, D08.
- **Confidence:** High.

---

## Work found in the repository that is not a Week 1–3 tracker task

| Item | State | Notes |
|---|---|---|
| W1-A5 Episode model (one active per mother, D13) | IMPLEMENTED AND VERIFIED | `test_episode_model.py` (10). D13 was decided by the developer only. |
| W1-A6 Revoke app-role access to `alembic_version` | IMPLEMENTED AND VERIFIED | Migration `b2f8c41d9e02` |
| W1-B7 UI foundation and app shell | IMPLEMENTED, NOT VERIFIED (visual) | `apps/web/src/components/ui/*`, `AppShell.tsx` |
| W1-B8 D13–D15 proposals | NEEDS REVIEW | `docs/decisions/D13…D15` |
| X-F004 / F015 / F037 / F038 (role capabilities, ANM, admin console, family access, org audit view, workload/handover) | IMPLEMENTED AND VERIFIED (automated). **Only on the fork.** | `domain/permissions.py`, `routers/admin.py`, `routers/work.py`. Two security defects are in `GAPS_AND_BLOCKERS.md` (admin self-grant, cross-org audit view). |
| X-D05 Approved-content loader | IMPLEMENTED AND VERIFIED (mechanism only) | `scripts/load_approved_content.py` |
| PRs #29–#34 UI polish, Overview, Insights, seed users | Merged to the team `main` | `pages/preview/Insights.tsx` and `Children.tsx` show **sample data** (`src/demo/sample.ts`) |
| D16 structured registration (15 Nov) | **UNCOMMITTED**. Backend has tests; **no UI page wired**. | See `FEATURE_INVENTORY.md` §C. Introduces EDD calculation and "risk status" values, which need doctor sign-off. |

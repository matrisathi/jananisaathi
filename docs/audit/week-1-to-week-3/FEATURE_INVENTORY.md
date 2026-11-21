# Feature inventory (as of 2026-11-20)

**Scope:** what the application actually does at HEAD `2610823` (`feat/d05-content-w3-messaging`, mirrored on the fork's `main`). Items present **only** in the uncommitted working tree are marked **[WT]**. Items absent from the team repository `matrisathi/jananisaathi` `main` are marked **[fork only]**.

**Status key:** IMPLEMENTED AND VERIFIED (IV) · IMPLEMENTED, NOT VERIFIED (INV) · PARTIALLY IMPLEMENTED (PART) · NOT IMPLEMENTED (NI) · BLOCKED · NEEDS REVIEW (NR).
**Mode key:**
- **Real**: works against the real database and API.
- **Simulated**: exercised only with fakes or signed test webhooks.
- **Placeholder**: synthetic or sample content.
- **Absent**: not built.

"Verified" means automated tests that this audit executed and saw pass. No item has been verified in a browser by this audit, or on staging, because staging does not exist.

---

## A. Foundation

| Feature | Status | Mode | Evidence |
|---|---|---|---|
| Monorepo: FastAPI API plus React/Vite web | IV | Real | `apps/api`, `apps/web` |
| CI (backend: migrations, ruff, mypy, pytest; web: typecheck, vitest, build) | IV | Real | `.github/workflows/ci.yml`. Green runs on both remotes. |
| Branch protection on `main` | NI / unverifiable | — | Fork: "Branch not protected". Team repo: 404 (no admin visibility). |
| Task branches and PR template | IV | Real | `w1/*`, `w2/*` branches; `.github/pull_request_template.md` |
| Local setup docs | NR | — | `README.md`, `docs/baseline/LOCAL_SETUP.md`, `infra/docker-compose.yml` (Postgres 16) |
| Migrations (Alembic, 15 revisions at HEAD; plus 1 [WT]) | IV | Real | `apps/api/alembic/versions/`. Upgrade to head succeeds on a fresh DB in this audit. Downgrade-to-base result: see the testing report. |
| Two DB roles: migrator, and a restricted app role with explicit grants | IV | Real | `0002_app_role_grants.py`, `b9d0e2a7c3f1`; `test_db_grants.py`, `test_staging_safety.py` |
| Environment configuration (`pydantic-settings`, `.env`) | IV | Real | `apps/api/app/core/config.py`, `apps/api/.env.example`, `apps/web/.env.example` |
| Startup safety refusals outside development | IV (but fail-open by default) | Real | `app/core/startup_checks.py`. Skipped entirely when `ENV` is `development`, which is the default. |
| Staging deployment (Render + Supabase + Vercel) | NI | Absent | Runbook only: `docs/delivery/staging.md`. No URLs, no deployments. |
| STAGING banner | IV | Real | `components/EnvBanner.tsx`, `lib/env.ts` (hidden on print) |
| Documentation of status | NR (stale) | — | `docs/status.md`, `docs/delivery/progress.md`, `phases.md`. These contradict the code for Week 3. |

## B. Authentication and authorization

| Feature | Status | Mode | Evidence |
|---|---|---|---|
| Staff login / logout (username and password, Argon2) | IV | Real | `routers/auth.py`, `core/security.py`; `test_auth.py` (12) |
| httpOnly cookie sessions, access JWT with 15-min TTL | IV | Real | `auth.py` cookie helpers, `config.py` |
| Refresh rotation with reuse detection (revokes all sessions) | IV | Real | `auth.py`; `test_auth.py`. The reuse audit row is untested (D04 F4). |
| Web silent refresh (single-flight, Web Locks across tabs) | IV (logic) | Real | `apps/web/src/api/client.ts`; `client.test.ts` |
| CSRF custom header on mutations, login and refresh | IV | Real | `core/deps.py::require_csrf_header`; `test_staging_safety.py` |
| Login throttling | PART | Real | Per username only, so a known username can be locked out (D04 F2). No per-IP limit. |
| Facility-level access on every record route | IV | Real | `core/deps.py::require_facility_membership`; `test_access_isolation.py`, `test_care_api.py::test_other_facility_sees_and_changes_nothing` |
| Organization isolation | IV for records; **defect in the admin audit view** | Real | `test_org_admin.py`. `routers/admin.py::organization_audit` selects audit events by actor, not by organization. |
| Staff roles DOCTOR, NURSE, ANM, COORDINATOR, ASHA, with capability table | IV | Real **[fork only]** | `app/domain/permissions.py`; `test_permissions.py` |
| Org-admin console (facilities, staff, memberships, audit view) | IV (API), INV (UI) | Real **[fork only]** | `routers/admin.py`, `pages/admin/Admin.tsx`; `test_org_admin_console.py` (9) |
| Org admin cannot grant themselves record access | **Defect** | — | `admin.py::grant_membership` accepts any `staff_user_id`, including the caller's own. |
| Patient / caregiver sign-in | NI / BLOCKED (D07) | Absent | `PATIENT_ACCESS_ENABLED=false`. No patient routes. |
| Staff-managed caregiver grants (scope, consent, revoke) | IV | Real | `routers/caregivers.py`, `components/care/FamilyAccessPanel.tsx` |

## C. Mother registration and pregnancy records

| Feature | Status | Mode | Evidence |
|---|---|---|---|
| Register mother (identity, age/DOB precision, history, allergies, contacts) | IV | Real | `routers/people.py`, `pages/RegisterNewMother.tsx`; `test_person_search_and_intake.py` (11) |
| Search existing mother (exact phone or name, facility-scoped) | IV | Real | `people.py` search; `pages/FindMother.tsx`. A person with no phone is not findable by search (inner join). |
| Duplicate handling | PART | Real | Retried creates are deduplicated (`Idempotency-Key`, `test_idempotency_concurrency.py`). There is no fuzzy or duplicate-person warning: the design is search-first. |
| Shared phone: never merged, never auto-selected | IV | Real | `test_shared_phone.py` |
| Contact verification | IV | Real | `POST /people/{id}/contact/verify` |
| Contact value editing (changing a number) | NI | Absent | Pending a decision (`docs/status.md`) |
| Pregnancy episode creation; one ACTIVE episode per mother | IV | Real | `routers/pregnancies.py`, migration `a13d5e0c7f01`; `test_episode_model.py` (10) |
| Closing an episode / recording a second pregnancy | NI | Absent | Phase 3 (SG4) |
| Multiple pregnancy (twins) | NI | Absent | SG4 scope |
| Dating: unknown / provisional / doctor-confirmed / corrected, with history | IV | Real | `care.py` dating routes, `components/care/DatingCard.tsx` |
| LMP→EDD and gestational-age calculation | **[WT]** INV | Real | `app/domain/dating_math.py` (LMP + 280 days). Uncommitted. Needs doctor sign-off (D16). |
| Structured six-step registration (obstetric, medical and family history, assessment, lab tests, risk status, care team, drafts) | **[WT]** PART | Backend only | `routers/registration.py`, `models/registration.py`, migration `e4c1a7b9d2f6`, `tests/test_registration.py` (19). **No page uses it.** `registrationForm.ts` and `registrationReview.ts` are unwired. |
| Record retrieval / pregnancy view | IV (API), INV (UI) | Real | `pages/PregnancyView.tsx` (tabs) |

## D. Pregnancy care and ANC

| Feature | Status | Mode | Evidence |
|---|---|---|---|
| ANC plan from template (doctor publishes; replace keeps history) | IV (mechanism) | **Placeholder content** | `care.py`, `CarePlanPanel.tsx`. The only template is `seed_placeholder_template.py`, labelled "SYNTHETIC PLACEHOLDER". |
| Week-timed plan items | BLOCKED (D05) | — | Skipped by design |
| Owned tasks (assign with backup, attempt with barrier, close with outcome) | IV | Real | `care.py` tasks; `TaskList.tsx`, `pages/Today.tsx` |
| Next-action view ("My next step", staff-assisted) | IV (API), INV (UI) | Real; preparation text placeholder | `next_step.py`, `pages/NextStep.tsx` |
| Pregnancy timeline / overview | INV | Real | `PregnancyView.tsx`, `pages/Overview.tsx`, `/overview/summary` |
| Birth plan (verified contacts, doctor-only referral site, printable) | IV (API), INV (UI) | Real | `next_step.py`, `BirthPlanPanel.tsx`, `BirthPlanPrint.tsx` |
| Public urgent help (no login, no GPS) | IV (API), INV (UI) | Real numbers; **wording pending D05** | `public.py`, `pages/UrgentHelp.tsx` |
| Workload and handover | IV (API) | Real **[fork only]** | `routers/work.py`, `pages/Workload.tsx`; `test_handover.py` |
| Insights dashboard | — | **Sample data** | `pages/preview/Insights.tsx` uses `src/demo/sample.ts` |
| Children module | — | **Sample data** | `pages/preview/Children.tsx` |
| Clinical risk scoring / interpretation | Deliberately absent (in HEAD) | — | Per CLAUDE.md. **[WT]** D16 adds clinician-set "risk status" entries (doctor-only), which need a clinical decision. |

## E. Appointments

| Feature | Status | Mode | Evidence |
|---|---|---|---|
| Request / confirm / attend / miss / cancel; reschedule | IV | Real | `care.py` appointments; `AppointmentList.tsx` |
| Missed visit → exactly one owned follow-up | IV | Real | `test_care_api.py`, `test_AT07_*` |
| Calendar view | PART | — | The UI is a dated list, not a calendar. |
| Appointment reminder via WhatsApp | INV | Simulated | `POST /appointments/{id}/reminders` (messaging.py) |

## F. Reports, prescriptions, observations, referrals

| Feature | Status | Mode | Evidence |
|---|---|---|---|
| Report request / upload; RECEIVED ≠ REVIEWED; doctor-only review | IV | Real | `records.py`; DB check `ck_investigation_review_attributed`; `ReportsPanel.tsx` |
| Prescriptions: original kept; doctor transcription before any reminder | IV | Real | `records.py`, `PrescriptionsPanel.tsx` |
| Observations stored as entered; correction history; no thresholds | IV | Real | `records.py`, `ObservationsPanel.tsx` |
| Referrals: state timeline; closure needs a state or reason; advice opens follow-up | IV | Real | `records.py`, `ReferralsPanel.tsx` |
| Local verified contacts, with stale flag | IV | Real | `records.py`, `pages/LocalContacts.tsx` |
| Role restriction on reading results / files | PART | — | Facility membership only. **[WT]** hides three sensitive lab types from non-clinical roles. |

## G. Messaging and WhatsApp

| Feature | Status | Mode | Notes / evidence |
|---|---|---|---|
| Provider adapter (Meta Cloud API) | INV | **Never exercised.** No unit tests. | `services/messaging/provider.py` |
| Live provider connection | NI | Absent | No credentials, no channel, `MESSAGING_PROVIDER` defaults to `disabled`. D06 open. |
| Webhook endpoint with HMAC signature validation | IV | Simulated | `routers/webhooks.py`; unsigned or wrong → 401 (tested) |
| Webhook idempotency (one event → one item, concurrent safe) | IV | Simulated | `inbound_event` unique key; tests |
| Durable outbox (same-transaction enqueue, SKIP LOCKED lease, crash → UNKNOWN) | IV | Simulated | `outbox.py`, 17 tests |
| Worker process | INV | Never run against a provider | `scripts/messaging_worker.py` exits if messaging is disabled |
| Retry with bounded backoff, max 5 attempts, then FAILED + call task | IV | Simulated | `test_transient_errors_retry_with_backoff_then_fail_with_a_call_task` |
| Delivery callbacks (sent / delivered / read / failed), forward-only | IV | Simulated | Race: an early callback before `provider_message_id` is saved is lost. |
| Message templates (per purpose, language, detail level; placeholder gate) | PART | **Placeholder only** | `setup_messaging_sandbox.py` creates four placeholders. No approved template (M023). |
| Send-time checks (consent, opt-out, safe hours, appointment unchanged, 24 h window) | IV | Simulated | `outbox.check_at_send_time` |
| Contact preferences UI and API | IV (API), INV (UI) | Real | `messaging.py`, `ContactPreferencesPanel.tsx` |
| Opt-out via STOP / UNSUBSCRIBE (everyone on the number) and staff opt-out | IV | Simulated | `test_stop_opts_out_everyone_on_that_number_at_once` |
| Phone fallback ("Call instead" task) | IV (API), INV (UI) | Real | `/messages/{id}/call-instead`, `MessageFailures.tsx` |
| Failure queue | IV (API), INV (UI) | Real | `/facilities/{id}/message-failures`, Inbox page only |

## H. Inbox

| Feature | Status | Mode | Evidence |
|---|---|---|---|
| Inbox records (text / voice / image / other) | IV | Simulated input | `models/messaging.py::InboxItem` |
| Views: open, unlinked, mine, overdue, closed; summary badge | IV (API), INV (UI) | Real | `inbox.py`, `pages/Inbox.tsx` |
| Unlinked queue restricted to coordinators | IV | Real | `test_unlinked_messages_are_visible_only_to_coordinators` |
| Manual linking with an identity check (audited) | IV (API), INV (UI) | Real | `POST /inbox/{id}/link`, `InboxItem.tsx` |
| Owner and backup assignment | IV (API), INV (UI) | Real | `POST /inbox/{id}/assign`. No capability check on who may assign. |
| Reply (free text within 24 h, otherwise template) | IV | Simulated send | `POST /inbox/{id}/reply` |
| Close with outcome | IV | Real | No capability check on who may close. |
| Response-time target (24 h, administrative) | IV | Real | `INBOX_RESPONSE_HOURS` |

## I. Audio

| Feature | Status | Mode | Evidence |
|---|---|---|---|
| Inbound voice-note storage and in-app playback | IV (API), INV (UI) | Simulated input | `GET /inbox/{id}/media`; `<audio>` in `InboxItem.tsx` |
| Approved educational / outbound audio | NI / BLOCKED (D08, M023) | Absent | UI slot shows "not yet approved". No audio files in the repo. |
| Audio on My next step | NI | Absent | Placeholder slot |

## J. Media / files

| Feature | Status | Mode | Evidence |
|---|---|---|---|
| Private upload (PDF/JPEG/PNG ≤ 10 MB, content-sniffed) | IV | Real (local disk) | `file_store.py`, `files.py` |
| Supabase Storage backend | INV | Mocked (`httpx.MockTransport`) | `test_file_store.py` |
| Inbound media (OGG/AMR/MP3/MP4 audio, JPEG/PNG) | IV | Simulated | `messaging/util.py` |
| Downloads: authenticated, audited, `no-store`, `nosniff` | IV | Real | `files.py`, `inbox.py` |

## K. Security

| Feature | Status | Evidence |
|---|---|---|
| Append-only audit (app role cannot UPDATE or DELETE) | IV | `test_audit.py` |
| Audit on reads, writes and denials | IV | `services/audit_service.py` |
| Idempotent creates | PART | Optional header. Care and records creates have none (D04 F3). |
| Secrets via environment only | IV (in code) | `.env` is gitignored. The local `.env` holds shared-DB credentials (see `GAPS_AND_BLOCKERS.md`). |
| General rate limiting | NI | Login throttle only |
| Webhook security | IV | HMAC, 1 MB cap, 503 when disabled |

## L. Administration

| Feature | Status | Evidence |
|---|---|---|
| Facilities, staff accounts, memberships, role change, revoke | IV (API), INV (UI) **[fork only]** | `admin.py`, `pages/admin/Admin.tsx` |
| Organisation audit view | IV with **defect** (cross-org leakage) | `admin.py::organization_audit` |
| Admin-created accounts with forced password change | NI in HEAD | Exists only as **open** team PR #35 (`feat/team-accounts`), not merged |

## M. Testing

See `TESTING_AND_VERIFICATION_REPORT.md`. Summary:
- Backend tests are integration tests against real Postgres; 425 pass at HEAD.
- Frontend tests are logic-only vitest; 67 pass at HEAD.
- There are no component, browser or E2E tests.
- No staging or live-provider tests.

## N. Deployment

| Feature | Status |
|---|---|
| Render / Vercel / Supabase staging | NI (documented only) |
| Production | NI (out of scope; D09 open) |
| Messaging worker hosting | NI |
| Backups, restore, monitoring | NI (W6–W7 scope) |

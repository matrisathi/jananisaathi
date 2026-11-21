# Gaps and blockers (Weeks 1–3)

**Audit date:** 2026-11-20. Read-only.

**Priority:**
- **P0:** blocks the Week 3 gate or creates a safety, privacy or integrity risk.
- **P1:** blocks gate acceptance or is a significant defect.
- **P2:** should be fixed before the pilot.
- **P3:** minor.

Items marked *(security)* were confirmed by reading the code. None was exploited or tested against a live system.

## P0: Critical

| # | Gap / blocker | Tasks | Evidence | Owner / decision |
|---|---|---|---|---|
| P0-1 | **No live WhatsApp integration.** No provider account, credentials, channel or approved templates. Messaging defaults to `disabled`. SG3 states "A mock connector does not pass". AT11–AT14 and P06–P07 cannot pass. | W3-A1, W3-A3, W3-A4, W3-B1, W3-B3 | `app/core/config.py` (`messaging_provider="disabled"`); `docs/delivery/test-scripts/SG3.md` (empty Actual columns); `decisions/D06` "Proposed" | Manager: D06, budget, Meta business verification, consenting staff numbers |
| P0-2 | **Week 3 code is not in the team repository.** It was merged only into a personal fork's `main`. The team `main` lacks W3 and F004–F038, and the fork lacks team PRs #33 and #34. | All W3 tasks; X-F004/F015/F037/F038 | `git log --graph --all`; `gh api repos/matrisathi/jananisaathi/commits`; `progress.md` notes "push refused (403)" | Manager: grant write access, or decide the canonical repo; reconcile the branches |
| P0-3 | **No staging environment exists.** AT05 and every manual gate script (SG1, SG2, SG3) are unrun. Gates SG1, SG2 and SG3 cannot be accepted. | W1-A4, W1-B2, W1-B3, W2-B4, W3-B3 | No URLs; `gh api …/deployments` = 0; `evidence/SG1/report.md` "staging not deployed" | Dev A / Dev B: execute `docs/delivery/staging.md` |
| P0-4 | **No gate or task has been accepted.** The tracker shows every task "Not started" and every gate "Not reviewed". There is no evidence of Saturday reviews or second-developer peer review. | All 28 | Tracker *Role Tasks* and *Weekly Goals*; `progress.md` "the developer approves and merges every PR" | Manager: hold the reviews; decide D03 and D15 |
| P0-5 *(security)* | **Startup safety checks fail open.** `ENV` defaults to `development`, which skips every refusal: dev JWT secret, `COOKIE_SECURE=false`, local file store, placeholder templates. The developer's local `apps/api/.env` sets `ENV=development` while pointing at the **shared team Supabase database** with migrator credentials, so dev seeds and guards keyed on ENV would act on shared data. | W1-A4 | `config.py:12` (`env="development"`); `startup_checks.py` (early return); `.env` (key names only inspected) | Dev A: make ENV mandatory or fail closed. Manager: confirm whether the shared DB holds only synthetic data. |
| P0-6 *(privacy)* | **Possible non-synthetic file in the dev data path.** The local access log shows an upload named like a phone-camera WhatsApp image, dated 2026-11-10, to `POST /api/v1/files`. A file exists under `apps/api/.data/files/`. The content was **not opened** by this audit. The shared DB is in a US region (`[shared DB host region redacted]` pooler) while D09 (hosting / residency) is open. | Privacy (CLAUDE.md "synthetic data only") | `_localdev/api.out.log`; `apps/api/.data/files/[path redacted]` | Manager / developer: confirm the file is synthetic, or delete it per policy |

## P1: High

| # | Gap / defect | Tasks | Evidence |
|---|---|---|---|
| P1-1 *(security)* | **Org admin can grant themselves, or anyone, facility membership**, and so gain clinical record access. This contradicts "admin gives no record access". `grant_membership` accepts any `staff_user_id`, including the caller's. No test covers it. | X-F004 (fork) | `apps/api/app/api/routers/admin.py` `grant_membership` |
| P1-2 *(security)* | **The organisation audit view leaks across organisations.** It selects events by actor (anyone ever a member or admin of the org), not by the event's organisation. An admin can therefore see actions the same staff took in another organization (entity IDs and safe metadata). | X-F037 (fork) | `admin.py::organization_audit` |
| P1-3 | **D05 not approved.** The ANC template is a synthetic placeholder, week-timed items are skipped, urgent-help wording is pending, and the observation list is undefined. The SG2 pass condition needs a "clinician-approved ANC plan". | W2-A3, W2-B3, W2-B5 | `seed_placeholder_template.py`; `docs/review/D05-…md` |
| P1-4 | **D07 not decided.** No patient or caregiver sign-in or screens. AT28 and P04 are blocked. | W2-A2, W2-B3 | `PATIENT_ACCESS_ENABLED=false`; `D07-patient-access.md` |
| P1-5 | **The real provider adapter is untested.** `MetaCloudProvider` (HTTP shapes, error mapping, media download) has no unit test, not even with `httpx.MockTransport`. | W3-A1, W3-A3 | `services/messaging/provider.py`; `grep MetaCloudProvider tests/` = none |
| P1-6 | **The W3 schema was not applied to the database in use.** The 14 Nov local run raised `relation "inbox_item" does not exist` and `"contact_preference" does not exist` (about 10 tracebacks). | W3-A*, W3-B1 | `_localdev/api.log` |
| P1-7 | **Delivery-status race.** A Meta `sent` / `delivered` callback can arrive before the worker commits `provider_message_id`. The event is recorded as processed and then dropped, and the message stays SUBMITTED. This weakens "4 delivery states kept distinct" (AT11). | W3-A3 | `inbound.handle_webhook` → `outbox.apply_status` returns `None`; `_record_event` already inserted |
| P1-8 | **No approved audio or templates** (D08 narrator; M023 doctor review). AT14 requires playing approved audio. | W3-B2, W3-B4 | `docs/review/M023-templates-audio.md`; no audio assets in the repo |
| P1-9 | **No browser or E2E evidence for any Week 2–3 screen.** The 360 px and Slow-3G checks are pending. No component or E2E test framework is present. | W2-B1, W2-B2, W2-B3, W3-B1, W3-B2 | `progress.md` notes; `apps/web/package.json` |
| P1-10 | **Branch protection not evidenced; no second reviewer** (D03, D15). | W1-A1 | `gh api …/protection` |
| P1-11 | **Status documents contradict the code.** `progress.md` says W3 is "uncommitted"; `status.md` says there are no messaging tables; `phases.md` says Phase 2 is "Not started". The manager's tracker shows "Not started" for everything. | W1-B4 | `docs/status.md`, `docs/delivery/progress.md`, `phases.md` |
| P1-12 | **Decisions taken by the developer alone** that belong to the manager or doctor: D07 option 3, D13, D16 (EDD arithmetic and "risk status" values, which touch the CLAUDE.md clinical boundary). | W2-A2, W1-A5, [WT] | `docs/decisions/*` |

## P2: Medium

| # | Gap | Tasks | Evidence |
|---|---|---|---|
| P2-1 | **D16 structured registration is uncommitted** (12 untracked files totalling 5,670 lines, plus +549/−15 in 13 modified tracked files, across backend, migration, tests and web libs) and has **no UI page**. It is at risk of loss, and it changes `care.py`, `people.py`, `permissions.py` and the models under the committed code. | (unplanned) | `git status` |
| P2-2 | Login throttle is per-username only (lockout DoS), and there is no general rate limiting (D04 F2). | W1-A3 | `auth.py` |
| P2-3 | `Idempotency-Key` is optional, and care and records creates have none (D04 F3). | W1-A3 | `people.py`, `pregnancies.py` |
| P2-4 | Files, investigations and observations are readable by any facility member (for example ASHA), with no role check. | W2-A1, W2-A4 | `files.py`, `records.py` |
| P2-5 | Inbox `assign` and `close` have no capability check, so any role that can see an item can close it. | W3-A2 | `inbox.py` |
| P2-6 | Uploads read the whole body into memory, and the size pre-check depends on `Content-Length`. Media download reads the full body when Meta omits `file_size`. | W2-A1, W3-A2 | `files.py`, `provider.py::download_media` |
| P2-7 | Malformed UUIDs return 500 on several people and pregnancy routes. | W1 | `people.py`, `pregnancies.py`, `deps.py` |
| P2-8 | **Migration downgrade to base fails** on a clean throwaway database. Upgrade works. See the testing report §4. | W1-A2 / migrations | Audit run output |
| P2-9 | Appointment "calendar" is a list view. Reviewer to confirm. | W2-B1 | `AppointmentList.tsx` |
| P2-10 | Staging label is missing on print and in `<title>`. | W1-B2 | `EnvBanner.tsx`, `index.html` |
| P2-11 | Insights and Children pages show sample data in the signed-in app (marked "preview"). | — | `src/demo/sample.ts` |
| P2-12 | Uvicorn access logs include query strings, such as uploaded filenames and person UUIDs (`/files?subject_person_id=…&filename=…`). 500 tracebacks print SQL statements to the console log. | Privacy | `_localdev/api.out.log`, `api.log` |
| P2-13 | Person search inner-joins phone contacts, so a mother with no phone cannot be found by name. This conflicts with P01 ("one has no phone"). | W1 / P01 | `people.py` search |

## P3: Low

| # | Gap | Evidence |
|---|---|---|
| P3-1 | Async webhook handler uses a synchronous DB session (blocks the event loop under load). | `webhooks.py` |
| P3-2 | Verify-token comparison is not constant-time. | `webhooks.py` |
| P3-3 | Concurrent refreshes may both rotate successfully (no row lock). | `auth.py` |
| P3-4 | Stale comment pointing to a missing test file (D04 F5); reuse-detection audit row untested (F4). | `models/audit.py:20` |
| P3-5 | CI actions use deprecated Node 20 runtimes, and `ubuntu-latest` is migrating to Ubuntu 26. | CI annotations |
| P3-6 | vitest 2.1.9 and Vite 5 carry known `npm audit` dev-dependency advisories (per `docs/status.md`). Not re-assessed. | `docs/status.md` |
| P3-7 | `ruff` was intermittently blocked by Windows Application Control on the audit machine (developer-environment note). | Audit run |

## Decisions blocking progress (from the tracker *Decisions D01–D12* sheet, all "Open")

| Decision | Blocks now |
|---|---|
| D01 team and hours | Capacity; whether "Dev A" and "Dev B" are really two people |
| D02 pilot sites, language, paediatric reviewer | W4 birth reviews; second locale |
| D03 merge approver | Branch protection (W1-A1) |
| D04 auth / runtime | Formal acceptance of W2 API work |
| D05 ANC template and urgent wording | W2-A3 content, W2-B3 wording |
| D06 WhatsApp provider, budget, numbers | **All SG3 acceptance** |
| D07 patient / caregiver access | AT28, P04, caregiver screens |
| D08 narrator | Approved audio (AT14) |

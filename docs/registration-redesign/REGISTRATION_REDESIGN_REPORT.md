# Maternal registration redesign: implementation report

**Date:** 21 Nov 2026.
**Worktree:** `C:\Users\Lenovo\Documents\MCH\jananisaathi-registration`, branch `feat/registration-redesign`, base `2610823`. Uncommitted.

**How this was built** (decided with the user):
- New isolated worktree.
- The uncommitted **D16** structured-registration work was **copied** from the main folder, which was left untouched, and built on.
- **No profile photograph** (D16 decision 4, kept as a pending privacy decision).
- The security-remediation worktree is **not** included.

**Provenance:**
- **[D16]**: copied unchanged from the developer's uncommitted work. A snapshot of exactly what was copied is kept outside the repo, so the two can be separated in review.
- **[NEW]**: written in this task.

---

## A. Registration workflow overview
`/mothers` → **Register** tab now opens a six-step wizard ([NEW] UI on the [D16] API), with clickable progress pills and a Review step:

1. **Mother's identity.** Name; age (exact DOB, year only, approximate, or unknown); phones; language; address; emergency contact; identifiers (address, contact and identifiers sit in optional, collapsible groups).
   - On Continue, a **duplicate check** searches her name and phone at the caller's facilities.
   - Staff either pick "This is her: register a new pregnancy" (only for her own facility) or "None of these". Nothing is merged automatically, and a shared phone is never treated as the same person.
2. **Pregnancy.** Status; confirmation date/source (shown once not just "reported"); LMP; an optional recorded EDD with evidence (clinical evidence only for roles with `CONFIRM_DATING`); pregnancy type (fetus count only for multiple); previously registered; registration source.
   - **EDD, gestational age and trimester are displayed, never typed**, labelled *calculated from LMP, provisional*, with the reference date.
3. **Obstetric history.**
   - G/P/L/A as reported, or "unknown"; never derived from the list.
   - Complications as checkboxes, with "other" text.
   - C-section details only on "Yes".
   - A repeatable previous-pregnancy list.
4. **Medical and family history.** Ten conditions, each not-asked/yes/no/unknown with details revealed only on yes; surgery and transfusion; current medicines (history only); allergies; family history. Lifestyle and wellbeing sit in a private group, shown only to doctors, nurses and ANMs.
   - **Allergies:** "No known allergies" ≠ "Unknown" ≠ not asked; a declared allergy needs an allergen.
5. **Initial clinical assessment** (optional; never blocks registration):
   - for doctors, nurses and ANMs: vitals (BMI shown as a calculated number only), examination, the ten tests with distinct statuses (sensitive tests marked), ultrasound, concerns, referral (reason required on Yes), follow-up
   - risk status for **doctors only**, never calculated
   - other roles see "to be completed by clinical staff".
6. **Care team.** Facility; coordinator, doctor, nurse/ANM and ASHA, chosen only from staff who work there in that role; anganwadi worker; preferred delivery and referral facilities.

**Review** shows the six sections with provenance badges ("reported by her or her family", "entered by staff", "awaiting clinical confirmation"), "Not recorded" for empty optional fields, and an Edit button per section.

**Submission and drafts:**
- *Save draft* stores the form on the server, private to its author.
- Drafts are listed for resuming, can be discarded, and are cleared on completion.
- Nothing is written to browser storage.
- *Complete registration* sends one idempotent `POST /registrations`.
- If she already has an active pregnancy, the existing record opens instead.
- The **success screen** shows the maternal record ID and what is still pending.

**After registration:** a new **Registration** tab on the pregnancy record shows the recorded baseline, as the role may see it, with pending items. Doctors, nurses and ANMs get **Complete / Update initial assessment**, reusing the Step 5 form.

## B. Field inventory
**M** mandatory · **C** conditional · **O** optional · **R** restricted (clinician-only to record or see).

| Step | Field | Rule |
|---|---|---|
| 1 | Full name | M (trimmed) |
| 1 | Age option | M |
| 1 | Date of birth / birth year / approximate age | C (per option; never invented) |
| 1 | Primary phone, alternate phone | O (Indian 10-digit or `+cc` 8–15 digits; alternate ≠ primary) |
| 1 | Preferred language; "other" language | O; C (if Other) |
| 1 | Address line, state, district, taluk/block, village, PIN | O (PIN 6 digits) |
| 1 | Emergency contact name, relationship, phone | O |
| 1 | RCH/MCTS ID, ABHA ID, MCP card, hospital reg. no. | O (no Aadhaar) |
| 1 | Profile photograph | **Not collected** (pending privacy decision) |
| 2 | Pregnancy status | M |
| 2 | Confirmation date, source | O (shown unless "reported") |
| 2 | LMP | O (not in the future; ≤44 weeks ago) |
| 2 | Recorded EDD; EDD evidence | O; clinical evidence **R** (`CONFIRM_DATING`) |
| 2 | EDD (calculated), gestational age, trimester | Displayed only |
| 2 | Pregnancy type; number of fetuses | O (default Unknown); C (Multiple, 2–6) |
| 2 | Previously registered | O |
| 2 | Registration source; "other" description | M; C |
| 2 | Registration timestamp | System |
| 3 | G, P, L, A / unknown | O |
| 3 | Complications; other text | O; C |
| 3 | Previous C-section; count, last year, details | O; C (count required on Yes) |
| 3 | Previous pregnancies: year, **outcome**, other outcome, delivery date, weeks, type, place, complications, notes | O list; outcome M per entry; other C |
| 4 | Each condition: answer; name (Other); year, treatment, provider, notes | O; C; C (Yes only) |
| 4 | Previous surgery; surgeries (name, year, details) | O; C (name M per entry) |
| 4 | Previous transfusion; when, reason | O; C |
| 4 | Medicines (name, dose, frequency, start, prescriber, notes) | O list; name M per entry |
| 4 | Known allergies; allergies (type, allergen, reaction, severity) | O; C (≥1 on Yes; allergen M) |
| 4 | Family history; conditions with relationship and notes | O; C (notes M for Other) |
| 4 | Lifestyle and wellbeing (diet, nutrition, tobacco, smoking, alcohol, occupation, work, wellbeing + note, household support) | O, **R** |
| 5 | Assessment date, measurement date/source, height, weight, BP (both), pulse, RR, temperature | O, **R** (typing-guard ranges only) |
| 5 | Pallor, pedal oedema, jaundice, other findings, notes | O, **R** |
| 5 | Ten tests + other tests: status, date, result/unit (completed only) | O, **R**; HIV, syphilis and HBsAg results visible to clinicians only |
| 5 | Ultrasound; date, GA weeks/days, notes | O, **R**; C |
| 5 | Concerns, referral, reason (on Yes), facility, follow-up | O, **R**; C |
| 5 | Risk status, note | O, **R (doctor only)** |
| 6 | Registering facility | M (the caller's facilities with `REGISTER_MOTHER`; locked for an existing mother) |
| 6 | Coordinator, doctor, nurse/ANM, ASHA, anganwadi worker, delivery and referral facility | O (server checks facility and role) |

## C. Architecture changes
- **Database models and migrations:** no new ones in this task. [D16] supplies 14 tables, columns on `person`, `contact_method.label`, the episode/dating changes, and migration `e4c1a7b9d2f6`.
- **Permissions:** [D16] supplies `RECORD_INITIAL_ASSESSMENT` and `VIEW_SENSITIVE_RESULTS` (doctor/nurse/ANM) and `SET_RISK_STATUS` (doctor). **No permission change in this task.**
- **API endpoints [D16]:**
  - `POST /registrations`
  - `GET /pregnancy-episodes/{id}/registration`
  - `PUT …/initial-assessment`
  - `POST …/risk-status`
  - `PUT …/care-assignment`
  - `POST /lab-tests/{id}/update`
  - the `/registration-drafts` CRUD.
- **API endpoint modified [NEW]:** `GET /people` (search; see §D). The response shape is unchanged.
- **Validation:** [D16] `schemas/registration.py` (server) and `lib/registrationForm.ts` (client) mirror each other. No change in this task.
- **File upload:** none. Documents are added through the existing Reports panel after registration (D16 deferral, kept).

**Frontend [NEW]:**

| File | Purpose |
|---|---|
| `pages/RegistrationWizard.tsx` | Wizard page: state, steps, duplicate check, drafts, review, submit, success |
| `components/registration/controls.tsx` | Bound fields, Required marker, inline errors, not-asked/yes/no/unknown control, disclosure |
| `components/registration/Step{Identity,Pregnancy,Obstetric,Medical,Assessment,Assignment}.tsx` | The six steps |
| `components/registration/ReviewPanel.tsx` | Review screen |
| `components/registration/RegistrationSummaryPanel.tsx` | Registration tab and assessment completion |
| `lib/formPath.ts`, `lib/registrationSummary.ts`, `lib/registrationWizard.ts` | Pure helpers |

**Frontend modified [NEW]:**

| File | Change |
|---|---|
| `pages/MotherRegister.tsx` | Register tab → wizard (lazy-loaded) |
| `pages/PregnancyView.tsx` | New Registration tab (lazy-loaded) |
| `locales/en.json` | All `reg.*` strings (none existed) and `episode.tab.registration` |

**Frontend removed [NEW]:** `pages/RegisterNewMother.tsx`, the old single form. It required a phone and stored history as free text, and is superseded. Its `register.*` strings are left in place.

## D. End-to-end dependency report
| Module | Inspected | Changed | Why |
|---|---|---|---|
| Mothers page | Yes | **Yes** | Register tab → wizard |
| Search | Yes | **Yes (backend)** | It inner-joined phone contacts, so phoneless mothers (now allowed) were unfindable by name (audit P2-13), and [D16]'s alternate numbers listed a mother twice. Now one row per person; a phone search matches any of her numbers; the primary number is shown; scope, cap, audit and shared-phone behaviour are unchanged |
| Maternal profile / person API | Yes | No | [D16] adds the fields; `GET /people/{id}` still works (tested) |
| Pregnancy episode | Yes | No ([D16]) | Created by `/registrations` through the same model; one active per mother (409, tested); history intact across episodes (tested) |
| Pregnancy record page | Yes | **Yes** | New Registration tab; other tabs untouched |
| Next action / care plans | Yes | No | Read through [D16]'s dating; unknown dating works; dating recorded later works (tested) |
| Appointments, tasks | Yes | No | Keyed by episode; endpoints return 200 on a registered episode (tested). Creating appointments needs a published care plan (approved template, D05): not exercised |
| Reports / files, prescriptions, investigations | Yes | No | Keyed by person/episode; 200 (tested). Registration tests are a separate `lab_test` table ([D16]); investigations unchanged |
| Observations | Yes | No | Registration vitals are written as ordinary observations ([D16]) and appear in the existing list (tested) |
| Referrals | Yes | No | The assessment's "referral needed" is a recorded answer, not a referral record; the referral module is unchanged (200 tested) |
| Birth plan, delivery, postpartum | Yes | No | Episode-keyed; a new episode never touches a closed one (tested). No delivery/postpartum module exists beyond the birth plan |
| Child/newborn | Yes | No | Preview pages only (sample data); no data relationship |
| Messaging | Yes | No | Linking is by person after an identity check; no auto-linking; nothing is sent on registration; message and preference endpoints 200 (tested) |
| Audit | Yes | No | `registration.create` records ids and flags only, no clinical content (tested); summary reads, drafts and assessment updates are audited ([D16]) |
| Assignment | Yes | No | [D16] server checks; the UI filters with the existing `/facilities/{id}/workload` staff list (no new endpoint) |
| Permissions | Yes | No | Server-enforced. The UI hides by capability only for usability (a coordinator sending an assessment → 403, verified live) |

## E. Testing report
All database work ran on a **disposable local PostgreSQL 16 cluster** (localhost:5433, data directory in the session scratch folder).

| Check | Result |
|---|---|
| Baseline, D16-affected backend tests (`test_registration`, `test_permissions`, `test_db_grants`, `test_person_search_and_intake`, `test_episode_model`) | **61 passed** |
| New `tests/test_registration_integration.py` (9) + search, shared-phone and registration tests | **50 passed** |
| **Full backend suite** | **462 passed, 0 failed**, 1 third-party deprecation warning (13 min 35 s). The audit counted 454 for HEAD + D16; with the 9 new tests one more was expected (463). The one-test difference was not investigated; nothing failed or was skipped |
| ruff | All checks passed |
| mypy | No issues (77 files) |
| Frontend tsc | Clean |
| Frontend vitest | **142 passed** (75 baseline + 67 new: `registrationForm.test.ts`, `registrationReview.test.ts`, which includes i18n coverage, summary and wizard helpers) |
| Frontend build | OK. Main chunk 292.7 kB (80.9 kB gzip; baseline 280.6 kB). Wizard (42 kB) and Registration tab (12 kB) are separate lazy chunks |
| Migration (dev DB) | `alembic upgrade head` → `e4c1a7b9d2f6` on a fresh local DB: **passed**. Downgrade not tested in this task |
| Live smoke test (running servers) | Health 200; login; duplicate check; phoneless registration with unknown dating → `MS-…`, ACTIVE, 6 pending items; summary; search by name finds her; coordinator assessment → 403; web app 200 |

**Coverage of the spec's 40 scenarios:** they are covered across `test_registration.py` [D16], `test_registration_integration.py` [NEW] and the vitest files. The step-by-step UI flow is exercised by logic tests and the live smoke test only.

**Not done:**
- Component or browser tests: the project has no DOM or browser test framework, and none was added.
- Screenshots: no browser automation is available here (see G).

## F. Database safety
- **Shared database:** not accessed. The main folder's `.env` points at the shared team database and was **not used**. This worktree has no `.env`, and every command set explicit `localhost:5433` URLs (a guard script refuses anything else).
- **Databases used, all on the disposable cluster:** `matrisathi_test` (test suites, recreated by the suite) and `matrisathi_reg_dev` (running app, migrated to head, seeded with synthetic data only).
- **No shared, staging or production database was modified.**

## G. UI evidence
**Not captured:** this environment has no browser-automation tool, and no new dependency was added for it. Both servers are running for manual review at `http://localhost:5173`:
- coordinator1 (coordinator; assessment hidden)
- doctor1 (doctor; full assessment and risk status)
- password: the synthetic development seed password printed by `seed_dev`.

Two synthetic demo registrations are seeded: "Synthetic Kavya Rao" (complete) and "Synthetic Meera Naik" (minimal).

## H. Change inventory
The tables below list this task's changes. [D16] files are as copied (see the snapshot).

| Path | Type | Change |
|---|---|---|
| `apps/api/app/api/routers/people.py` | Backend | Search: one row per person, phoneless found, any-number phone match (+ [D16] primary-first ordering) |
| `apps/api/tests/test_registration_integration.py` (new) | Test | 9 integration tests |
| `apps/web/src/pages/RegistrationWizard.tsx` (new) | Frontend | Wizard |
| `apps/web/src/components/registration/*.tsx` (9 new) | Frontend | Controls, six steps, review, Registration tab |
| `apps/web/src/lib/formPath.ts`, `registrationSummary.ts`, `registrationWizard.ts` (new) | Frontend | Pure helpers |
| `apps/web/src/lib/registrationForm.test.ts`, `registrationReview.test.ts` (new) | Test | 67 tests |
| `apps/web/src/pages/MotherRegister.tsx` | Frontend | Register tab → lazy wizard |
| `apps/web/src/pages/PregnancyView.tsx` | Frontend | Registration tab (lazy) |
| `apps/web/src/pages/RegisterNewMother.tsx` | Frontend | **Deleted** (superseded) |
| `apps/web/src/locales/en.json` | Frontend | ~520 lines of `reg.*` strings + 1 tab label |
| `docs/registration-redesign/REGISTRATION_REDESIGN_REPORT.md` (new) | Docs | This report |

[D16], copied and unchanged by this task:
- backend: `routers/registration.py`, `models/registration.py`, `schemas/registration.py`, `domain/dating_math.py`, migration `e4c1a7b9d2f6`, `scripts/seed_registration_demo.py`, `tests/test_registration.py`, plus edits to `care.py`, `permissions.py`, `main.py`, the models, `schemas/care.py`, `test_db_grants.py`, `test_permissions.py`
- web: `client.ts`, `lib/registrationForm.ts`, `lib/registrationReview.ts`, `lib/dating.ts`, `lib/dating.test.ts`
- docs: `docs/decisions/D16-…md`, `docs/review/D05-…md`.

## I. Remaining issues
1. **Clinical sign-off needed ([D16] decisions):**
   - EDD = LMP + 280 days
   - trimester boundaries (14w0d / 28w0d)
   - the risk-status values
   - which roles record the assessment (D05 Q10, M008).
   - The UI labels the dating as provisional and never calculates risk.
2. **Privacy decisions pending:** profile photograph (not collected); who may see lifestyle answers (currently clinicians only).
3. **Not built:**
   - document upload inside the wizard (use the Reports panel afterwards)
   - editing person-level history after registration ([D16] deferral: new entries only)
   - editing the care team after registration in the UI (the API exists; not wired).
4. **Integration with the security-remediation branch:**
   - Both branches add migrations after `d2b6e8f0a1c3` and both edit `main.py` / `test_db_grants.py`; the alembic heads must be re-parented.
   - That branch's fail-closed rules (ENV required, local-DB check, `SEED_PASSWORD`) will apply to `seed_registration_demo.py`, which needs the entry-point check.
   - Its audit-scope helpers mean registration routes, which authorize with `roles_at_facility` / `require_facility_membership`, will be scoped correctly. Verify after merging.
5. **Testing gaps:** no component or browser tests; no screenshots; appointment creation on a registered episode not exercised (needs an approved care-plan template); migration downgrade of `e4c1a7b9d2f6` not tested here.
6. **The Vite dev server** rebuilt its dependency cache inside the linked `node_modules` (in the main folder; gitignored).
7. **`docs/delivery/progress.md`** was not updated: no tracker task ID was given for this work.

## J. Git status
- **Branch:** `feat/registration-redesign`.
- **Starting and ending commit:** `2610823` (no commits created; no pushes).
- **Main folder** (`feat/d05-content-w3-messaging`): untouched. Its 26 uncommitted entries, including the original D16 work, are preserved.
- **Security-remediation worktree:** untouched.
- **Working tree:** all changes in this worktree are uncommitted ([D16] copy + this task).

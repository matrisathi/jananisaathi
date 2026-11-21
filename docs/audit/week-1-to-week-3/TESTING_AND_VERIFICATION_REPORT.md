# Testing and verification report

**Audit date:** 2026-11-20. **Executor:** this audit. **Data:** synthetic fixtures only.

## 1. How the tests were run (non-destructive)

- **No repository file was changed by the test runs.**
  - Code was exported to a temporary scratch directory with `git archive 2610823`, giving **HEAD**.
  - A filtered copy of the working tree was also exported, giving **WT**: HEAD plus uncommitted D16. `.env`, `.venv`, `node_modules` and caches were excluded.
- **Database:** a **new throwaway PostgreSQL 16.4 cluster** was created with `initdb` in the scratch directory, on port 5433. The binaries came from `_localdev/pg16`.
  - The developer's existing local cluster (`_localdev/pgdata`) was **not** started or touched. Its last start, on 15 Nov, had crashed (`pg.log`).
  - The **shared team Supabase database was never contacted**. `tests/conftest.py` forces `localhost:5433` and pins credentials before any app import.
- **Toolchains:**
  - Backend: the existing virtualenv `apps/api/.venv` (Python 3.12.14; pinned 3.12.14).
  - Frontend: the existing `apps/web/node_modules`, through a junction, with Node 26.8.1 from `_localdev` (matching `.nvmrc`).
  - Nothing was installed.
- **Side effects on the repo:** vitest/vite may write caches under `apps/web/node_modules/.vite` through the junction. That path is gitignored.
- **Messaging:** no network calls to Meta. All messaging tests use the in-test fake provider.

## 2. Results executed in this audit

| Check | HEAD `2610823` | WT (HEAD + uncommitted D16) |
|---|---|---|
| `alembic upgrade head` (fresh DB) | **Pass**: 15 revisions to `d2b6e8f0a1c3` | **Pass**: to `e4c1a7b9d2f6` |
| `alembic downgrade base` | **Fail**: error at `DROP ROLE IF EXISTS matrisathi_app` (see §4) | **Fail**: same |
| `ruff check .` | **Pass** ("All checks passed!"). The first attempt was blocked by Windows Application Control; it was re-run successfully. | **Pass** ("All checks passed!") |
| `mypy app` | **Pass** (no issues, 72 files) | **Pass** (no issues, 77 files) |
| `pytest` | **425 passed**, 0 failed, 1 third-party deprecation warning (6 min 52 s) | **454 passed**, 0 failed (37 min 10 s; includes the 19 new registration test functions) |
| `tsc --noEmit` (web) | **Pass** | **Pass** |
| `vitest run` | **67 passed** (12 files) | **75 passed** (13 files; +8 in untracked `lib/dating.test.ts`) |
| `vite build` | **Pass**. Largest chunk `index` 280.61 kB (75.67 kB gzip). | **Pass** |

## 3. CI evidence (GitHub Actions, read via `gh`)

| Repo | Run | SHA / branch | Result |
|---|---|---|---|
| Fork `SakshiAwasthi19/matrisathi` | 42470637018 | `main` @ `695852b` (W3 merge) | success (backend + frontend) |
| Fork | 42470032178 | PR `feat/d05-content-w3-messaging` | success |
| Fork | 42470007355 | PR `feat/f004…` | **failure**: backend step `Unexpected HTTP response: 504` (infrastructure / tooling download, not a test failure). The later main run succeeded. |
| Fork | 42469866004 | `main` push (Overview) | failure (not investigated further; superseded) |
| Team `matrisathi/jananisaathi` | 42389091480 | `main` @ PR #34 | success |
| Team | 42460465455 | open PR #35 `feat/team-accounts` | success |

`progress.md` lists green CI runs for every PR #1–#27. The audit spot-checked the run list but not every run.

## 4. Known failures and anomalies

1. **Migration downgrade to base fails** on a clean throwaway cluster, at `0002_app_role_grants.downgrade` → `DROP ROLE IF EXISTS matrisathi_app`. Reproduced on a separate fresh database (`dgcheck`). The error is `DependentObjectsStillExist`, with detail "privileges for default privileges on new relations belonging to role matrisathi_migrator in schema public". The downgrade chain (`b9d0e2a7c3f1` → `79d282bcc5f3` → `0002`) leaves an `ALTER DEFAULT PRIVILEGES` grant behind. Full rollback to an empty schema is therefore not possible, which matters for the W7 rollback drills. `progress.md` claims "migration up/down/up OK" for each revision. Single-step downgrades were not tested here, and may still work.
2. **ruff was blocked on the first invocation** by Windows Application Control (`WinError 4551`). On re-run it passed on both HEAD and WT. This is an environment note only.
3. **Local runtime errors (developer logs, 14 Nov):** `_localdev/api.log` holds about 10 tracebacks, `relation "inbox_item" does not exist` and `relation "contact_preference" does not exist`. The database in use had not been migrated to the Week 3 schema. No test covers this, because it is an environment and release-process failure.

## 5. Test inventory

### Backend (`apps/api/tests`, pytest against real PostgreSQL; all are integration-level)

| Area | Files (test functions) |
|---|---|
| Auth and sessions | `test_auth.py` (12), `test_staging_safety.py` (17) |
| Isolation and authz | `test_access_isolation.py` (4), `test_person_pregnancy_authz.py` (6), `test_permissions.py` (9), `test_admin_membership.py` (4), `test_org_admin.py` (4), `test_org_admin_console.py` (9) |
| Identity / registration | `test_person_search_and_intake.py` (11), `test_shared_phone.py` (2), `test_episode_model.py` (10), `test_idempotency_concurrency.py` (5), **[WT]** `test_registration.py` (19) |
| Audit / DB grants | `test_audit.py` (4), `test_db_grants.py` (2) |
| Care (W2) | `test_transitions.py` (11), `test_care_records.py` (9), `test_care_api.py` (18), `test_records_api.py` (12), `test_next_step_api.py` (11), `test_public_urgent_help.py` (2), `test_sg2_acceptance.py` (6), `test_caregiver_access.py` (10), `test_caregiver_grants_api.py` (4), `test_handover.py` (4), `test_overview_summary.py` (6) |
| Files | `test_file_store.py` (9), `test_files_api.py` (9) |
| Messaging (W3) | `test_messaging_inbox.py` (18), `test_messaging_outbox.py` (17), `test_messaging_config.py` (4), `test_approved_content.py` (6) |

That is 255 test functions at HEAD. Parametrisation expands them to **425 executed cases**.

### Frontend (`apps/web/src`, vitest in the node environment; logic-only)
- Files: `api/client.test.ts` (13), `lib/attempts` (5), `attention` (4), `care` (7), `env` (3), `episodes` (5), `nav` (7), `outbox` (7), `records` (5), `urgent` (2), `worklist` (7), `locales` (2). That is 67 at HEAD.
- **[WT]** `lib/dating.test.ts` (8).
- **There are no component tests, no DOM environment, and no browser or E2E framework** (no Playwright, Cypress, Testing Library or jsdom).

## 6. Coverage of acceptance tests (AT) and pilot checks (P)

| AT / P | Automated evidence (passing) | Manual / staging / live | Overall |
|---|---|---|---|
| AT01 sessions | `test_auth.py` | Staging not run | Automated pass |
| AT02 isolation | `test_access_isolation.py`, `test_org_admin*.py` | Staging not run | Automated pass. **Note the admin defects** (self-grant, audit view) that the tests do not cover. |
| AT03 shared phone | `test_shared_phone.py`, `test_person_*` | — | Automated pass |
| AT04 audit integrity | `test_audit.py`, `test_db_grants.py` | — | Automated pass |
| AT05 repeatable foundation | Local fresh clone (SG1 report); CI | **Staging not run** | Not passed |
| AT06–AT10 | `test_sg2_acceptance.py` + module tests | **SG2.md not run** | API level only |
| AT28 patient / caregiver | Model-level `test_AT28_*` | Blocked: D07 | Not passed |
| AT11 real outbound | Fake provider only | **No provider** | Not passed (mock does not count) |
| AT12 retries / stale sends | `test_messaging_outbox.py` (two workers, crash → UNKNOWN, backoff, stale appointment) | Not run live | Simulated pass |
| AT13 inbound media / identity | `test_messaging_inbox.py` (dedupe, unlinked queue, link with check, media privacy, bad file) | Not run live | Simulated pass |
| AT14 audio and preferences | Preferences, opt-out tests | **No approved audio** (D08) | Not passed |
| AT30 durable jobs (SG5) | Worker lease and crash tests | — | Simulated pass (early) |
| P01 / P03 | Covered by AT02 / AT03 tests | Staging not run | Automated pass. P01's "one has no phone" case is affected by the search inner join (`GAPS` P2-13). |
| P02, P05, P08, P09, P10 | Mapped in `docs/delivery/test-scripts/SG2.md` | Not run | Automated only |
| P04 | Model level | Blocked: D07 | Not passed |
| P06, P07 | Simulated | **Not run on handsets** | Not passed |

## 7. Classification summary

1. **Tests that exist:**
   - 255 backend test functions (425 cases) plus 19 [WT].
   - 67 frontend cases plus 8 [WT].
   - Manual scripts `SG2.md` and `SG3.md`, and the SG1 report.
2. **Executed in this audit:** all of the automated tests above, plus migrations, mypy, ruff (WT), typecheck and build.
3. **Passed:** all automated backend and frontend tests at HEAD and WT (see §2). Migration upgrade.
4. **Failed:** migration downgrade to base. Historical CI failures on the fork (504 infrastructure error; one superseded main run).
5. **Absent:**
   - component, UI, browser and E2E tests
   - unit tests for `MetaCloudProvider`
   - tests for org-admin self-grant and cross-org audit visibility
   - tests for a delivery callback arriving before submit
   - load or performance tests
   - security scanning (SAST, dependency audit not re-run)
   - coverage measurement (no coverage tool configured)
6. **Cannot yet run (feature or environment missing):**
   - every staging script (no staging)
   - SG3 handset scripts and AT11 / AT14 (no provider, no approved templates or audio)
   - AT28 / P04 (D07)
   - pilot checks P11 onward (later weeks)

**Manually executed tests recorded in the repo:**
- The SG1 local run (`docs/delivery/evidence/SG1/local-run-48f6e0e.txt`) and one 1280 px screenshot.
- Commit messages and `progress.md` claim further "browser runs". No artifacts back these claims, so they are treated as unverified.

# UI verification matrix

_Generated from the campaign's evidence files (`evidence/results_*.json`); synthetic data only; local disposable database `matrisathi_verify`. Not a gate acceptance._

**Method.** A real browser: headless Microsoft Edge 158 driven over the Chrome DevTools Protocol by `apps/api/tests/e2e/campaign/browser/cdp_verify.mjs` (Node's built-in WebSocket; no new dependency). It loaded the **production build** (`vite build`, served by `vite preview` on 127.0.0.1:4173) against the live API. Clicks, typing, navigation, dialogs, IndexedDB, Cache Storage and the service worker are real. Screenshots are in `evidence/screenshots/`.

**Static-only items are marked so;** they are not counted as verified.

Overall browser result (final runs): **FAIL 4, PASS 46**. The 4 failures are D-05 (offline reload).

## Part A: UI walk-through (online) — PASS 33

| ID | Status | Area | Behaviour verified in the browser | Evidence |
|---|---|---|---|---|
| UI-A01 | PASS | login | login page renders with username and password | screenshots/A01-login.png |
| UI-A02 | PASS | login | wrong password shows an error and stays on the login page | screenshots/A02-login-error.png |
| UI-A03 | PASS | routing | a protected page without a session redirects to sign-in |  |
| UI-A04 | PASS | login | coordinator signs in through the UI | screenshots/A04-home.png |
| UI-A05 | PASS | navigation | navigation shows Week 1-5 pages (Today, Mothers, Children, Transfers, Field visits, Content) | DEVELOPMENT environment: synthetic data only. Not for real patients. / Skip to c… |
| UI-B01 | PASS | mothers | search by name finds the synthetic mother in the UI | screenshots/B01-search.png |
| UI-B02 | PASS | pregnancy record | pregnancy record opens with the mother's name and tabs | screenshots/B02-record.png |
| UI-B03 | PASS | pregnancy record | every record tab opens (registration, care, records, birth plan, birth and after, family, messages) | Registration, Visits & tasks, Reports & records, Birth plan, Birth and after, Fa… |
| UI-B04 | PASS | care | care tab shows the published placeholder plan, appointments and tasks from the API |  |
| UI-B05 | PASS | records | records tab shows the referral, report, prescription and observation created through the API | screenshots/B05-records.png |
| UI-C00 | PASS | registration | the wizard refuses to continue without the required 'How she came to us' and says so |  |
| UI-C01 | PASS | registration | a mother is registered end to end through the wizard UI (unknown age, no phone) | screenshots/C02-wizard-done.png |
| UI-C02 | PASS | registration | the UI-registered mother is persisted (API read-back) | HTTP 200 |
| UI-D01 | PASS | birth | nurse-capable coordinator records twins in the 'Birth and after' tab (placeholder names); two child links appear | screenshots/D01-birth-twins.png |
| UI-D02 | PASS | child | child page opens as its own record (care / follow-up / discharge tabs) | screenshots/D02-child.png |
| UI-D03 | PASS | child care | raw measurement recorded through the UI; the form states there is no interpretation | screenshots/D03-measurement.png |
| UI-D04 | PASS | roles | a coordinator sees that only a clinician can record a discharge (no discharge form offered) | screenshots/D04-coordinator-discharge.png |
| UI-E01 | PASS | roles | doctor signs in |  |
| UI-E02 | PASS | roles | doctor is offered 'Record discharge' on the child page | screenshots/E02-doctor-discharge.png |
| UI-E03 | PASS | roles | doctor is offered 'Approve a plan' on the child care tab | screenshots/E03-doctor-plan.png |
| UI-E04 | PASS | content | content page lists versions with lifecycle status | screenshots/E04-content.png |
| UI-F01 | PASS | transfers | facility A2 nurse signs in |  |
| UI-F02 | PASS | transfers | transfers page renders the incoming list | screenshots/F02-transfers.png |
| UI-F03 | PASS | isolation | direct URL to another facility's record shows a not-found state (no data) | screenshots/F03-direct-url-denied.png |
| UI-G01 | PASS | admin | org admin signs in |  |
| UI-G02 | PASS | admin | admin console lists staff and facilities | screenshots/G02-admin.png |
| UI-G03 | PASS | pages | /inbox renders without an error state | screenshots/UI-G03-inbox.png |
| UI-G04 | PASS | pages | /workload renders without an error state | screenshots/UI-G04-workload.png |
| UI-G05 | PASS | pages | /insights renders without an error state | screenshots/UI-G05-insights.png |
| UI-G06 | PASS | pages | /today renders without an error state | screenshots/UI-G06-today.png |
| UI-G07 | PASS | pages | /children renders without an error state | screenshots/UI-G07-children.png |
| UI-H01 | PASS | responsive | at 375px width the main pages have no horizontal page scroll | [["/today",true],["/mothers",true],["/children/d95e0856-3b96-4e7c-bfb1-63a335985… |
| UI-H02 | PASS | public | public urgent-help page renders without sign-in | screenshots/H02-urgent-help.png |

## Part P: offline preparation (online) — PASS 5

| ID | Status | Area | Behaviour verified in the browser | Evidence |
|---|---|---|---|---|
| UI-O01 | PASS | offline | ASHA signs in |  |
| UI-O02 | PASS | offline | service worker installed and controlling the page |  |
| UI-O03 | PASS | offline | service-worker cache holds only the app shell (no /api/ responses, no patient data) | 10 entries e.g. /, /index.html, /assets/FieldVisits-B4h0lOry.js, /assets/noto-sa… |
| UI-O04 | PASS | offline | the caseload of assigned visits is listed | screenshots/O04-field-visits-online.png |
| UI-O05 | PASS | offline | IndexedDB caseload copy is minimal (id, label, subject name, date, version) and keyed to one user | [{"owner":"bdf0f9e1-25ea-496c-a0a9-cdf3d73d134b","n":7,"keys":["contact_id","lab… |

## Part B: offline RELOAD with servers stopped — FAIL 4

| ID | Status | Area | Behaviour verified in the browser | Evidence |
|---|---|---|---|---|
| UI-O06 | FAIL | offline | with the web and API servers stopped, a reload of /field-visits is served from the service worker | screenshots/O06-offline-reload.png |
| UI-O07 | FAIL | offline | the app shows the offline state honestly |  |
| UI-O08 | FAIL | offline | an offline visit draft is created and stored in IndexedDB as 'pending' for this worker | [] |
| UI-O09 | FAIL | offline | after another offline reload the draft is still there | screenshots/O09-offline-draft-after-reload.png |

## Part N: offline on an already-open page (servers stopped, no reload) — PASS 4

| ID | Status | Area | Behaviour verified in the browser | Evidence |
|---|---|---|---|---|
| UI-N01 | PASS | offline | connectivity lost on an open page (no reload): the worker stays on Field visits | screenshots/N01-offline-open-page.png |
| UI-N02 | PASS | offline | the app shows the offline state honestly |  |
| UI-N03 | PASS | offline | an offline visit draft is created with no network and stored in IndexedDB (pending/failed) for this worker | [{"op":"ed51a45a-573d-4c25-9be2-2ea5cda31fea","owner":"bdf0f9e1-25ea-496c-a0a9-c… |
| UI-N04 | PASS | offline | the draft is shown with an honest not-sent state |  |

## Part C: reconnect, sync, sign-out, next user (final run, after the D-06 fix) — PASS 4

| ID | Status | Area | Behaviour verified in the browser | Evidence |
|---|---|---|---|---|
| UI-S01 | PASS | offline sync | on reconnect the draft is sent automatically and marked 'Sent' | [{"op":"ed51a45a-573d-4c25-9be2-2ea5cda31fea","owner":"bdf0f9e1-25ea-496c-a0a9-c… |
| UI-S02 | PASS | offline sync | 'Send now' again does not resend a synced draft; the server shows ONE completed visit | attempts before/after Send now=2/2 server=COMPLETED (server ledger count checked… |
| UI-S03 | PASS | offline | signing out with an unsent draft shows the warning, then deletes this user's local drafts | unsent=1 warned=true left=0 dialog="1 visit draft(s) on this phone were not sent… |
| UI-S04 | PASS | offline | the next user (ANM) on the same browser sees no drafts from the previous user | screenshots/S04-next-user.png |

## Not verified in a browser

| Item | Status | Why |
|---|---|---|
| Low-end Android phone (real device, Chrome for Android) | NOT TESTED | No device available; desktop Edge with a 375 px viewport is not a substitute for CPU/memory/storage limits |
| Offline reload of the app | FAIL (D-05) | The shell loads but the app shows the sign-in page |
| Every form and every tab action (e.g. each care-plan edit form, each transfer action button) | NOT TESTED in the browser | Exercised through the API only (see the traceability matrix); the browser covered navigation, rendering and representative forms |
| Content-send UI, audio upload UI | NOT TESTED | No UI path exercised; the API path for audio is covered by W5 content checks |
| Screen reader / keyboard-only accessibility | NOT TESTED | Out of scope for this campaign's tooling |
| Browsers other than Edge (Chromium) | NOT TESTED | Firefox/Safari not available |

# Defects and remediation

_Week 1–5 end-to-end verification campaign. Synthetic data only. The machine-readable copy is `evidence/defects.json`. Nothing is committed; every fix below is an uncommitted working-tree change awaiting human review._

## Summary

| ID | Severity | Area | Found by | Status | Decision needed? |
|---|---|---|---|---|---|
| D-01 | Low | Week 1: open a person or pregnancy by id | W1-I04 | **FIXED** (regression test added) | No |
| D-02 | Low | Week 2: pregnancy dating | X-R08 | **FIXED** (regression test added) | No |
| D-03 | Medium (privacy) | Week 1: people search by phone | X-P02 | **OPEN** | **Yes**: search API contract and logging policy |
| D-04 | Medium | Week 4: concurrent loss reports | X-C02 / X-C02b | **FIXED** (live re-check; the unit test is a smoke test only) | No |
| D-05 | High (functional) | Week 5: offline reload of the app | UI-O06–O09 | **OPEN** | **Yes**: offline session behaviour and device-data rules |
| D-06 | Medium (privacy, shared devices) | Week 5: sign-out during an in-flight sync | UI-S03 / UI-S04 (run 1) | **FIXED** (regression test added; browser re-run PASS) | No |

Fixes were made only where the defect was a routine, low-risk technical defect with a clear expected behaviour already set by an approved design or an existing rule. D-03 and D-05 touch privacy/logging policy and client authentication/device-data rules. Under the campaign rules those are **stop-and-ask** items, so they were left unfixed.

---

## D-01: a malformed id gives HTTP 500 (FIXED)

- **Reproduce:** `GET /api/v1/pregnancy-episodes/not-a-uuid`. The same happens with `GET /people/not-a-uuid` and with body ids in `POST /people` and `POST /pregnancy-episodes`.
- **Expected:** 404 "Not found", like every other router. No existence leak and no 500.
- **Actual (before):** 500, with a `ValueError` traceback in the server log.
- **Root cause:** `people.py` and `pregnancies.py` called `uuid.UUID()` on client input without the 404 guard that other routers use.
- **Fix:** added `parse_id()` in `apps/api/app/api/routers/pregnancies.py`, which returns 404 for a malformed id. It is used at the 6 call sites in `pregnancies.py` and `people.py`.
- **Regression:** `apps/api/tests/test_malformed_ids.py` has 4 tests. They **failed before the fix and pass after**. The person, pregnancy and shared-phone suites pass.

## D-02: dating accepts a future last menstrual period (FIXED)

- **Reproduce:** `POST /api/v1/pregnancy-episodes/{id}/dating` with an `lmp_date` 3 days in the future.
- **Expected:** 422 "last menstrual period cannot be in the future". This is the rule registration already applies (D16). The wording is unchanged, and no clinical rule was added.
- **Actual (before):** 201. The future LMP was stored as provisional dating.
- **Fix:** the `DatingIn` validator in `apps/api/app/schemas/care.py` now refuses `lmp_date > today`. The correction schema inherits this. A future EDD is still allowed.
- **Regression:** `tests/test_verification_regressions.py::test_D02...` **failed before the fix and passes after**. Live check X-R08 is PASS.

## D-03: phone numbers in the API access log (OPEN, needs a decision)

- **Reproduce:** `GET /api/v1/people?phone=+91…` (the people search). The uvicorn access log records the full query string.
- **Expected:** no phone numbers in logs.
- **Actual:** the searched phone number appears in the access log. There were 3 occurrences in this campaign, all synthetic numbers.
- **Root cause:** the search criteria are query parameters, and uvicorn logs request lines. This is pre-existing (known risk R-1).
- **Why not fixed:** any fix changes either the **search API contract** (for example, `POST /people/search` with a body, which the web client and tests would follow) or the **logging policy** (for example, an access-log filter or disabling the access log in production). Both are policy and design decisions for the tech lead.
- **Options for the decision:**
  1. Move the search to a POST body. This is clean, but it is an API contract change.
  2. Add a log filter that redacts `phone=` (and similar) query values. This is smaller, but a deny-list can miss new parameters.
  3. Disable the uvicorn access log in deployed environments and rely on the app's own structured, redacted logging.

## D-04: concurrent loss reports return HTTP 500 to the losers (FIXED)

- **Reproduce:** 3 simultaneous `POST /pregnancy-episodes/{id}/loss-reports` for the same subject.
- **Expected:** one report and one message pause. Every caller gets 201 (the winner) or 200 (the existing report).
- **Actual (before):** integrity held (one report, one pause), but the other callers got 500, with a traceback in the log.
- **Root cause:** the INSERT was flushed outside the `IntegrityError` guard, so the unique index `uq_loss_report_open_per_subject` fired at flush.
- **Fix:** in `apps/api/app/api/routers/birth.py` `_report_loss`, the insert now runs in a savepoint. On the unique-index conflict, the request returns the winning open report (200), as a repeated report already did.
- **Regression:**
  - `tests/test_verification_regressions.py::test_D04...` is a **smoke test only**. The in-process test client did not reproduce the race, and the test also passed before the fix.
  - **The real evidence is the live concurrent check X-C02b**, which ran 3 parallel requests released by a barrier against uvicorn. After the fix the codes were 200/200/201, with no 500 and 0 tracebacks in the API log (X-P03).

## D-05: offline reload shows the sign-in page (OPEN, needs a decision)

- **Reproduce (browser part B):**
  1. Sign in online as the ASHA and open `/field-visits`. Wait until the service worker controls the page.
  2. Stop the web and API servers and cut the network.
  3. Reload `/field-visits`.
- **Expected:** `OFFLINE_SYNC_DESIGN.md` says "The app must start after a reload without a network". The worker can then draft visits offline (AT20).
- **Actual:**
  - The service worker **does** serve the app shell.
  - But the app shows "Staff sign in" (`evidence/screenshots/O06-offline-reload.png`), so drafting is impossible until the network returns.
  - UI-O06–O09 FAIL.
- **Root cause:** `apps/web/src/App.tsx`, `SessionRoot`: `api.me().then(setStaffState).catch(() => setStaffState(null))` treats a **network failure** the same as **"not signed in"**.
- **What does work:** offline drafting on a page that was **already open** when connectivity dropped. UI-N01–N04 PASS: the worker stays on Field visits, sees the honest offline banner, saves a draft to IndexedDB, and sees it as not sent. Reconnect then syncs it once (UI-S01, UI-S02).
- **Why not fixed:**
  - To start the app offline, the client must trust a **locally kept signed-in identity** without asking the server.
  - That is a client authentication/session design change.
  - It also stores more about the user on the device, which falls under the device-data rules awaiting tech-lead approval (T016, R-2).
  - Both are stop-and-ask categories.
- **Options for the decision:**
  1. **Offline identity:**
     - Only a 401 from `/auth/me` means signed out. On a network error, use a minimal identity (staff id, display name, memberships) saved at sign-in and deleted at sign-out.
     - Offline, show only Field visits.
     - The server already re-checks authorization at sync (W5-V checks), so offline mode grants no server access.
     - Risk: anyone holding the unlocked device can draft as the last user.
  2. **Accept the limitation:**
     - Document that the Field visits page must be opened while online and kept open.
     - Change the design doc and AT20's expected result.
  3. **Offline unlock (PIN):** this is stronger but is a larger design and needs new UX.
- **Re-verification after a decision:** run `cdp_verify.mjs` parts P → (servers stopped) B → (servers restarted) C, or follow `MANUAL_VERIFICATION_CHECKLIST.md` §M-1.

## D-06: a sync in flight at sign-out writes the draft back (FIXED)

- **Reproduce (browser part C, run 1):**
  1. Draft a visit offline.
  2. Reconnect. The automatic sync starts.
  3. Sign out while the request is in flight, and accept the "drafts not sent" warning.
- **Expected:** all of this worker's drafts are deleted from the device, and the next user's browser holds none.
- **Actual (before):**
  - `clearOwner()` deleted the drafts, then the in-flight `syncOne()` finished and wrote the draft back as `synced`.
  - The draft holds the subject's name and the outcome note. It stayed in IndexedDB after sign-out and through the next user's session.
  - UI-S03 and UI-S04 FAIL (`evidence/results_browser_C_run1.json`). A post-run IndexedDB dump showed one leftover draft owned by the previous worker.
- **Root cause:** `apps/web/src/lib/offline/drafts.ts`: `syncOne()` recorded its result with `putDraft()`, an unconditional upsert.
- **Fix:**
  - Added `DraftStore.updateDraft()`. It writes only if the draft still exists.
  - In IndexedDB, the existence check (`getKey`) and the `put` happen in **one readwrite transaction**, so they cannot interleave with the sign-out deletion.
  - `syncOne()` uses it for both of its writes.
- **Regression:**
  - New test in `apps/web/src/lib/offline/drafts.test.ts`: "a sync still in flight at sign-out does not write the draft back (D-06)". It **failed before the fix and passes after**.
  - Web suite 157/157. `tsc --noEmit` clean.
  - Browser re-run with the rebuilt bundle: UI-S03 PASS (warned, left=0) and UI-S04 PASS. The post-run IndexedDB dump was empty.
- **Residual observation (not a defect, for UX review):** the sign-out warning counts drafts that are still "sending". If that send then succeeds, the warning said the draft "was not sent" although the server did apply it. This is safe, but the wording could be more precise.

## Harness issues (not application defects)

These were corrected in the campaign harness and are listed here for transparency:

- **Assumptions about API shapes that were wrong:**
  - the audit `limit` maximum;
  - the appointment family-report response type;
  - `expected_version` on local-contact verify;
  - enum names;
  - handover needing open work;
  - `facility_id` on templates;
  - the inbox field names.
- **Ordering:** the inbound STOP step was moved to last.
- **Browser tab and field labels.**
- **The UI-S02 criterion:** it expected `attempts == 1`, but a legitimate lost-response retry happened.
- **A stale API process:** it used the default file store. Count-only check: 0 files were written under `apps/api/.data`, and nothing was opened.
- **One discarded run:** a lint failure short-circuited the database reset. That run was not used.

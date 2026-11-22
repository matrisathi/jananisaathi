# Edge-case and failure tests

_Generated from the campaign's evidence files (`evidence/results_*.json`); synthetic data only; local disposable database `matrisathi_verify`. Not a gate acceptance._

Boundaries, invalid input, duplicates/idempotency, concurrency (real simultaneous requests released by a thread barrier against the live server), provider failures (fake provider in transient/unknown modes), webhook signature and ordering, offline/conflict paths and the network-loss paths in the browser.

## API — PASS 63

| ID | Status | Step | What was verified | Evidence (excerpt) |
|---|---|---|---|---|
| W1-G07 | PASS | idempotency | replay with the same Idempotency-Key returns the same record | HTTP 201 |
| W1-G12 | PASS | unknown | registration with unknown age, no phone and no LMP is accepted | HTTP 201 |
| W1-G13 | PASS | unknown | unknown facts stay unknown (no EDD, no invented age; pending DATING_UNKNOWN, NO_PHONE) |  |
| W1-G14 | PASS | validation | missing identity is refused with a useful 422 | HTTP 422 [{'type': 'value_error', 'loc': ['body'], 'msg': "Value error, give the mother's … |
| W1-G15 | PASS | validation | invalid phone refused; 422 never echoes submitted values | HTTP 422 [{'type': 'value_error', 'loc': ['body', 'identity', 'phone'], 'msg': 'Value erro… |
| W2-V02 | PASS | concurrency | a stale version is refused (409) |  |
| W2-F02 | PASS | validation | a non-PDF/JPEG/PNG upload is refused (415) | HTTP 415 Only PDF, JPEG and PNG files are accepted. |
| W2-I05 | PASS | validation | an unknown step is refused (404/422) | HTTP 404 Not found |
| W2-X03 | PASS | validation | UNCLEAR with instruction text is refused (422) | HTTP 422 [{'type': 'value_error', 'loc': ['body'], 'msg': 'Value error, an unclear instruc… |
| W2-E06 | PASS | validation | closing without a reason is refused (422) | HTTP 422 [{'type': 'value_error', 'loc': ['body'], 'msg': 'Value error, closing needs a re… |
| W2-W02 | PASS | validation | handover to someone who does not work here is refused | HTTP 422 The new owner must work at this facility. |
| W3-H03 | PASS | signature | a badly signed webhook is refused and changes nothing | HTTP 401 Invalid signature |
| W3-D02 | PASS | duplicate | a duplicate callback is harmless |  |
| W3-D03 | PASS | ordering | an older 'sent' arriving late never moves it backwards |  |
| W3-D04 | PASS | ordering | read advances it |  |
| W3-D05 | PASS | early callback | a callback for a not-yet-recorded id is held, not lost |  |
| W3-D06 | PASS | early callback | when the submission is recorded, the held status is applied | DELIVERED |
| W3-D07 | PASS | failed | a later 'failed' wins over delivered and is chased |  |
| W3-F01 | PASS | retry | a transient provider error leaves it QUEUED for retry with backoff | QUEUED/RETRYING/1 |
| W3-F02 | PASS | retry | after the maximum attempts it is FAILED (no endless retry) | FAILED attempts=5 |
| W3-F03 | PASS | unknown | no answer from the provider gives UNKNOWN, never resent | UNKNOWN sends=1 |
| W3-N01 | PASS | dedupe | a repeated inbound webhook creates one inbox item | 1 items |
| W4-B05 | PASS | idempotency | retry with the same key returns the same twins (200) |  |
| W4-B06 | PASS | duplicate | a second birth without the key is refused (409) |  |
| W4-B10 | PASS | correction | birth correction keeps the earlier event as history | HTTP 200 |
| W4-D04 | PASS | no metric | metric-like fields are not part of a discharge (ignored, never stored) |  |
| W4-D05 | PASS | correction | a correction supersedes and keeps the original |  |
| W4-L07 | PASS | duplicate | a repeated report returns the same open report (200), one pause |  |
| W4-F05 | PASS | idempotency | keyed contact create returns the same contact on retry |  |
| W4-T08 | PASS | duplicate | a second pending transfer for the same child is refused (409) |  |
| W4-T10 | PASS | dates | moved tasks keep their original due dates; now at A2 with the receiver as owner |  |
| W4-T12 | PASS | idempotency | accepting again is a no-op (200, same counts) |  |
| W5-P02 | PASS | no invention | no planned doses exist until a clinician approves a plan |  |
| W5-P04 | PASS | validation | a plan listing the same dose twice is refused (422) |  |
| W5-V02 | PASS | duplicate | recording the same dose again is refused (409) | HTTP 409 This dose is already recorded. Mark it in error first if it is wrong. |
| W5-V04 | PASS | unknown | an unknown dose stays unknown (no date, no evidence, nothing to verify) |  |
| W5-V08 | PASS | correction | marking a recorded dose in error keeps it and restores the planned dose (a stale version is refused first) | stale=409 err=200 |
| W5-M02 | PASS | validation | a weight in cm is refused (structural unit check only) |  |
| W5-M03 | PASS | validation | zero/negative values and future dates are refused |  |
| W5-M04 | PASS | validation | an implausible value (400 kg) is accepted: no clinical range check exists by design | HTTP 201 — recorded as observed; any range check would be a clinical rule (needs approval) |
| W5-M05 | PASS | correction | correction supersedes and keeps the original value |  |
| W5-S01 | PASS | idempotency | the same draft sent 3 times: applied once (1 ledger row, 1 measurement), replays flagged |  |
| W5-S02 | PASS | idempotency | same operation id with different content is refused (409) |  |
| W5-S04 | PASS | conflict | a draft based on a version changed online becomes a CONFLICT; the newer plan stands (not overwritten) | {'operation_id': '46c7dcf9-d066-45e6-a218-0ff87ed4f81c', 'result': 'CONFLICT', 'reason': '… |
| W5-S05 | PASS | conflict | an ASHA cannot see the conflict queue (403) |  |
| W5-S06 | PASS | conflict | the coordinator sees the held draft with both versions |  |
| W5-S09 | PASS | revalidation | membership revoked while offline: the draft is REJECTED at sync and nothing changes |  |
| W5-S10 | PASS | validation | a mother's visit cannot carry child measurements (422) |  |
| X-R08 | PASS | dates | an LMP in the future is refused (422) | HTTP 422 [{'type': 'value_error', 'loc': ['body'], 'msg': 'Value error, last menstrual per… |
| X-B01 | PASS | boundaries | 7 babies (above the 6 limit) and 0 babies are refused (422) |  |
| X-B02 | PASS | dates | a birth dated in the future, or a time without an exact date, is refused (422) |  |
| X-B03 | PASS | validation | a stillbirth cannot be given a child record/name (422) |  |
| X-B04 | PASS | dates | a discharge dated in the future is refused (422) |  |
| X-B05 | PASS | wrong subject | an episode id used as a child id is 404 (no cross-subject confusion) |  |
| X-B06 | PASS | size | an oversized registration draft is refused (413) | HTTP 413 This draft is too large to save. |
| X-B07 | PASS | webhook | a malformed, unsigned webhook body is refused without a 500 | HTTP 401 Invalid signature |
| X-B08 | PASS | webhook | a correctly signed webhook for an unknown channel is accepted and ignored (no 500) | HTTP 200 |
| X-C01 | PASS | registration | 3 simultaneous registrations with one Idempotency-Key create one record | [201, 201, 201] |
| X-C02 | PASS | loss | 3 simultaneous loss reports give one report and one pause (integrity) | [200, 200, 201] |
| X-C02b | PASS | loss | ...and every caller gets 201 or the existing report (200), never a 500 | [200, 200, 201] |
| X-C03 | PASS | offline sync | the same draft synced 3 times at once applies once (1 measurement) | [(200, 'APPLIED', True), (200, 'APPLIED', False), (200, 'APPLIED', True)] |
| X-C04 | PASS | transfer | two receivers accepting at once: one acceptance, the other sees ACCEPTED (no double move) | [200, 200] |
| X-P03 | PASS | server log | no unhandled exception (traceback) in the API log during the campaign | tracebacks=0 |

## Browser failure paths

| ID | Status | Behaviour | Evidence |
|---|---|---|---|
| UI-O06 | FAIL | with the web and API servers stopped, a reload of /field-visits is served from the service worker | screenshots/O06-offline-reload.png |
| UI-O07 | FAIL | the app shows the offline state honestly |  |
| UI-O08 | FAIL | an offline visit draft is created and stored in IndexedDB as 'pending' for this worker | [] |
| UI-O09 | FAIL | after another offline reload the draft is still there | screenshots/O09-offline-draft-after-reload.png |
| UI-N01 | PASS | connectivity lost on an open page (no reload): the worker stays on Field visits | screenshots/N01-offline-open-page.png |
| UI-N02 | PASS | the app shows the offline state honestly |  |
| UI-N03 | PASS | an offline visit draft is created with no network and stored in IndexedDB (pending/failed) for this worker | [{"op":"ed51a45a-573d-4c25-9be2-2ea5cda31fea","owner":"bdf0f9e1-25ea-496c-a0a9-cdf3d73d134… |
| UI-N04 | PASS | the draft is shown with an honest not-sent state |  |
| UI-S01 | PASS | on reconnect the draft is sent automatically and marked 'Sent' | [{"op":"ed51a45a-573d-4c25-9be2-2ea5cda31fea","owner":"bdf0f9e1-25ea-496c-a0a9-cdf3d73d134… |
| UI-S02 | PASS | 'Send now' again does not resend a synced draft; the server shows ONE completed visit | attempts before/after Send now=2/2 server=COMPLETED (server ledger count checked separatel… |
| UI-S03 | PASS | signing out with an unsent draft shows the warning, then deletes this user's local drafts | unsent=1 warned=true left=0 dialog="1 visit draft(s) on this phone were not sent. Signing … |
| UI-S04 | PASS | the next user (ANM) on the same browser sees no drafts from the previous user | screenshots/S04-next-user.png |

## Defects found by these tests

- **D-01** malformed ids gave 500 (now 404). **D-02** a future LMP was accepted by dating (now 422). **D-04** concurrent loss reports gave 500 to the losers (now 200 with the existing report). **D-06** sign-out raced with an in-flight sync (fixed). **D-05** offline reload shows sign-in (open). See `DEFECTS_AND_REMEDIATION.md`.

## Not tested

| Item | Status |
|---|---|
| Real provider outages / rate limits (live WhatsApp) | NOT TESTED — live provider prohibited |
| Database failover, disk full, process crash mid-transaction | NOT TESTED |
| Clock skew / time-zone changes on the device | NOT TESTED |
| Very large data volumes / load testing | NOT TESTED |

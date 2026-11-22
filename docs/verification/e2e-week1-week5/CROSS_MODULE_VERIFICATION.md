# Cross-module verification

_Generated from the campaign's evidence files (`evidence/results_*.json`); synthetic data only; local disposable database `matrisathi_verify`. Not a gate acceptance._

Chains that cross module boundaries, run on the same synthetic subjects end to end.

| Chain | Modules | Check(s) | Status |
|---|---|---|---|
| Registration → care plan → reminder queued → worker sends (fake provider) → signed delivery callback → message history | Wk1 registration, Wk2 care plan, Wk3 messaging | X-M01 | PASS |
| Birth → child plan → loss report pauses messages → transfer → receiver sees plan; pause still applies | Wk4 birth/loss/transfer, Wk5 child care, Wk3 outbox | X-M02, X-M04 | PASS |
| Transfer → sending facility loses access | Wk4 transfer, Wk1 isolation | X-M03 | PASS |
| Offline draft (API and browser) → sync → child measurement history | Wk5 offline, Wk5 child care | X-M05, UI-S01, UI-S02 | PASS |
| Missed postnatal contact → owner's worklist task | Wk4 follow-up, Wk2 tasks | X-M06 | PASS |
| Week 4–5 data in Week 1 overview | Wk1 overview, Wk4–5 | X-M07 | PASS |
| Sign-out → device data cleared → next user | Wk1 session, Wk5 offline | UI-S03, UI-S04 | PASS (after D-06 fix) |

## All cross-module checks — PASS 16

| ID | Status | Step | What was verified | Evidence (excerpt) |
|---|---|---|---|---|
| W4-L01 | PASS | subjects | queued messages carry their subject (PREGNANCY / MOTHER / CHILD / CHILD) | {'preg': 'PREGNANCY', 'mom': 'MOTHER', 'a': 'CHILD', 'b': 'CHILD'} |
| W4-L03 | PASS | scope | only twin A's message is BLOCKED; pregnancy, mother and twin B stay QUEUED | {'preg': 'QUEUED', 'mom': 'QUEUED', 'a': 'BLOCKED', 'b': 'QUEUED'} |
| W4-L05 | PASS | send-time check | a raced/retried message about twin A is blocked inside the send transaction |  |
| W4-L06 | PASS | enqueue | queueing anything new about twin A is refused (409) | HTTP 409 Messages about this are paused after a reported loss. |
| W5-E01 | PASS | close | nurse cannot close the pregnancy record (403) |  |
| W5-E02 | PASS | close | doctor closes it; the child is unaffected; open maternal tasks are not silently closed | HTTP 200 |
| W5-E03 | PASS | close | closing twice is refused (409) |  |
| W5-E04 | PASS | child | after closure the child's care, measurements, doses and contacts all keep working | [200, 201, 201, 201] |
| W5-E05 | PASS | close | a closed pregnancy record accepts no new birth (409) | HTTP 409 This pregnancy record is closed. |
| X-M01 | PASS | registration->plan->reminder->worker->ca… | a registered mother's plan reminder is queued, sent (simulated) and marked delivered; history shows it |  |
| X-M02 | PASS | birth->plan->loss pause->transfer | after transfer the receiver sees the child's plan and doses; the loss pause still applies |  |
| X-M03 | PASS | transfer->access | the sending facility can no longer open the child's care |  |
| X-M04 | PASS | pause follows the subject | the receiving facility also cannot queue messages about the paused child (409) | HTTP 409 Messages about this are paused after a reported loss. |
| X-M05 | PASS | offline sync->child record | measurements synced from offline drafts appear in the child's care history |  |
| X-M06 | PASS | follow-up->worklist | missed postnatal contacts reach the owner's worklist as MISSED_CONTACT tasks |  |
| X-M07 | PASS | overview | overview summary still loads with Week 4-5 data (child tasks included) | HTTP 200 |

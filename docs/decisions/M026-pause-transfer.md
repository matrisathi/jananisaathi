# M026: Message pause after a reported loss, and transfer with an accept step

**Task:** W4-A2 (M026, T015). **Status:** implemented at risk on branch `w4/sg4-sg5-part1` (2026-11-21); **awaiting human review** (tech lead: concurrency; doctor: outcome communication, M031).
**Decided by the developer on 2026-11-21:** the "subject-tagged pause" option (below). The alternatives were "pause everything for the mother" and "pause only reminders".

## 1. Message pause (F026, AT17)

### Subjects
Every outbox message now records **what it is about**, separately from who receives it (always a person's phone):

| `subject_kind` | Meaning | Set by |
|---|---|---|
| `PREGNANCY` | The pregnancy itself (antenatal reminders) | Appointment reminders (default when an appointment is linked). The migration back-fills existing appointment-linked rows |
| `MOTHER` | The mother's own care (postnatal contacts, staff replies) | Inbox replies; mother follow-up contacts; everything else by default |
| `CHILD` | One child | Newborn/child follow-up contact reminders (`subject_child_id`) |

### Pauses
`message_pause` names exactly one subject: a pregnancy episode or one child. There is at most one active pause per subject (a partial unique index).

| When | What happens | Where |
|---|---|---|
| A loss is reported, or a stillbirth is recorded at birth | In the **same transaction**: every `QUEUED` message about that subject is locked (`FOR UPDATE`) and set to `BLOCKED / PAUSED_AFTER_LOSS` | `message_pause.start_pause` |
| Queueing a new message | Refused if its subject is paused | `outbox.enqueue_template` |
| **Final send** | The pause is checked first in `check_at_send_time`, inside the worker's locked transaction, before the row becomes `SENDING`. Retries, deferred messages and rows queued in a race are all blocked here | `outbox.process` → `check_at_send_time` |
| Already `SENDING` or `SUBMITTED` | Cannot be recalled from the provider. They are **counted** as `in_flight_count` on the pause and shown to staff | `start_pause` |
| Lifted by a clinician | Only future messages are allowed. Paused messages stay `BLOCKED`; nothing is re-queued automatically | `POST /message-pauses/{id}/lift` |

### Rules
- **Not affected:**
  - messages about the mother's own care (`MOTHER`);
  - messages about another child (a twin).
- **Messages to chase:** paused messages are **not** listed as failures (no "call instead" task, no resend button).
- **Repeated reports:** a repeated loss report for the same subject returns the open report (HTTP 200) and re-applies the pause. It never creates a second report, and never leaves a message unpaused.
- **Confirmation:** a clinician confirms (or does not confirm) the outcome and its source. Confirmation does **not** lift the pause; lifting is a separate clinician decision with a reason.

### Concurrency cases
1. **Pause commits before the worker locks the row:** the worker sees `BLOCKED` and does nothing.
2. **Worker locks and moves the row to `SENDING` first:** the pause's `FOR UPDATE` waits. After the worker commits, the row no longer matches `QUEUED`, so it is counted as in flight.
3. **A message is queued concurrently with the report, before the report commits:** the enqueue check cannot see the uncommitted pause, but the send-time check blocks it.
4. **Transient provider error during a pause:** the row returns to `QUEUED`. The next attempt is blocked at send time.

**Tested:** cases 1, 2 (via a `SENDING` row) and 4 (a `RETRYING` row) are tested in `tests/test_sg4_birth.py`. Case 3 is covered by the same send-time test.

### Still open (human decisions)
- Approved wording of any message after a loss (**M031**). None is sent by the app.
- Whether any `MOTHER` purposes should also pause after a loss. Currently none do.

## 2. Transfer with an accept step (F027, AT18)

- **Scope:** a transfer moves one subject (the mother's episode, or one child) to a **named receiving owner** at **another facility of the same organisation**. Cross-organisation transfer is refused: it would need a sharing policy (P-A/P-B), so it is not built.
- **Until accepted:**
  - the sending facility keeps the record and every open task;
  - the receiving side sees only the request: the subject's name, from where, and open-task count;
  - at most one transfer can be pending per subject (a partial unique index).
- **Who accepts:**
  - the named receiving owner, or
  - a member of the receiving facility with `REQUEST_TRANSFER`.

  Their live membership is checked. An ASHA who is not the named owner cannot accept.
- **What acceptance does,** in one transaction with the transfer row locked:
  - moves open tasks for the subject to the receiving facility and owner (`NEW` becomes `ASSIGNED`);
  - moves planned follow-up contacts;
  - for a mother, also moves open appointments and open referrals;
  - moves the subject's facility (and the person's registering facility).

  **Dates, sources, closed work and history are not changed.** Accepting again is a no-op.
- **Decline or cancel:** nothing moves (no silent closure).
- **Separate transfers:** mother and child transfer separately. A twin's transfer does not move the sibling.
- **Concurrency:** accept, decline and cancel lock the transfer row and use `expected_version`. Acceptance re-checks that the receiving owner is still active and a member there.

## 3. Edge cases listed for review
- A loss is reported while a transfer is pending: the pause is independent of facility and stays with the subject.
- A child's loss after the child was transferred: the pause applies wherever the child's messages are queued.
- The receiving owner is disabled after the request: acceptance is refused (409).
- Historical audit rows are recorded at the facility where the action happened. After a transfer, the sending organisation's admin keeps seeing the earlier events (same organisation only).

# Offline field drafts and sync: design

**Scope:** W5-A1 and W5-B2 (M033, M036; F033, T016; AT20).
**Decision (user, 2026-11-21):**
- no new dependency: a hand-written service worker plus IndexedDB;
- drafts are deleted on sign-out, after a warning if any are unsent.

**Status:** implemented and tested at risk. The tech lead approves device and data rules (T016). The low-end Android device test (W5-B4) has **not** been run.

## 1. What may be done offline
Only **completing a visit already assigned to the worker** (a planned or missed follow-up contact):
- the visit date;
- how the visit happened;
- an outcome note;
- for a child's visit, raw measurements (weight, length/height, head circumference, MUAC) with units.

**Never offline:** clinical plan changes, discharge, and any other write (T016).

## 2. What is stored on the device
| Store | Content | Why | Cleared |
|---|---|---|---|
| Service worker cache `matrisathi-shell-v1` | App shell only (HTML, content-hashed JS/CSS, fonts, icons) | The app must start after a reload without a network | Replaced on a new worker version |
| IndexedDB `matrisathi-field` / `caseload` | Per signed-in user: contact id, label, subject name, planned date, version | To pick the visit to draft while offline | On sign-out |
| IndexedDB `matrisathi-field` / `drafts` | Per signed-in user: operation ID, contact snapshot (above), drafted fields, state, attempts, last result code | The draft itself | On sign-out (after a warning if any are unsent), or when the worker removes it |

**Never stored:**
- **API responses:** the worker never caches them (`/api/` and other origins are bypassed).
- **Medical records:** none are replicated. The caseload holds a name and a visit label only.
- **Credentials:** the session cookie is httpOnly and never touches script.

**Other users:** drafts are keyed to the staff ID and listed only for that ID. Another user who signs in on the same browser never sees them.

## 3. Draft lifecycle (client)
| State | Meaning |
|---|---|
| `pending` | Saved on the phone. **Not in the record.** The screen says so |
| `sending` | A request is in flight |
| `failed` | Network error or a server error. Retried automatically on reconnect, or with **Retry** (same operation ID) |
| `synced` | Server result `APPLIED` (also on a replay) |
| `conflict` | Server result `CONFLICT`. The reason is shown; an authorised person decides |
| `rejected` | Server result `REJECTED` (not assigned, no longer a member, or role). Not retried |

- **Frozen after sending:** a draft is editable only before its first send attempt. After that, its content is fixed, because changing it could change what an operation ID means. To change it, the worker discards the draft and creates a new one.
- **When drafts are sent:** automatically when the browser goes back online, with **Send now**, or with **Retry** for one draft.

## 4. Server contract: `POST /api/v1/sync/visit-drafts`
```
{ operation_id (UUID, made once on the phone), contact_id, base_version,
  completed_on, completion_source, outcome_note, measurements[], drafted_at }
```
The server handles a draft in these steps:
1. **Lock** the contact row (`FOR UPDATE`).
2. **Replay check:**
   - If `sync_operation` already has this operation ID, return the stored result with `replayed: true`. Nothing changes.
   - A different user gets 404.
   - Different content under the same ID gets 409.
3. **Re-check authorization now:**
   - live membership at the contact's facility;
   - `MANAGE_FOLLOW_UP`;
   - the caller is the owner or backup.

   If any check fails: `REJECTED` (reason stored and audited as DENIED).
4. **Check for a stale draft:** if the contact's `version` ≠ `base_version`, or the contact is closed, the result is `CONFLICT`. The draft is stored in `sync_conflict` and **the contact is not changed**.
5. **Apply:**
   - complete the contact;
   - add each measurement (child visits only) with `sync_operation_id`;
   - record `APPLIED`.

**Guarantees:**
- The ledger insert and the change commit in one transaction.
- Two concurrent requests with the same ID serialise on the contact lock, so the second sees the ledger row and replays.

**Conflict resolution:**
- `GET /sync/conflicts?facility_id=` and `POST /sync/conflicts/{id}/resolve` with `APPLY_TO_CURRENT` (only if the contact is still open) or `DISCARD`.
- Both need `RESOLVE_SYNC_CONFLICT` (coordinator, doctor, nurse, ANM) at the contact's facility.
- The original draft is kept with its status.

## 5. Sign-out
`signOut` (App.tsx) runs these steps:
1. List this user's drafts.
2. If any are pending, sending or failed, show a confirmation that names the count and says signing out deletes them. **Cancel** keeps the user signed in so they can send first.
3. Delete all this user's drafts and the caseload copy.
4. Sign out.

**Known exceptions:**
- **Session expiry:** drafts are not deleted. They stay for the same user only and are sent after sign-in. This is accepted so no unsent work is lost silently.
- **Device storage:** IndexedDB is not encrypted beyond the device's own protection. Accepting this needs tech-lead approval (T016: "approved device").

## 6. Evidence
| Check | Where | Result |
|---|---|---|
| Server: replay ×3 gives one visit, one measurement, one ledger row | `test_sg5_child_care.py::test_AT20_replaying_the_same_draft…` | Pass |
| Server: stale base version gives a conflict and the newer plan stands; authorised resolution | `…stale_draft_is_a_conflict…` | Pass |
| Server: unassigned worker and revoked membership are rejected | `…only_the_assigned_worker…` | Pass |
| Client: offline → failed → reconnect twice gives one server record | `drafts.test.ts` | Pass |
| Client: lost response, retry with the same ID | `drafts.test.ts` | Pass |
| Client: drafts per user; cleared on sign-out; frozen after send | `drafts.test.ts` | Pass |
| Live: draft synced twice against the running API gives one visit and one measurement | `tests/e2e/run_e2e_demo.py` step 14–16 | See `WEEK5_TEST_EVIDENCE.md` |
| Browser offline reload with a real service worker on a low-end Android | — | **Not run** (no device or browser automation available) |

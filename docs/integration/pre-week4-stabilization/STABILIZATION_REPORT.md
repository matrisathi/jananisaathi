# Pre-Week-4 stabilization report (F1–F5)

**Branch:** `integration/w1-w3-consolidation`, working tree on top of `7012a9f`
**Status:**
- uncommitted, not pushed;
- no migration;
- no Week 4–5 work;
- no clinical rule changed.

**Findings source:** `docs/integration/INDEPENDENT_INTEGRATION_REVIEW.md` §4.
**Evidence:** `TEST_EVIDENCE.md`. **File-level detail:** `CHANGE_INVENTORY.md`.

## Summary
| # | Finding | Fixed | Tested | Not tested | Remaining policy | Human review |
|---|---|---|---|---|---|---|
| F1 | No regression tests for org-scoped trends and registration audit | **Yes** (tests added; the scoping code already existed) | **Yes** (DB) | CI; staging | P-B (cross-org refusals stay unscoped; pinned as characterization) | Peer |
| F2 | Draft read, list and update unaudited; discard unscoped | **Yes** | **Yes** (DB, with a canary that fails before the fix) | Browser flow | — | Tech lead (auth boundary) |
| F3 | Disabled staff could be put on a care team | **Yes** | **Yes** (DB, with canary) | Web picker contents | Role mapping per M008 (unchanged) | Tech lead |
| F4 | 422 responses echoed patient name and ABHA id | **Yes** | **Yes** (no-DB + DB; canary: the old handler leaks in 9 of 10 shapes) | Uvicorn access-log query strings (R1, out of scope) | — | Tech lead + frontend peer (422 contract) |
| F5 | Hand-maintained list of database-opening scripts | **Yes**: a scan now checks the list is complete | **Yes** (with a canary script) | Scripts that connect via helpers (R3) | — | Peer |

## F1: organisation-scoped regression tests
**Fixed:**
- Orgs A and B (plus a second facility A2 in org A) each have staff and an org admin. The tests cover:
  - **trends:** each coordinator sees only their own organisation's numbers. The `overview_trends` event carries the caller's org and facility and appears only in that org's admin view.
  - **registration:** `registration.create` and `registration.read` are scoped to the facility's organisation that the server authorized. An `organization_id` added to the request body is ignored.
  - **refusals:**
    - another org's attempts are refused with 404 and left unscoped (current policy);
    - a same-org attempt from another facility is scoped to that org and visible to its admin only.
  - **audit view:** an admin cannot open another org's audit (404).

**Not changed:** the scoping code itself was already correct; F1 was a test gap.

## F2: draft audit coverage
**Fixed:**
- **Events:** `registration.draft_read`, `draft_list` (count only), `draft_update` and `draft_discard` are now recorded through the existing `audit_service`, together with the existing `draft_save`. Each is attributed to the signed-in actor and scoped from the draft's facility on the server.
- **Privacy:** no label, answers or identifiers go into audit metadata. A test checks that synthetic name, ABHA and address values are absent.
- **Refusals:**
  - a non-author (same org) gets 404 + DENIED `not_author`, visible to that org's admin;
  - another org gets 404 + DENIED, unscoped;
  - an author who left the facility gets 404 + DENIED `not_authorized`;
  - an update without `REGISTER_MOTHER` gets 403 + DENIED.
- **Admin visibility:** follows the existing org audit view. No new audit mechanism.

## F3: disabled staff assignment
**Fixed:**
- Each assignee must be an **active account** with a **live membership at the episode's facility** in a **fitting role**. Otherwise the request gets 422 with the existing wording, so it does not reveal that the account is disabled.
- This applies at registration and when the care team is changed later.

**Tested:**
- active ASHA (accepted);
- disabled account at registration, and at a later change (the existing team is kept);
- other facility, same org;
- other org;
- wrong role;
- revoked membership;
- unknown id;
- outsiders (404) and a member without `REGISTER_MOTHER` (403).

**Unchanged:** account provisioning policy.

## F4: patient data in validation errors
**Fixed:**
- **`input`:** the 422 handler never echoes it, at any location. The key stays, with the `[redacted]` marker.
- **Kept, because it is useful:**
  - `loc`;
  - `type`;
  - `msg` (pydantic's or our validators' fixed explanations, e.g. "age: date of birth must be empty for this age option");
  - numeric and boolean `ctx`;
  - the schema's `expected` choices and `pattern`.
- **Messages that quote input:**
  - pydantic messages that quote input (UUID parsing) get fixed wording;
  - any message containing a submitted free-text value is replaced by "Invalid value".
- **Logging:** validation failures that are server bugs (a response model or in-endpoint model) are logged with the route template and `loc:type` only, and return a plain 500. Previously the default traceback text included `input_value=…`. The 422 path logs nothing.

**Tested:**
- 10 payload shapes, including nested and model-level errors, with synthetic name, ABHA, phone, address, village, PIN, emergency contact, RCH, hospital number, DOB, LMP and a clinical note;
- response bodies, `caplog` and stdout/stderr are checked;
- the real endpoint was also tested with a signed-in coordinator on the test DB.

## F5: database script guard maintenance
**Fixed:**
- **New test:** an AST-based scan of every runnable module. It finds any that can open a database and requires that each:
  - calls `check_entry_point_settings` / `check_runtime_settings`;
  - is listed in `ENTRY_POINTS`, so the existing subprocess refusal tests exercise it.
- **Unchanged:** `ENTRY_POINTS` stays hand-written, because each entry needs its own command line. The test now guarantees it is complete. The guard itself and every fail-closed check are unchanged.

**Tested:**
- detector tests on synthetic sources;
- a discovery sanity check;
- a canary: a temporary unguarded script fails the test with both messages, and the script was then removed.

## What was not done
- No commit, push, merge, branch, worktree or new folder.
- No migration, model or frontend change.
- No access to the shared database, staging or production.
- The PRIVACY-01 photo was not touched.
- No Week 4 work.
- **CI not run** (needs a push).
- **No browser check** of the registration wizard or the team picker.

## Next action
Review (see `REMAINING_RISKS.md` §3), then approve a commit of this patch on `integration/w1-w3-consolidation`.

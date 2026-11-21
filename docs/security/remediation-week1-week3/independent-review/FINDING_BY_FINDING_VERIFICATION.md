# Finding-by-finding verification

**Classifications used:** Verified · Verified with limitations · Not verified · Failed verification · Blocked.

**Evidence labels:**

| Label | Meaning |
|---|---|
| **[S]** | Static code reading in this review (file:line refers to the worktree as reviewed) |
| **[X]** | Executed in this review, with no database (parser/dialect snippets; the 80 non-DB tests) |
| **[R]** | Reported by the second, blind reviewer agent and **re-checked** by me |
| **[C]** | Claim by the remediation author, **not re-verified** (DB-backed execution is blocked by this review's no-migration rule) |

**Independence caveat:** the primary reviewer is the same AI agent that wrote the remediation. To offset that, a separate agent reviewed the code without seeing the remediation docs. Every one of its findings below was re-checked before inclusion. One of its claims was **refuted** (see §2).

---

## SECURITY-01: admin self-grant → **Verified with limitations**

| # | Question | Answer | Evidence |
|---|---|---|---|
| 1 | Can an admin grant themselves membership in another facility or organisation? | **No, directly.** Self-target → 403 at any facility of the admin's org. Other orgs' facilities → 404 before that. | [S] `admin.py:87-107` (`_refuse_own_access_change`), called at `:261`; `_facility_in_org` → `require_org_admin` `:73-78`. [C] tests `test_admin_cannot_grant_themselves…`, `…another_organisation` |
| 2 | Can an admin give themselves a higher role? | **No** | [S] `admin.py:286`, check on `old.staff_user_id` |
| 3 | Can an admin target a disabled account? | **Grant: no** (409, `:262`). **Role change: yes.** `change_role` does not check `StaffUser.active`. Low impact: disabled accounts cannot sign in (`deps.get_current_staff`), and no API re-enables accounts (searched all `admin.py`/`auth.py` POST routes). | [S] |
| 4 | Enforced server-side? | Yes. There is no frontend change; the check is in the router. | [S] |
| 5 | Are membership and role changes audited? | Yes, SUCCESS events for grant, change_role and revoke, scoped to the org. | [S] `admin.py` `_audit` calls; scope via `require_org_admin` → `deps.py:113` |
| 6 | Are denials audited without exposing sensitive data? | Yes. The metadata is `reason` and `facility_id`; the view exposes only `reason`. | [S] `admin.py:96-105`, `_SAFE_AUDIT_DETAIL_KEYS` |
| 7–8 | Alternative path to the same harm? | **Yes, policy-dependent.** `POST /api/v1/staff` creates an account **with an admin-chosen password and a membership of any role** in one call. The admin can sign in as it and read records. Same for `grant_membership` to any account whose password the admin knows. Not covered by any test. | [S] `admin.py` `create_staff` (`:202` on) + `StaffCreate.password`; [R] confirmed |
| 9 | Cross-facility and cross-org boundaries? | Preserved for the admin's routes (404). A grant **target** may be any staff account system-wide (pre-existing open policy O6). | [S] |
| 10 | Membership removal? | Self-revocation is allowed (only reduces access). Cross-org revoke → 404. | [S] `:305-320` |

**Admins granting each other access.** Two admins of the same org can grant each other memberships. Each action is audited with the actor. This is **policy-dependent, not a code defect**: no two-person rule exists in the approved spec. Combined with the second-account path (#7–8), the fix stops the *direct* self-grant but does **not** guarantee F004 ("admin gives no record access") against a determined admin. The remediation documented both as policy items. This review rates the second-account path **Medium** and policy-dependent, because it defeats the intent of the fix with one API call.

**Additional observation (Low, introduced).** The new 409 for a disabled target adds a "disabled" bit to an existence probe on arbitrary staff UUIDs. The 404 vs 201 existence probe already existed. Admin-only.

---

## SECURITY-02: cross-org audit leakage → **Verified with limitations**

| # | Property | Result | Evidence |
|---|---|---|---|
| 1 | Scope comes from the authorized access context | Yes. Recorded only after a *successful* `require_facility_membership`, `roles_at_facility` (non-empty) or `require_org_admin`. | [S] `deps.py:78,87,113,130` |
| 2–3 | Cannot be spoofed by request parameters or a client org id | Yes. The audit view takes the org from the path and requires `require_org_admin` for it. Unknown query params are ignored. Scope helpers only record facilities the caller is an active member of. | [S] `admin.py:348-353`; [C] `test_another_organisations_id_is_refused` |
| 4 | Facility recorded | Yes. Cleared when two facilities, or two orgs, are proved. | [S] `audit_service.py:62` |
| 5 | Unscoped records never exposed | Yes. `WHERE organization_id = :org` excludes NULL. | [S] `admin.py:353` |
| 6 | Context reset reliably | Yes. A pure ASGI middleware sets an empty scope with a token and resets it in `finally`. | [S] `audit_service.py:30-44`, `main.py:33` |
| 7 | No leak between concurrent requests | Yes. Each request task and each sync endpoint call runs in its own copied context. No authorization helper is used via `Depends` (0 matches). | [S]; [X] grep |
| 8 | No leak between sequential requests | Yes, given the middleware. Without it, a scope set on the driving thread **does** propagate: [X] an anyio blocking portal, as used by `TestClient`, saw a value set on the caller thread. | [X] snippet output `SET-ON-CALLER-THREAD` |
| 9–11 | Filters, pagination, `has_more` | They only narrow the org-filtered set; `has_more` = `len(rows) > limit` over that set. | [S] `admin.py:355-385` |
| 12 | Database-enforced boundary? | **No.** Query-level only; there is no row-level security. Defence in depth is absent, but the remediation did not claim it. | [S] |
| 13 | Alternate endpoint? | None. `AuditEvent` is read only in `admin.py`. | [X] grep |
| 14 | Historical rows | NULL and hidden from every org (fail-closed). No backfill. A downgrade drops the attribution columns irreversibly. | [S] `f3a8c2d1e7b4` |
| 15 | Denied-access recording | No leakage found. **Completeness regressions (Medium, introduced):** see below. | [S] + [R] |

**Completeness regressions.** These events are now recorded with `organization_id = NULL` and are therefore invisible in every org view. Before the fix they were visible through the actor's membership.
- **Inbox actions:** read, media playback of mothers' photos and voice notes, link, assign, reply, close. `inbox.py` authorizes through `visible_membership` / `find_active_membership` (`inbox.py:94-115`), which record no scope. [S] [R]
- **`people.search`:** authorized across all of the caller's facilities. [S]
- **Successful cross-org caregiver grants:** subject and grantee checks in two orgs → ambiguous → unscoped (`caregivers.py:58-72`, both called in `create_grant`). Requires a staff member with memberships in both orgs. [S] [R]
- **Denials of a member probing another facility,** including facilities in the *same* org that they do not belong to. Before the fix these appeared in the org view.

None of these leak data across orgs. They **reduce the audit trail an org admin can see**, and the remediation docs did not mention the inbox, search or caregiver cases. Whether a denied cross-org attempt should be shown to the *target* org remains a policy question; do not restore actor-based visibility.

---

## SECURITY-03: fail-closed configuration → **Failed verification** (partially fixed)

| # | Property | Result | Evidence |
|---|---|---|---|
| 1–3 | No silent default; missing or unsupported ENV refused | **Yes** | [S] `config.py` `env = ""`; `startup_checks.py:60-67`; [X] 39 config tests pass |
| 4–5 | Development requires a local DB; remote rejected | **Yes, for ordinary URLs** | [S] `:51-57,70-82`; [X] |
| 6 | Cannot be trivially bypassed | **FAILED.** The check reads `make_url(url).host`, but the psycopg dialect lets query parameters override the target. See below. | [X] dialect snippet |
| 7 | Checks run before sensitive operations | Yes, for the API (`main.py:27`, at import) | [S] |
| 8 | Worker enforces independently | Yes (`messaging_worker.py:35`) | [S]; [X] test |
| 9 | Every relevant script enforces it | **FAILED.** `seed_dev.py` has **no** check (it creates accounts with the committed password whenever ENV=development, and prints it). `seed_placeholder_template.py`, `setup_messaging_sandbox.py` and `load_approved_content.py` check only the ENV **name**, so `development` passes with a remote DB. | [S] `seed_dev.py:34-39,74-76`; script guard lines `:37`, `:74`, `:241` |
| 10 | CI sets ENV explicitly | Yes (`ci.yml` migrate step; `conftest.py`) | [S] |
| 11–12 | Staging and production requirements explicit | Yes (unchanged checks; production additionally forbids placeholder templates) | [S] |
| 13 | No bypass through another entry point | **FAILED.** `alembic/env.py` runs no startup check. With the developer's current configuration (development + shared remote DB), `alembic upgrade/downgrade` still targets the shared DB. `0002.resolve_app_role_password` accepts the committed app-role password under development. | [S] `alembic/env.py:4-29`; `0002:40-47` |
| 14–15 | No secrets in messages; no credentials printed | Yes for new messages (setting names only; unknown ENV not echoed). Pre-existing messages in `0002:47` and `seed_dev:43` echo the ENV value (not a secret). | [S]; [X] tests |

**Bypass evidence [X].** No connection was made: `make_url` and `PGDialect_psycopg().create_connect_args` only. `local_check` is the remediation's `_db_host_is_local`.

```
local_check=True   parsed_host=localhost  connect_kwargs={'host': 'remote.example.invalid', 'port': 5433}   # …@localhost:5433/db?host=remote…
local_check=True   parsed_host=localhost  connect_kwargs={'host': 'localhost', 'hostaddr': '203.0.113.7'}  # ?hostaddr=
local_check=True   parsed_host=None       connect_kwargs={'host': 'remote.example.invalid'}                # …@/db?host=remote…
local_check=True   parsed_host=localhost  connect_kwargs={'host': 'localhost', 'service': 'shared'}        # ?service= (pg_service.conf)
local_check=True   parsed_host=None       connect_kwargs={}                                                # hostless → libpq uses PGHOST
```

**Why "Failed".** Audit P0-5 explicitly named the risk that "dev seeds and guards keyed on ENV would act on shared data". The API and worker are fixed. The migrations, the dev seed and the content scripts still act on a remote DB under `ENV=development`. The remediation's "FIXED AND VERIFIED" status and its matrix row "content scripts … Refuse" overstate the fix: they refuse only for missing, unknown or production ENV, not for development + remote DB. Severity **Medium**. Exploitation is not adversarial; it is the same accidental-misconfiguration class the finding was about.

---

## RELIABILITY-01: early delivery callback → **Verified with limitations**

| # | Property | Result | Evidence |
|---|---|---|---|
| 1 | Early callback not lost | Yes, by design: no match → held row (instead of returning None) | [S] `outbox.py:509-547`; [C] tests |
| 2 | Associated with the right channel | Yes. Held with `channel_id` from the webhook's resolved channel. | [S] `inbound.py:208` |
| 3 | Not applied to another message | Yes. The match requires `provider_message_id` **and** `channel_id` (`outbox.py:529`); reconciliation filters on both (`:550-567`). | [S] |
| 4 | Applied when the ID appears | Yes. `reconcile_pending` runs in worker step 3 under the same advisory lock (`:424-428`). | [S] |
| 5 | Duplicates idempotent | Yes. The `inbound_event` dedupe plus `UNIQUE(channel, pid, status)` with `ON CONFLICT DO NOTHING`. | [S] |
| 6 | Invalid callbacks cannot touch unrelated messages | Yes. Validated before dedupe (`inbound.py:201`); there is a DB CHECK on status. | [S] |
| 7–8 | Expiry and the 7-day purge | Deletes rows `received_at < now − 7 days`, using the worker's `now`. The worker stores the ID seconds after sending, so a row older than 7 days cannot be awaiting a legitimate match. The exception is the `UNKNOWN` outcome, which can never match by ID anyway. | [S] `:315,570-575` |
| 9 | Transactional consistency | The held row commits atomically with the dedupe row. If either the webhook or step 3 rolls back, it rolls back as a whole. | [S] |
| 10 | Concurrency | Correct under READ COMMITTED. The xact-scoped lock is taken by both sides before the lookup / ID write. | [S] [R] |
| 11 | Failure/retry preserves the callback | Yes. A webhook failure rolls back the dedupe too, and the provider redelivers. | [S] |
| 12 | No cross-channel, facility or org leakage | The held table is not exposed by any API. | [S] grep |

**Limitations.**
- **Not executed here:** all race tests are DB-backed.
- The advisory lock has no deterministic test (see `TEST_QUALITY_REVIEW.md`).
- The webhook route is `async def` with synchronous DB work (`webhooks.py:51-69`), so a lock wait blocks that worker process's event loop. The pre-existing P3-1 now has one more blocking wait.
- Two concurrent deliveries containing the same IDs in opposite order, on different processes, can deadlock. PostgreSQL aborts one, it returns 500 and the provider retries.

**Classification of the concurrency limitation: reliability, not security, and not policy.** No data is lost or mis-attributed; the cost is latency and a retried webhook.

---

## RELIABILITY-02: real adapter tests → **Verified with limitations**

- **[X] Executed here: 41 cases passed.** Tests instantiate the production `MetaCloudProvider` (`provider.py`) with `httpx.MockTransport` injected via the constructor's existing `client` parameter. This is the real implementation, not a separate mock.
- No request leaves the process: base URL `*.invalid`, synthetic token and numbers.
- **Covered:**
  - success; payload construction (template with and without parameters, text); URL; auth header
  - ID extraction, including numeric ids and six malformed bodies → unknown outcome
  - 429/503 → retryable; 5xx → unknown outcome (not retried); 400/401/403/404 → permanent, with the provider error text **not** propagated
  - connect errors → retryable; read/write timeouts and dropped connections → unknown
  - default timeouts
  - media: both steps, declared-oversize refused before fetch, actual oversize, missing URL, lookup refusal, fetch 500, network errors
  - `build_provider` disabled / no token
  - HMAC signature verification
  - redaction assertions on every error
- **Not covered by the adapter tests:**
  - Delivery-status handling (it is in `inbound`/`outbox`, covered by the DB-backed race tests [C]).
  - Opt-out (it is in `outbox.check_at_send_time`, covered by pre-existing tests [C]).
- **Weak:** the `repr` test cannot fail; the interface test does not check signatures.
- **Pre-existing hardening gap (Info):** the bearer token is sent to whatever media URL the lookup returns (no host allowlist). A test pins that behaviour.
- **Mocked verification ≠ live integration.** Nothing here shows the adapter works against Meta's real API: no account, templates or credentials exist (D06).

---

## DATABASE-01: migration rollback → **Verified with limitations**
The static review is in `MIGRATION_REVIEW.md`:
- edits additive and inside `downgrade()`
- single linear chain
- enum drops without CASCADE
- privilege revokes narrowly scoped.

Limitations:
- Execution was **not reproduced** (forbidden here).
- The `current_user` assumption: if the downgrade runs as a different role than the upgrade, the revoke misses.
- No test executes the 0001 enum fix or the 0002 cleanup block (the in-suite test stops at 0002).
- The `audit_event` index is built non-concurrently.

---

## PRIVACY-01: possibly real photo → **Blocked (owner action required)**
Documentation-only review of `PRIVACY_INVESTIGATION.md`. The file was not accessed.

**Handling is appropriate:**
- no content opened
- no name, path or original filename in the report
- Git status established through `ls-files`, `log --all` and the stash
- the possible shared-DB `file_object` row and the local logs are identified as further copies of the metadata
- deletion deferred to the owner's procedure
- no history rewrite needed.

**Gaps to note:**
- "Bytes stayed local" is inferred from the **absence** of `FILE_STORE_BACKEND` in `.env` at review time. The setting could have differed on the upload day, or have been supplied by the process environment.
- The mismatch between the 10 Nov log date and the 14 Nov file date is unexplained. It may indicate a second write.
- The shared-DB check remains undone by design.

No privacy determination is made here.

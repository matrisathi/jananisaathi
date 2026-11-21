# Security fix details: SECURITY-01, SECURITY-02, SECURITY-03

**Branch:** `security/week1-week3-remediation` (separate git worktree), based on `2610823`.
**Sources:** audit `GAPS_AND_BLOCKERS.md` P1-1, P1-2, P0-5. Each was confirmed by reading the code before it was changed.

---

## SECURITY-01: organisation admin could give themselves record access (audit P1-1, High)

### Boundary
F004 (spec and `docs/review/M008-intake-and-roles.md`): *"An administrator manages staff accounts but cannot see clinical records just for being an administrator."*

Record access in this system comes only from an active `StaffMembership` at the record's facility. Every clinical route checks it with `require_facility_membership` / `roles_at_facility` in `app/core/deps.py`. `OrganizationAdmin` is a separate grant, and it is checked by `require_org_admin`.

### Failure mechanism
`app/api/routers/admin.py`:
- `grant_membership` (`POST /api/v1/facilities/{facility_id}/memberships`) checked only that the caller was an org admin of the facility's organisation. It accepted **any** `staff_user_id`, including the caller's own. One direct API call (no UI needed) created a membership with any role (DOCTOR included). From the next request on, the admin could read and edit every mother's record at that facility.
- `change_role` (`POST …/memberships/{id}/role`) had the same gap. An admin holding a low membership (e.g. ASHA) could promote their own membership to DOCTOR.
- Neither path had a test (audit TESTING report §7.5).

### Fix (server-side only)
`app/api/routers/admin.py`:
- New `_refuse_own_access_change()`. It is called by `grant_membership` (target = body `staff_user_id`) and by `change_role` (target = the membership's owner). If the target is the caller, it returns **403** with a fixed message, *"You cannot give yourself access or change your own role. Ask another administrator of this organisation."* It also writes a **DENIED** audit event (`reason: self_grant`) scoped to the organisation. No membership is written.
- `grant_membership` now also refuses a **disabled** target account (409). This validates the grant target.
- **Unchanged on purpose:**
  - An admin may still **revoke their own** membership. It only removes access.
  - Org scoping (`_facility_in_org` → `require_org_admin`) and the existing 404-on-other-org behaviour are as before.
  - Ordinary staff remain unable to use any admin route (404).

### Policy points flagged for review (not decided here)
1. **Collusion between two admins of the same organisation.** Admin A can still grant admin B a membership, and B can grant A one. Each grant is audited with the actor, but no two-person rule exists. Decide whether an org admin may hold any facility membership at all.
2. **`POST /api/v1/staff` sock-puppet path.** An admin creates an account, sets its password, and can sign in as it. This is inherent to admin-sets-initial-password. Mitigation options: forced password change at first sign-in, or an out-of-band invite. This needs a product decision (D04 / F004 follow-up).
3. **Cross-organisation staff (audit baseline O6).** A staff account may hold memberships in several organisations. A grant still adds access only to the granting admin's own organisation's facility, and that is enforced. Whether a target must already "belong" to the organisation is still an open policy question.

### Regression tests: `tests/test_security_admin_remediation.py`
| Scenario | Test |
|---|---|
| Admin grants themselves (DOCTOR/COORDINATOR/ASHA) → 403, no membership, record still unreadable, 3 DENIED events scoped to org | `test_admin_cannot_grant_themselves_a_membership_and_still_cannot_read_records` |
| Admin promotes own ASHA membership → 403, unchanged; may still end own membership | `test_admin_cannot_raise_their_own_role_but_may_end_their_own_membership` |
| Grant / role change / revoke at another org's facility (for self or another) → 404; mixed facility+membership ids → 404 | `test_admin_cannot_grant_at_a_facility_of_another_organisation` |
| Grant at facility A gives no access to facility B in the same org | `test_admin_grant_is_limited_to_the_facility_named` |
| Legitimate grant → target can read; revoke → cannot read on next request; admin never gains access | `test_legitimate_grant_gives_access_and_revocation_removes_it_on_the_next_request` |
| Disabled target → 409 | `test_grant_to_a_disabled_account_is_refused` |
| Ordinary staff (coordinator, doctor) grant to self or others → 404 | `test_ordinary_staff_cannot_grant_to_themselves_or_others` |
| Direct API: no session → 401, no CSRF header → 403, forged cookie → 401 | `test_direct_api_calls_without_a_session_or_csrf_header_are_refused` |
| Alternate routes by another org's admin (grant, create staff with membership, list staff) → 404 | `test_another_organisations_admin_cannot_use_this_organisations_admin_routes` |

Access is proved by `GET /api/v1/people/{id}` on a synthetic mother, not only by the grant call's status code.

---

## SECURITY-02: organisation audit view leaked other organisations' events (audit P1-2, High)

### Boundary
An org admin may see only actions taken under **their organisation's** authority (F037).

### Failure mechanism
`organization_audit` (`GET /api/v1/organizations/{id}/audit`) selected events **by actor**: any event whose actor was ever a member or admin of the organisation. `audit_event` had no organisation column, so the query could not do better. A staff member who works for organisations A and B had their B actions (entity ids, actions, outcomes, the safe `reason` detail) shown to A's admin. This applied to the list, every filter (`action`, `outcome`, `actor_id`), pagination (`before`), and the `has_more` flag. There are no separate detail, export or dashboard consumers of `audit_event` (verified by search).

### Fix
1. **Schema** (migration `f3a8c2d1e7b4_audit_event_scope.py`):
   - nullable `organization_id`, `facility_id` on `audit_event`
   - index `(organization_id, occurred_at)`
   - no foreign keys (the audit row stays independent)
   - app role grants unchanged (still INSERT/SELECT only; append-only is preserved).
2. **Recording** (`app/services/audit_service.py`, `app/core/deps.py`):
   - When an access check **succeeds** for the caller (`require_facility_membership`, `roles_at_facility` with roles, `require_org_admin`), the authorized organisation/facility is noted in a request-local `ContextVar`.
   - `record_event` stores it, unless the caller passes `organization_id` explicitly (the self-grant refusal does).
   - If one request proves two different organisations, the event is left **unscoped**. If it proves two facilities, `facility_id` is left empty.
   - FastAPI runs each sync endpoint on a *copy* of the request context. In addition, a pure ASGI `AuditScopeMiddleware` (registered in `app/main.py`) resets the scope to empty at the start of **every** request, so a request can never inherit scope from whatever context drives the app.
   - This was found necessary during verification. Code calling the authorization helpers outside a request (e.g. `tests/test_org_admin.py`) left scope on the calling thread, and Starlette's `TestClient` carried it into later requests, mis-scoping their events as ambiguous. The middleware closes this for all callers.
3. **Query** (`admin.py`):
   - The view now filters `AuditEvent.organization_id == :org` (from the path, after `require_org_admin`).
   - Every filter only narrows this set, so no filter, page or `has_more` value can reach another organisation.
   - Unscoped events (sign-in, a denied attempt on a facility the actor is not a member of, worker/system events) are **never shown** (fail closed).

### Behaviour changes to note
- **Historical rows** recorded before this migration have no organisation and disappear from every org view. They cannot be attributed reliably; a heuristic backfill could re-create the leak. They remain in the database for platform-level review.
- **Sign-in events** and **denied cross-organisation attempts** no longer appear in any org view.
  - Before: a member's denied attempt on org B was visible to org A's admin, which was part of the leak.
  - **Policy question:** should org B's admin see that someone tried to reach B's facility? That would reveal the other organisation's staff identity. Left fail-closed pending a decision.
- One existing test encoded the leak. `test_org_admin_console.py::test_audit_view_scoped_to_organisation_without_clinical_content` asserted that the coordinator's denied attempt **against the other organisation** appears in this organisation's view.
  - It now creates a genuine in-organisation DENIED event (the admin's refused self-grant) and asserts that it appears.
  - It also adds assertions that the cross-org attempt and the other org's ids do **not** appear.
  - Nothing was removed or loosened; see `CHANGE_INVENTORY.md`.
- Facility-scoped audit (a facility-level admin) does not exist in this codebase. Only organisation admins have an audit view, so "facility-scoped access" is recorded (`facility_id`) but not yet exposed.

### Regression tests: `tests/test_security_admin_remediation.py`
| Scenario | Test |
|---|---|
| Shared staff acts in A and B: A sees only A's events, B sees only B's | `test_shared_staff_actions_in_another_org_are_not_visible` |
| A's admin requests B's org id → 404; extra `organization_id`/`org` query params ignored | `test_another_organisations_id_is_refused` |
| `actor_id` + `action` filter, `limit=1`: only A's event, `has_more` false although B has 3 matches; page-by-page traversal never reaches B; `outcome=DENIED` filter empty | `test_filters_pages_and_counts_never_reach_another_org` |
| Every shown event has `organization_id` = A (checked in the DB) | `test_every_event_shown_belongs_to_the_organisation` |
| Event records org + facility; unscoped sign-in events never shown | `test_events_record_the_facility_and_unscoped_events_are_never_shown` |
| Two orgs proved in one context → unscoped; no leak outside the context | `test_scope_from_two_organisations_in_one_context_is_left_unscoped` |
| Scope set on the calling thread (claiming org B) never reaches a request; the event is attributed to org A by its own access check | `test_scope_set_by_the_calling_thread_never_reaches_a_request` |

---

## SECURITY-03: safety configuration failed open (audit P0-5, High)

### Failure mechanism
- `Settings.env` defaulted to `"development"`. `check_runtime_settings` returned early for development. So a **missing** `ENV` silently enabled every relaxation: committed JWT secret, `COOKIE_SECURE=false`, the local file store, and migrator credentials in the API process.
- `ENV=development` was also accepted against a **remote** database. That is the audit's finding: the developer's `.env` points at the shared team database with `ENV=development`.
- Three content scripts (`seed_placeholder_template`, `setup_messaging_sandbox`, `load_approved_content --synthetic-demo`) refused only on an explicit `ENV=production`. A missing ENV let them write placeholder content.
- The messaging worker (`app/scripts/messaging_worker.py`) never ran the startup checks.

### Fix
- `app/core/config.py`: `env` has **no default** (`""`).
- `app/core/startup_checks.py`:
  - `check_env` requires `ENV` ∈ {development, staging, production} (case-insensitive, trimmed). Anything else refuses to start with a fixed message that never echoes the value.
  - `check_development_settings`: in development both DB URLs must point at `localhost` / `127.0.0.1` / `::1` / a Unix socket. Otherwise startup is refused, naming only the setting.
  - Staging/production checks are unchanged.
  - New `is_known_non_production()`: only an explicit development or staging value counts.
- Scripts now use `is_known_non_production()`. Missing, empty or unknown ENV → refuse.
- The messaging worker runs `check_runtime_settings` before doing anything.
- Already fail-closed, unchanged: `seed_dev.resolve_seed_password` and `0002.resolve_app_role_password` treat anything not exactly "development" as strict. An empty ENV is now strict there too.
- Test/CI: `tests/conftest.py` and the CI migrate step set `ENV=development` **explicitly**, against the localhost test DB that the new rule verifies. There is **no test-only bypass**: tests go through the same checks.

### Configuration safety matrix

| ENV | DB hosts | Other settings | Before | After |
|---|---|---|---|---|
| unset | any | defaults | **Starts with all dev relaxations** | Refuses: ENV must be set |
| `""` / whitespace | any | any | Refused (non-dev, failed other checks) | Refuses: ENV must be set |
| unknown (`dev`, `test`, `prod`, typo, secret-like) | any | safe | Starts if staging-grade settings | Refuses; value not echoed |
| `development` | localhost / socket | defaults | Starts | Starts |
| `development` | **remote** (e.g. shared team DB) | defaults | **Starts with dev relaxations** | Refuses; names `DATABASE_URL_*` only |
| `development` | malformed URL | — | Starts | Refuses |
| `staging` / `production` | any | safe (strong JWT, secure cookies, Supabase storage, no migrator URL) | Starts | Starts |
| `staging` / `production` | any | any unsafe value (default JWT, insecure cookie, local store, meta without secrets, unknown provider) | Refuses | Refuses |
| `production` | any | placeholder templates allowed | Refuses | Refuses |
| content scripts, ENV unset/unknown/production | — | — | **Run** (unless production) | Refuse |
| messaging worker, unsafe config | — | — | **Ran** | Refuses (same checks as API) |

### Regression tests: `tests/test_config_fail_closed.py`
These cover:
- no default
- unset, empty and whitespace ENV
- unknown values, not echoed
- the original fail-open combination
- explicit development (case variants)
- the Unix socket case
- remote DB for each URL, without revealing host or credentials
- malformed URL
- explicit staging
- explicit unsafe values × staging/production
- production placeholders
- helper semantics
- each content script refusing for `""`, `production` and unknown
- the end-to-end `import app.main` in a clean subprocess (fails for unset, empty and unsafe staging; succeeds for explicit local development)
- the worker refusing.

### Required developer action
The developer's local `apps/api/.env` sets `ENV=development` with both database URLs on the **shared remote** database. With this fix the API and worker will **refuse to start** with that file. That is intended. To develop locally:
- point `DATABASE_URL_APP` / `DATABASE_URL_MIGRATOR` at a local Postgres (`infra/docker-compose.yml`, or a scratch cluster), **or**
- if the shared database must be used, set `ENV=staging` and meet the staging checks. The manager must first confirm that the shared DB holds only synthetic data (audit P0-5).

No shared infrastructure was changed by this remediation.

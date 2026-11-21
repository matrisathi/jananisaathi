# C4: audit event organisation scope

**Goal:** record technically attributable events with their validated organisation, **without** restoring actor-based cross-organisation visibility and without making the visibility policy decision.

## 1. Inventory (static; 114 call sites)
Generated from the code (AST walk of `app/` for `record_event`, `_audit`, `_deny`). Counts per router: admin 9, auth 4, care 20, caregivers 7, files 6, inbox 10, messaging 10, next_step 8, overview 1, people 9, pregnancies 7, records 18, work 5.

| Router / events | Authorization path | Scope before this stage | Scope now |
|---|---|---|---|
| `admin.py` (grant, change_role, revoke, create, list_staff, view_audit, self-grant refusals) | `require_org_admin`; explicit org on self-grant refusal | Org | Org (unchanged) |
| `care.py`, `records.py`, `next_step.py` (plans, appointments, tasks, investigations, prescriptions, observations, referrals, contacts, next step, birth plan) | `care._membership_for` → `require_facility_membership` | Org + facility on success. DENIED unscoped. | Success unchanged. **DENIED by a same-org member now scoped**; cross-org still unscoped. |
| `people.py` create / read / episodes; `pregnancies.py` | `require_facility_membership`, `roles_at_facility` | Same as above | Same as above |
| `people.py` **search** | `_caller_facility_ids` (all the caller's facilities) | **Unscoped** | **Org** if all of the caller's facilities are in one org (facility if exactly one); multi-org → unscoped |
| `overview.py` **overview_summary** | `_caller_facility_ids` | **Unscoped** | Same rule as search |
| `inbox.py` read, **media playback** (mothers' photos and voice notes), link, assign, reply, close | `_item_for` → `visible_membership` | **Unscoped** | **Org of the facility of the membership that made the item visible**; facility recorded only if the item sits at that facility |
| `inbox.py` refusals (`not_visible`) | `_item_for` | Unscoped | Same-org → scoped to the item's org and facility; cross-org → unscoped |
| `inbox.py` list / summary | `require_facility_membership` | Org + facility | Unchanged |
| `files.py` upload / download | `require_facility_membership` | Org + facility; DENIED unscoped | Success unchanged; same-org DENIED scoped |
| `messaging.py`, `work.py` | `require_facility_membership` | Org + facility | Unchanged (+ same-org denials) |
| `caregivers.py` grants | `_accessible_person` × 2 (subject, grantee) | Same org → scoped; **cross-org → ambiguous, unscoped** | **Unchanged; policy** (see §3) |
| `auth.py` login, refresh-reuse, logout | None (not an org action) | Unscoped | Unchanged; policy (see §3) |

## 2. Implemented (technical; no visibility policy invented)
1. **`deps.note_same_organization_denial(db, staff, org, facility)`.** When the caller has a live membership in, or an admin grant for, the target's organisation, the refusal is scoped to that organisation. The organisation comes from server records (`Facility.organization_id`, `InboxItem.organization_id`), never from the request.
   - Used in `require_facility_membership` on failure, and in `inbox._item_for` on failure.
   - *Why this is not a disclosure:* the viewing admin's own organisation owns the target, and the actor is one of its own members or admins. Before the first remediation these refusals were visible to that org's admin.
2. **`deps.note_scope_for_facilities(db, facility_ids)`.** The facility ids are the caller's own live memberships. Used by people search and the overview summary.
3. **Inbox success scope**: in `inbox._item_for`, taken from `membership.facility_id` → `Facility.organization_id`.

The audit view query itself is unchanged: `WHERE organization_id = :path_org`, after `require_org_admin`. Filters, pagination and `has_more` are therefore still confined to one organisation, and **nothing was restored to actor-based visibility.**

## 3. Not implemented: policy decisions required
| Decision | Current behaviour | Risk | Options | Recommended | Code after approval |
|---|---|---|---|---|---|
| **P-A Multi-organisation events** (cross-org caregiver grant; search or overview over two orgs) | Unscoped, so visible to no organisation | A cross-org caregiver link, possibly the most sensitive grant, is invisible to both org admins | (1) Keep unscoped; expose only through a platform-level audit role. (2) Record once **per** organisation involved, with a `scope_kind=MULTI_ORG` flag, each copy showing only that org's own entities. (3) Forbid cross-org caregiver grants entirely. | **(3) for caregiver grants**: an operational decision for D07 / F015 owners. **(1)** for search/overview. | (3): a refusal in `caregivers.create_grant` plus a test. (2): a new `audit_event_scope` table (migration), recording in `audit_service`, and a view join. |
| **P-B Cross-org denied attempts** (someone with no tie to the target org) | Unscoped | Org B never learns its records were probed by an outsider | (1) Keep hidden from both. (2) Show to the target org with actor identity redacted. (3) Show fully. | **(2)**: target-org visibility with a redacted actor. Needs a policy on what a "redacted actor" shows. | Record `target_organization_id` separately from `organization_id`; the view adds `OR target_org = :org` with the actor masked; tests. |
| **P-C Historical (pre-migration) rows** | `NULL` scope; hidden from every org view | Org admins lose their history | (1) Keep hidden; platform audit only. (2) Backfill **only** where unambiguous (e.g. `metadata_json.facility_id` present and the actor was a member of exactly that org at the time). | **(1)** until a backfill rule is approved | A backfill script (not a migration) with a dry-run report. |
| **P-D Sign-in events** | Unscoped | Org admins cannot see sign-ins of their staff | (1) Platform-only. (2) Show to every org the person belongs to. This leaks which other orgs exist only if org names or ids are shown. | (1) | — |
| **P-E Platform-level audit access** | None exists. Unscoped rows are reachable only by direct database access. | Security investigation needs DB credentials | Define a platform auditor role and a separate endpoint | Define the role (D04 follow-up) | New role, endpoint and tests |

## 4. Tests: `apps/api/tests/test_audit_scope_second_remediation.py` (new)
**DB-backed: implemented, NOT run**, because this task permits no database (see §6). Collected successfully (`--collect-only`).

| Test | What it proves |
|---|---|
| `test_inbox_read_and_media_playback_are_scoped_to_the_organisation` | `inbox.read` and `inbox.media` events carry org A and the item's facility. Paging the org view one event at a time: A sees them, B does not. |
| `test_same_organisation_refusal_is_visible_to_that_organisation` | A nurse at the same facility refused media: DENIED event scoped to org A and visible under the `outcome=DENIED` filter |
| `test_cross_organisation_inbox_refusal_stays_unscoped_characterization` | An outsider's refusal is shown to neither org (pins policy P-B's current state) |
| `test_people_search_within_one_facility_is_scoped` / `…two_facilities_of_one_org_records_the_org_only` / `…across_organisations_stays_unscoped_characterization` | The search scope rule, including no leak to the other org |
| `test_same_org_member_probing_another_facility_is_visible_to_the_org` | Same-org record probe: DENIED scoped to org + target facility; visible to that org's admin |
| `test_cross_org_record_probe_is_not_shown_to_either_org_characterization` | P-B current state |
| `test_same_org_caregiver_grant_is_scoped` / `test_cross_org_caregiver_grant_is_unscoped_characterization` | P-A current state |
| `test_overview_summary_within_one_org_is_scoped` | The overview rule |
| `_view_ids` helper (used throughout) | Pages with `limit=1` until `has_more` is false, so pagination and `has_more` are exercised on every assertion |

The earlier stage-1 isolation tests (`test_security_admin_remediation.py`) are unchanged in substance and still apply.

## 5. Other audit test changes (weak-test finding)
`test_security_admin_remediation.py` no longer touches private `audit_service._scope` / `_Scope`. It uses `contextvars.Context().run(...)` (a fresh, empty context) and the public `note_authorized_scope` / `current_scope`. The unit test was **run** with no database: 1 passed. The leak test is DB-backed and **not run**.

## 6. Execution status
- **Not run:** all DB-backed tests in §4 and §5. Reason: this task forbids creating or starting a database, and the suite's `conftest` runs migrations.
- **Run:** static checks (`ruff`, `mypy`) clean; collection OK; the DB-free unit test passed.

## Remaining limitations
- §3 policy items.
- The same-org denial rule is evaluated against **current** memberships at the time of the refusal. That is correct for an access check, but an actor removed later is still attributed.
- Inbox items stored with an inconsistent `organization_id` would be attributed by the **membership's** facility org. This is intentional: the authorization context wins over stored data.

# C3: admin account creation and the clinical-privilege path (policy review) and §4 (disabled accounts)

**Status:** C3 is **not changed**; it requires a manager decision. §4 is implemented (technical consistency).

## 1. The current path (traced in code)
| Step | Endpoint / code | Check | Result |
|---|---|---|---|
| 1. Create account | `POST /api/v1/staff` → `admin.create_staff` | `require_org_admin(body.organization_id)`; username unique; `password` 12–200 characters (`schemas/admin.py` `StaffCreate`) | `StaffUser(active=True)`, password **hashed with argon2** (`core/security.py` `PasswordHash.recommended()`) |
| 2. Initial password | Same request body | Chosen by the admin; no forced change at first sign-in (searched: no `must_change` / reset mechanism exists) | **The admin knows the account's password** |
| 3. Role + membership | Same request (`facility_id`, `role`: ASHA, ANM, NURSE, COORDINATOR or **DOCTOR**), or later `POST /facilities/{id}/memberships` | Facility must be in the admin's org; target is not the admin (stage 1); target active (stage 1) | An active `StaffMembership` is created in the same transaction |
| 4. Sign in as it | `POST /api/v1/auth/login` | Password + throttle | Session for the new account |
| 5. Record access | Every clinical route → `require_facility_membership` / `roles_at_facility` | Active membership at the record's facility; role capabilities (`domain/permissions.py`) | **Immediate.** A DOCTOR membership gives the Doctor capability set at that facility. |

**Other routes by which an admin can create or elevate access for another account:**
- `grant_membership`, for any existing account the admin can sign in as
- `change_role` (now refused for disabled accounts, §4)
- `create_staff` with a membership.

There is no route to create organisation admins, and no route to re-enable a disabled account. Caregiver grants are staff-managed family access, not staff record access.

**Bypass of authorization checks?** No. The second account passes the same server-side checks as any member. The issue is that the admin controls both the credential and the grant.

## 2. Exposure of the initial password
| Channel | Finding |
|---|---|
| Storage | argon2 hash only |
| Server logs | Not logged by `admin.py` or `auth.py` (no `log`/`print` there). Uvicorn access logs do not include bodies. |
| Audit | `create` / `grant` events carry ids and org/facility only |
| **422 validation response** | **New Low finding:** when the password fails validation (e.g. shorter than 12 characters), FastAPI's default 422 body **echoes the submitted value** in `input`. Verified without a database: `StaffCreate(..., password="short-pw")` → the `errors()` input contains `short-pw`. It is returned only to the caller, but proxies, browser devtools or client error logging may capture it. A technical fix (a custom `RequestValidationError` handler that drops `input` for secret fields, or `SecretStr`) changes global API error behaviour and is **proposed, not implemented**. |
| Response | `StaffCreateOut` has no password |

## 3. Security implications
- F004 ("an administrator cannot see clinical records just for being an administrator") **can be defeated by one API call** by an admin willing to operate a second identity.
- The trail exists: `create` StaffUser, then `grant` StaffMembership by the admin, then the new account's actions. Detection is therefore possible after the fact, not prevented.
- Collusion between two admins of the same organisation (granting each other access) is the same class of issue.

## 4. Policy decisions required (manager)
| # | Decision | Options | Recommended (for the manager to confirm) | Changes after approval |
|---|---|---|---|---|
| D-1 | May org admins create clinical accounts at all? | (a) yes; (b) only non-clinical; (c) only via invitation | (c) Invitation: the account holder sets their own password | New invite token flow (model + migration + endpoints + email/SMS channel decision) |
| D-2 | May admins set initial passwords? | (a) yes (today); (b) yes, but forced change at first sign-in; (c) no | (b) as an interim, (c) long term | (b): `must_change_password` flag (migration), login returns a restricted session until changed, tests |
| D-3 | Two-person rule for clinical roles (DOCTOR, NURSE, ANM, COORDINATOR)? | (a) none; (b) a second admin approves; (c) a clinical lead approves | (b) for DOCTOR at minimum | Pending-grant state + approve endpoint + audit + tests |
| D-4 | May an org admin hold any facility membership? | (a) yes; (b) no (separation of duties) | (b), if staffing allows | Refuse admin↔member overlap in `grant_membership` / `create_staff`; data clean-up plan |
| D-5 | Multi-organisation staff (O6) | (a) allowed; (b) target must already belong to the org; (c) forbidden | (a) with explicit cross-org audit (see `AUDIT_EVENT_SCOPE_REVIEW.md` P-A) | Depends on the choice |
| D-6 | Validation responses for secrets | (a) keep the default; (b) redact `input` for secret fields | (b) | A global exception handler + tests (technical; needs approval because it changes API error contracts) |

Until D-1 to D-4 are decided, the risk can be reduced **operationally**:
- review `create` + `grant` audit pairs by the same admin
- limit the number of org admins.

## 5. §4 Disabled accounts and role changes: implemented
- **Before:** `grant_membership` refused a disabled target (409, stage 1), but `change_role`, which ends the old membership and **creates a new one**, did not check the account.
- **Is the policy clear?**
  - The branch already refuses *new* memberships for disabled accounts.
  - A role change is a new membership.
  - Disabled accounts cannot sign in (`deps.get_current_staff`), and no API re-enables them, so refusing loses nothing.
  - Applying the same rule is consistency, not a new policy. Whether disabled accounts may receive access at all remains part of the stage-1 approval item.
- **Change:** `admin.change_role` loads the target `StaffUser` and returns `409 "This account is disabled."` if it is missing or inactive, before ending the old membership.
- **Revocation is unchanged:** removing access from a disabled account remains allowed.
- **Tests (DB-backed, NOT run):**
  - `test_role_change_for_a_disabled_account_is_refused`: 409, and the original membership is untouched.
  - `test_role_change_for_an_active_account_still_works`.
- **Remaining limitation:** an existing membership of a disabled account stays `active` in the table. It has no effect while the account is disabled.

## 6. Membership audit (verified by reading)
- grant, change_role (with previous membership and role), revoke, create (+ grant) are recorded as SUCCESS with org scope.
- The self-grant refusal is recorded as DENIED with `reason=self_grant`.
- The disabled-account 409 is **not** audited. This matches the existing behaviour for other 409 validation refusals in `admin.py`.

# D16 integration risk review

**Constraint.** The D16 code (uncommitted, in the main folder's working tree) was **not inspected** in this review, as instructed. The evidence comes from three sources only:
- **(R)** the remediation branch itself
- **(A)** the Week 1–3 audit documents (`docs/audit/week-1-to-week-3/`, read-only)
- **(P)** facts recorded *before* this review by the remediation author in `docs/security/remediation-week1-week3/` and in the remediation session's start-up `git status`. These were **not re-verified here**.

Conclusions marked "inferred" are risks to check, not confirmed conflicts.

## What D16 touches (per audit A and P)
- New files: `routers/registration.py`, `models/registration.py`, `schemas/registration.py`, `domain/dating_math.py`, `scripts/seed_registration_demo.py`, migration `e4c1a7b9d2f6`, `tests/test_registration.py`, web libs (A: `TECHNICAL_IMPLEMENTATION_REPORT.md` lines 68–80; `FEATURE_INVENTORY.md` §C, lines 65–66).
- 14 new tables (A: "Tables at HEAD (34). [WT] adds 14 more").
- Modified tracked files (P, start-of-session status): `routers/care.py`, `routers/people.py`, `domain/permissions.py`, `main.py`, `models/__init__.py`, `models/dating.py`, `models/identity.py`, `models/pregnancy.py`, `schemas/care.py`, `tests/test_db_grants.py`, `tests/test_permissions.py`, `web/src/api/client.ts`.

## Risk matrix
| Area | Remediation change (R) | D16 (A/P) | Risk | Evidence / confidence | Action at integration |
|---|---|---|---|---|---|
| **Migration chain** | New `f3a8c2d1e7b4` → `a6e9d4b2c8f1` after `d2b6e8f0a1c3` | `e4c1a7b9d2f6` with `down_revision = "d2b6e8f0a1c3"` (P: recorded in `DATABASE_ROLLBACK_FIX.md`) | **High (certain conflict):** two heads | P, not re-verified | Re-parent one branch (e.g. D16 onto `a6e9d4b2c8f1`). `tests/test_migration_rollback.py::test_single_head` will fail until this is done. Then run the full rollback cycle on the combined chain. |
| **Startup / ENV** | `ENV` has no default; development only with a localhost DB; content scripts fail closed | `seed_registration_demo.py` (A) | **Medium (inferred):** if it copies the old pattern (`== "production"` check, or none), it keeps the fail-open behaviour this branch removed elsewhere | Script exists per A; its guard is not inspected | Make it use `is_known_non_production()` / `check_runtime_settings`. Note that this review also found `seed_dev.py` and alembic are **not** covered (see `FINDING_BY_FINDING_VERIFICATION.md`). |
| **Audit scoping** | Events get `organization_id` only when the request passed `require_facility_membership` / `roles_at_facility` / `require_org_admin` | New `registration.py` routes; modified `people.py` / `care.py` | **Medium (inferred):** if D16's routes authorize with `find_active_membership` or custom checks, their audit events will be **unscoped and invisible** in the org audit view (fail-closed, but incomplete). The same already happens with the inbox on this branch. | R (mechanism); D16 code not inspected | Check that each D16 audited route passes one of the three helpers, or passes `organization_id` explicitly. Add an audit-view test for one registration action. |
| `tests/test_db_grants.py` | Adds `pending_delivery_status: RW` | +15 lines (P), presumably 14 new tables | **Low:** text conflict in one dict | P | Merge both sets of entries. |
| `app/main.py` | Imports and registers `AuditScopeMiddleware` | +2 lines (P), presumably router registration | **Low:** adjacent edits | P | Merge; keep the middleware registration. |
| `app/models/__init__.py` | Exports `PendingDeliveryStatus` | Modified (P), presumably registration models | **Low:** list conflict | P | Merge. |
| `app/core/deps.py` | Scope recording added to three helpers | Not in P's modified list | Low | P | None expected. |
| `tests/conftest.py` | Sets `ENV=development` | Not in P's list | Low. D16 tests inherit the new ENV handling. | P | Run D16 tests on the combined branch. |
| `routers/people.py`, `care.py` | **Not modified** by the remediation | Modified by D16 (P) | Low for text conflicts. Behaviour: D16's audit events in these files get scope from existing helpers, if they use them. | R + P | Covered by the audit-scoping row. |
| `routers/admin.py` / membership | Self-grant refusal | Not in P's list. D16 adds "care team assignment" (A). | **Unknown:** if D16's care-team assignment lets an admin (or anyone) assign a person in a way that grants record access, it is a parallel path to SECURITY-01 | A mentions "care assignment"; code not inspected | Review D16 care-team assignment for self-assignment and record-access effects before integration. |
| File upload infrastructure | Not changed | Not indicated by A | Low | — | — |
| `domain/permissions.py` | Not changed | Modified (P) | Low for text. Capability changes could alter what the regression tests assume (e.g. which roles may register). | P | Re-run `test_security_admin_remediation.py` on the combined branch. |
| API contracts | `grant_membership` may now return 403 (self) and 409 (disabled target); the audit view returns fewer events | `web/src/api/client.ts` modified (P) | Low | R | Make sure the admin UI shows the 403/409 `detail` text. |

## Overall
The integration is **feasible but not mechanical**:
- One certain conflict: the migration heads.
- Two medium inferred risks: D16 scripts and D16 audit scoping.
- One unknown that matters for security: D16 care-team assignment as a possible alternative record-access path.

These can only be settled by inspecting D16, which was outside this review. Do not integrate without a review that reads the D16 code against the points above.

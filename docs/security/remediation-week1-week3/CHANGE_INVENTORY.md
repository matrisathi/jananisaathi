# Change inventory

Branch `security/week1-week3-remediation`, a separate git worktree at `../jananisaathi-remediation`, based on `2610823`. Uncommitted, pending review.

22 modified files and 14 new files. Modified tracked files: +417 / −40 lines (`git diff --stat`, before the docs were added).

No frontend file, clinical content, ANC template, urgent-help wording, medical rule or D16 (structured registration) file was changed.

## Production code
| File | Change | Addresses | Risk |
|---|---|---|---|
| `apps/api/app/api/routers/admin.py` | `_refuse_own_access_change` (403 + DENIED audit) in `grant_membership` and `change_role`; disabled target → 409; audit view filters on `AuditEvent.organization_id`; unused imports removed | SECURITY-01, SECURITY-02 | Admins can no longer self-grant (intended). The audit view no longer shows historical (unscoped) rows, sign-ins, or members' denied attempts on other orgs |
| `apps/api/app/core/deps.py` | Successful `require_facility_membership`, `roles_at_facility` (non-empty) and `require_org_admin` record the authorized org/facility for audit; one extra cached `Facility` lookup | SECURITY-02 | Low. Only on success, only for the caller |
| `apps/api/app/services/audit_service.py` | Request-local `ContextVar` scope (`note_authorized_scope`, `current_scope`); `record_event` stores `organization_id` / `facility_id` (explicit or from scope; ambiguous → NULL); `AuditScopeMiddleware` resets the scope at the start of every request | SECURITY-02 | Low. Covered by tests, including a leak test |
| `apps/api/app/main.py` | Registers `AuditScopeMiddleware` | SECURITY-02 | Low. Pure ASGI, no request/response changes |
| `apps/api/app/models/audit.py` | `organization_id`, `facility_id` columns + index | SECURITY-02 | Low |
| `apps/api/app/core/config.py` | `env` default `"development"` → `""` | SECURITY-03 | **Breaking for misconfigured environments (intended)**: an unset ENV now refuses to start |
| `apps/api/app/core/startup_checks.py` | `check_env` (known values, not echoed), `check_development_settings` (localhost DBs only), `normalized_env`, `is_known_non_production` | SECURITY-03 | **The developer's current `.env` (development + shared remote DB) will refuse to start (intended)** |
| `apps/api/app/scripts/messaging_worker.py` | Runs `check_runtime_settings` at start | SECURITY-03 | Low |
| `apps/api/app/scripts/seed_placeholder_template.py` | Refuses unless ENV is explicitly development/staging | SECURITY-03 | Low. Must now set ENV explicitly |
| `apps/api/app/scripts/setup_messaging_sandbox.py` | Same | SECURITY-03 | Low |
| `apps/api/app/scripts/load_approved_content.py` | `--synthetic-demo` refuses unless ENV is development/staging | SECURITY-03 | Low. Loading **approved** content is unchanged |
| `apps/api/app/models/messaging.py` | New `PendingDeliveryStatus` model | RELIABILITY-01 | Low |
| `apps/api/app/models/__init__.py` | Export `PendingDeliveryStatus` | RELIABILITY-01 | None |
| `apps/api/app/services/messaging/outbox.py` | Advisory lock per provider ID; `apply_status` validates, matches by channel, holds unmatched; `_transition` extracted unchanged; `reconcile_pending` in worker step 3; `purge_stale_pending` (7 days) in `claim` | RELIABILITY-01 | Medium (concurrency code). Covered by deterministic and threaded tests; possible deadlock-and-retry between two concurrent webhooks (documented) |
| `apps/api/app/services/messaging/inbound.py` | Ignore malformed/unknown statuses before dedupe; pass `channel_id` | RELIABILITY-01 | Low. Unknown status values no longer create `inbound_event` rows |

## Migrations
| File | Change | Addresses | Risk |
|---|---|---|---|
| `apps/api/alembic/versions/f3a8c2d1e7b4_audit_event_scope.py` (new) | Add nullable columns + index to `audit_event` | SECURITY-02 | Low. Reversible |
| `apps/api/alembic/versions/a6e9d4b2c8f1_pending_delivery_status.py` (new) | New table, unique + check constraints, app grant RW | RELIABILITY-01 | Low. Reversible |
| `apps/api/alembic/versions/79d282bcc5f3_…py` | `downgrade` revokes the default privilege its upgrade set | DATABASE-01 | Low. Downgrade only |
| `apps/api/alembic/versions/0002_app_role_grants.py` | `downgrade` clears default privileges for the app role (by migrating role, `public` only) before `DROP ROLE` | DATABASE-01 | Low. Downgrade only, narrowly scoped |
| `apps/api/alembic/versions/0001_initial_schema.py` | `downgrade` drops its 5 named enum types | DATABASE-01 | Low. Downgrade only |

## Tests
| File | Change | Addresses |
|---|---|---|
| `apps/api/tests/test_security_admin_remediation.py` (new) | 16 tests | SECURITY-01, SECURITY-02 |
| `apps/api/tests/test_config_fail_closed.py` (new) | 16 functions, 39 cases | SECURITY-03 |
| `apps/api/tests/test_delivery_callback_race.py` (new) | 11 functions, 20 cases | RELIABILITY-01 |
| `apps/api/tests/test_meta_cloud_provider.py` (new) | 25 functions, 41 cases | RELIABILITY-02 |
| `apps/api/tests/test_migration_rollback.py` (new) | 2 tests | DATABASE-01 |
| `apps/api/tests/test_db_grants.py` | Adds `pending_delivery_status: RW` to the exact-grants list | RELIABILITY-01 (required by the existing guard) |
| `apps/api/tests/conftest.py` | Sets `ENV=development` explicitly (the default was removed); DB still pinned to localhost | SECURITY-03 |
| `apps/api/tests/test_org_admin_console.py` | See below | SECURITY-02 |

**`test_org_admin_console.py`: why an existing test changed (not weakened).** `test_audit_view_scoped_to_organisation_without_clinical_content` asserted `any(outcome == "DENIED")`. The only DENIED event it produced was the coordinator's attempt on **another organisation's** facility, which appeared only because of the leak this remediation fixes.
- The test now creates a real in-organisation DENIED event (the admin's refused self-grant) and asserts it is shown, now also checking the actor.
- It adds three assertions: the cross-organisation attempt is **not** shown, and neither the other facility's id nor the other organisation's id appears in the response.
- All original assertions remain.

## CI / docs
| File | Change | Addresses |
|---|---|---|
| `.github/workflows/ci.yml` | `ENV: development` on the migrate step (CI's own localhost Postgres) | SECURITY-03 |
| `docs/security/remediation-week1-week3/*.md` (7 new) | This report set | Documentation |

## Not in this branch (environment only, outside the repository)
- A disposable PostgreSQL cluster on `localhost:5433` (test suite) and another on `localhost:5434` (migration cycle), both in the session scratch directory.
- A directory junction `apps/web/node_modules` → the main tree's `apps/web/node_modules` (gitignored), used to run the frontend checks without installing anything.

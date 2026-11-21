# Final change inventory

Worktree `C:\Users\Lenovo\Documents\MCH\jananisaathi-remediation`, branch `security/week1-week3-remediation`, base `2610823`.
- **No commits.** All changes are uncommitted.
- 48 status entries.
- Tracked diff: 34 files, +604 / −70.

Earlier inventories are kept unchanged: `../CHANGE_INVENTORY.md` (stage 1) and `../second-remediation/CHANGE_INVENTORY.md` (stage 2).

## 1. Files changed in this final closure pass
| File | Change | Finding | Type |
|---|---|---|---|
| `apps/api/app/core/validation_errors.py` (**new**, 85 lines) | API-wide 422 sanitiser: same response shape; `input` redacted by sensitive location and by sensitive key at any depth; textual `ctx` dropped for sensitive locations | F11 | Production |
| `apps/api/app/main.py` | Registers the handler for `RequestValidationError` | F11 | Production |
| `apps/api/app/schemas/auth.py` | `LoginRequest.password = Field(repr=False)` | F11 | Production |
| `apps/api/app/schemas/admin.py` | `StaffCreate.password`: `repr=False` added (constraints unchanged) | F11 | Production |
| `apps/api/tests/test_validation_error_sanitizing.py` (**new**, 27 cases, no DB) | Endpoint, canary, sanitiser, logs/console, repr | F11 | Test |
| `apps/api/.env.example` | Comments only: ENV is required; development needs a local DB; Option B (hosted) is refused under development | F10 (doc consistency) | Docs/config template |
| `docs/delivery/staging.md` (1 line) | Seed refuses the committed password in **every** environment | F10 | Docs |
| `docs/security/remediation-week1-week3/final-closure/*.md` (4 new) | Closure reports | — | Docs |

**No migration, frontend, clinical, D16 or dependency file changed in this pass.** The migration diff is still the stage-1 total of 3 files, +44.

## 2. Consolidated inventory, by stage
### Stage 1: first remediation
| Area | Files |
|---|---|
| Production | `app/api/routers/admin.py` (self-grant refusal, audit view filter); `app/core/deps.py` (scope recording); `app/services/audit_service.py` (scope, `AuditScopeMiddleware`); `app/main.py` (middleware); `app/models/audit.py`; `app/core/config.py` (ENV no default); `app/core/startup_checks.py` (ENV validation, dev local DB); `app/scripts/{messaging_worker,seed_placeholder_template,setup_messaging_sandbox,load_approved_content}.py`; `app/models/messaging.py`, `app/models/__init__.py` (`PendingDeliveryStatus`); `app/services/messaging/outbox.py`, `inbound.py` (held callbacks, lock) |
| Migrations | **New:** `f3a8c2d1e7b4_audit_event_scope.py`, `a6e9d4b2c8f1_pending_delivery_status.py`. **Downgrade-only edits:** `0001_initial_schema.py`, `0002_app_role_grants.py`, `79d282bcc5f3_…py` |
| Tests | **New:** `test_security_admin_remediation.py`, `test_config_fail_closed.py`, `test_delivery_callback_race.py`, `test_meta_cloud_provider.py`, `test_migration_rollback.py`. **Changed:** `conftest.py` (ENV), `test_db_grants.py`, `test_org_admin_console.py` |
| CI / docs | `.github/workflows/ci.yml` (ENV on the migrate step); `docs/security/remediation-week1-week3/*.md` (7); `independent-review/*.md` (6) |

### Stage 2: second remediation
| Area | Files |
|---|---|
| Production | **New** `app/core/db_target.py`; `app/core/startup_checks.py` (central validator, `check_entry_point_settings`); `alembic/env.py` (guard); `app/scripts/seed_dev.py` (guard, `SEED_PASSWORD` everywhere, no printing); the 3 content scripts (guard); `app/core/deps.py` (same-org denial, multi-facility scope); `app/api/routers/{inbox,people,overview}.py` (scope); `app/api/routers/admin.py` (disabled-account role change); `app/services/messaging/outbox.py` (`record_submission` extracted) |
| Tests | **New:** `test_db_target_safety.py`, `test_audit_scope_second_remediation.py`, `test_webhook_lock_deterministic.py`. **Changed:** `test_meta_cloud_provider.py`, `test_security_admin_remediation.py`, `test_config_fail_closed.py`, `test_staging_safety.py` |
| Docs | `README.md` (1 line), `docs/baseline/LOCAL_SETUP.md` (1 line), `second-remediation/*.md` (8) |

### Final closure pass
See §1.

## 3. Outside the repository (environment only)
- A disposable PostgreSQL cluster in the session scratch directory (stage 1; stopped since stage 1; not started afterwards).
- An `apps/web/node_modules` junction to the main folder's `node_modules` (gitignored; used in stage 1 only).
- Scratch mutation copies (stage 2 and this pass), deleted after use.

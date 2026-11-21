# Change inventory: second remediation

Same worktree and branch (`security/week1-week3-remediation`, base `2610823`). Everything is still **uncommitted**. Files from stage 1 are listed in `../CHANGE_INVENTORY.md`. This table lists only what **this stage** changed.
- **No migration file changed in this stage:** `git diff --stat -- apps/api/alembic/versions` is still the stage-1 total of 3 files, +44 lines.
- **Not touched:** frontend, clinical content, D16 work, the main folder.

## Production code
| File | Change | Finding | Risk |
|---|---|---|---|
| `apps/api/app/core/db_target.py` (**new**) | The authoritative development-database target validator (URL, query allow-list, loopback proof, libpq environment) | C1/C2 | Medium (config boundary). Refuses Unix-socket and hostless dev URLs. Covered by 109 executed tests. |
| `apps/api/app/core/startup_checks.py` | Uses the validator for both URLs + environment; new `check_entry_point_settings`; old host-only check removed | C1/C2 | Low |
| `apps/api/alembic/env.py` | `check_entry_point_settings(settings)` after `load_dotenv()`, before any engine | C1 | Low. Every alembic command now requires an explicit known ENV. |
| `apps/api/app/scripts/seed_dev.py` | Guard first; `SEED_PASSWORD` required in all environments; committed value refused; nothing printed | C1 + seed credential | Developer workflow change (documented) |
| `apps/api/app/scripts/seed_placeholder_template.py` | `check_entry_point_settings` before `create_engine` | C1 | Low |
| `apps/api/app/scripts/setup_messaging_sandbox.py` | Same | C1 | Low |
| `apps/api/app/scripts/load_approved_content.py` | `check_entry_point_settings` for every mode | C1 | Low. An approved-content load now needs an explicit ENV. |
| `apps/api/app/core/deps.py` | Same-org denial scope; `note_scope_for_facilities`; scope noted when a facility check fails for a same-org caller | C4 | Medium (audit attribution). **DB tests not run.** |
| `apps/api/app/api/routers/inbox.py` | `_item_for` records scope from the visible membership; same-org refusal scope | C4 | Medium. **Not run.** |
| `apps/api/app/api/routers/people.py` | Search: single-org scope | C4 | Low. **Not run.** |
| `apps/api/app/api/routers/overview.py` | Summary: single-org scope | C4 | Low. **Not run.** |
| `apps/api/app/api/routers/admin.py` | `change_role` refuses a disabled target account (409) | §4 | Low. **Not run.** |
| `apps/api/app/services/messaging/outbox.py` | Step 3 extracted into `record_submission` (same statements, same order) | C7 (testability) | Low. **Not run.** |

## Tests
| File | Change | Finding |
|---|---|---|
| `apps/api/tests/test_db_target_safety.py` (**new**, 109 cases) | Validator units + 7 entry points × unsafe configurations, in subprocesses | C1/C2 |
| `apps/api/tests/test_audit_scope_second_remediation.py` (**new**, 13 cases; DB) | Inbox, media, search, overview, same-org and cross-org denials, caregiver, paging/`has_more`, §4 | C4, §4 |
| `apps/api/tests/test_webhook_lock_deterministic.py` (**new**, 2 cases; DB) | `pg_locks`-proven contention, both orders | C7 |
| `apps/api/tests/test_meta_cloud_provider.py` | Diagnostic-output secret test; signature-contract tests | Weak tests |
| `apps/api/tests/test_security_admin_remediation.py` | Private `_scope` / `_Scope` use replaced by the public API | Weak tests |
| `apps/api/tests/test_config_fail_closed.py` | The hostless-URL test now asserts refusal | C2 |
| `apps/api/tests/test_staging_safety.py` | The seed test now asserts no committed or missing password in any ENV | Seed credential |

## Documentation
| File | Change |
|---|---|
| `README.md` (1 line) | `seed_dev` needs `SEED_PASSWORD`; never printed |
| `docs/baseline/LOCAL_SETUP.md` (1 line) | Same |
| `docs/security/remediation-week1-week3/second-remediation/*.md` (8 new) | This report set |

## Not changed (proposed only)
- **Migrations:** concurrent index; downgrade role assumption; the `0002` committed app-role password under development.
- **Webhook:** threadpool offload; sorted lock acquisition.
- **Global 422 secret redaction.**
- **Token wrapper in the adapter.**
- **All C3 policy items; audit P-A to P-E.**

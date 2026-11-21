# Residual risk and approvals after the second remediation

## Status of the review findings
| ID | Finding | Status after stage 2 | Evidence |
|---|---|---|---|
| C1 | Alembic, seed and content scripts ignored the local-DB rule | **Fixed and verified (no DB)** | Subprocess refusals for all 7 entry points; mutation 10/10 |
| C2 | Local-DB check bypassable by URL query parameters or env vars | **Fixed and verified (no DB)** | 109-case suite executed |
| (seed) | Committed seed password used and printed | **Fixed and verified (no DB)** | 16 seed cases executed |
| C3 | Admin second-account path | **Not changed: policy** | `ADMIN_ACCOUNT_POLICY_REVIEW.md` D-1 to D-6 |
| C4 | Unscoped audit events | **Partially fixed:** inbox, media, search, overview and same-org denials scoped; multi-org and cross-org remain (policy) | Tests implemented, **not run** |
| C5 / §4 | Role change for a disabled account | **Fixed; verification incomplete** | Tests implemented, **not run** |
| C6 | Disabled-account existence bit (409) | Unchanged (low; tied to D-5 / O6 policy) | — |
| C7 | Lock not deterministically tested | **Test implemented, not run**; webhook event-loop and deadlock items documented | `WEBHOOK_CONCURRENCY_TEST_REVIEW.md` |
| C8 | Downgrade `current_user` assumption | Documented; needs a migration change (approval) | — |
| C9 | Non-concurrent index build | Documented; needs a migration change (approval) | — |
| C10 | Historical audit rows hidden | Policy P-C | — |
| C11 | Weak tests | **Fixed** (2 run; 1 leak test not run) | `TEST_IMPROVEMENTS_REPORT.md` |
| C12 | Media URL token sent to any host | Unchanged (pre-existing; out of scope) | — |
| **New** | 422 response echoes a rejected password | **Documented**; fix proposed (D-6) | Verified with a schema-only snippet |

## Residual risks
| # | Risk | Severity | Owner |
|---|---|---|---|
| R1 | Admins reach records through a second account they create (C3) | Medium, policy | Manager |
| R2 | Multi-org and cross-org events invisible to org admins; no platform audit role (P-A, P-B, P-E) | Medium, policy | Manager / D04 owner |
| R3 | **New C4 and §4 code is unexecuted**: attribution mistakes would surface only when the DB tests run | Medium (verification gap) | Tech lead |
| R4 | Migration `0002` accepts the committed app-role password under development (now confined to a provably local DB) | Low | Tech lead (approve a migration edit or accept) |
| R5 | Rejected passwords echoed in 422 responses | Low | Tech lead (D-6) |
| R6 | Webhook blocks its event loop on lock waits; cross-process deadlock-and-retry | Low (reliability) | Developer, with a test DB |
| R7 | Rollback role assumption; non-concurrent index | Low | Tech lead (migration approval) |
| R8 | Historical audit rows hidden (P-C) | Low, policy | Manager |
| R9 | Developer workflow: `SEED_PASSWORD` required; no Unix sockets; `PG*` targeting variables refused in development | Process | Developer |
| R10 | D16: two alembic heads (certain); D16 scripts must call `check_entry_point_settings`; D16 audited routes must use the scope-setting helpers or be unscoped; D16 care-team assignment is an unknown access path. **D16 not inspected.** | Medium | Developer + reviewer |
| R11 | Possibly real photo (PRIVACY-01), unchanged; owner action outstanding | Medium–High | Privacy owner |
| R12 | Everything uncommitted in a local worktree; Week 3 still only on the personal fork | Process | Manager |
| R13 | Live WhatsApp unverified (D06) | Delivery | Manager |

## Approvals required
| Approval | Who |
|---|---|
| Human code review of all stage-1 and stage-2 changes (AI self-review does not count; the same agent wrote and reviewed this branch) | Tech lead / second developer |
| Authentication/configuration-boundary changes: `db_target.py`; entry-point refusals; seed credential rule; admin 409 rule; audit attribution rules | Tech lead + manager |
| C3 decisions D-1 to D-6 | Manager |
| Audit visibility decisions P-A to P-E | Manager |
| Any migration edit (R4, R7) | Tech lead |
| Running the full DB suite (expected 681 collected) and the migration cycle on an isolated disposable database | Tech lead |
| Commit / push / target repository | Manager |
| PRIVACY-01 actions | Privacy owner |

## Readiness
- **Ready for a second human review:** yes.
- **Ready for integration:** **no.**
  - The C4, §4 and C7 code paths and tests have not been executed.
  - The C3 and audit-visibility policies are undecided.
  - The D16 migration heads are unresolved.
  - Nothing is committed.
- Not production-ready. No staging acceptance. No live messaging verification. Privacy not resolved. No D16 integration. No migration verification in this stage.

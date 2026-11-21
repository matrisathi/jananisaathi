# Residual risks and required approvals

## Residual risks (after the remediation, as reviewed)
| # | Risk | Severity | Owner | Source |
|---|---|---|---|---|
| R1 | `ENV=development` with the shared remote DB still works for alembic, `seed_dev` and the content scripts | Medium | Developer (fix); manager (confirm the shared DB holds only synthetic data) | C1 |
| R2 | The local-DB guard can be bypassed by URL query parameters or `PGHOST` | Medium | Developer | C2 |
| R3 | An org admin can reach records through a self-created second account | Medium, policy-dependent | Manager (F004 policy), then developer | C3 |
| R4 | Org audit view no longer shows inbox, search, cross-org caregiver or same-org probing events; historical rows hidden | Medium | Manager (audit visibility policy), then developer | C4, C10 |
| R5 | No database-level enforcement of audit org isolation (query-level only) | Low | Tech lead | SECURITY-02 #12 |
| R6 | Admins granting each other memberships (no two-person rule) | Policy | Manager | SECURITY-01 |
| R7 | Async webhook blocks on locks; cross-process deadlock-and-retry | Low (reliability) | Developer | C7 |
| R8 | Rollback assumes the same DB role for upgrade and downgrade; not run on a hosted layout or with data | Low | Developer / tech lead | C8, `MIGRATION_REVIEW.md` §4 |
| R9 | Non-concurrent index build on `audit_event` | Low | Developer before high-volume use | C9 |
| R10 | The advisory lock has no deterministic test; three weak tests | Low | Developer | `TEST_QUALITY_REVIEW.md` |
| R11 | Live WhatsApp behaviour unverified (no provider; D06) | Delivery | Manager | RELIABILITY-02 |
| R12 | D16 integration: two alembic heads (certain); script and audit-scope patterns (inferred); care-team assignment as a possible access path (unknown) | Medium | Developer + reviewer | `INTEGRATION_RISK_REVIEW.md` |
| R13 | Possibly real photo; metadata possibly in the shared US-hosted DB and in local logs | Medium–High (unresolved) | Privacy owner / project owner | PRIVACY-01 |
| R14 | All remediation is uncommitted in a local worktree; Week 3 code lives only on the personal fork (audit P0-2) | Process | Manager (canonical repository), developer | §1 of the main review |
| R15 | DB-backed tests and migrations not independently executed | Verification gap | Tech lead | This review's rules |

## Privacy owner actions (PRIVACY-01)
1. Confirm with the uploader whether the file is synthetic. Until then, treat it as real personal data and do not use it.
2. Check the shared team database for the matching `file_object` row (authorised person only), and handle it under the same decision.
3. Treat `_localdev/*.log` as holding personal metadata.
4. Explain the 10 Nov upload date versus the 14 Nov file-modified date.
5. Confirm which file store was configured on the upload day.
6. Decide retention or deletion under the organisation's procedure. No Git history rewrite is needed.

## Human approvals required before integration
| Approval | Who | Status |
|---|---|---|
| Code review of every changed file (this AI review does not count) | Tech lead / second developer | Pending |
| Authentication-boundary changes (admin rule, startup refusals, audit visibility semantics), per `CLAUDE.md` "Permissions" | Manager / tech lead | Pending |
| Policy decisions: admin-set passwords or a two-person rule (R3, R6); who sees denied cross-org and multi-org events, and the backfill of historical audit rows (R4); cross-org staff (O6) | Manager | Pending |
| Accept editing historical `downgrade()` bodies, versus a "no downgrade below X" policy | Tech lead | Pending |
| Decision to fix C1/C2 on this branch before integration (recommended) | Manager / developer | Pending |
| Independent execution of the DB-backed suite and the migration cycle in an isolated environment | Tech lead | Pending |
| Choice of canonical repository and target branch; each commit and push | Manager | Pending; nothing committed or pushed |
| PRIVACY-01 actions | Privacy owner | Pending |

## Recommendation
- **Recommended for integration review:** yes. The direct vulnerabilities in SECURITY-01 and SECURITY-02 are closed, and the code is reviewable.
- **Recommended for integration now:** **no.**
  - SECURITY-03 failed verification (R1, R2).
  - Audit visibility regressions need a decision (R4).
  - The D16 migration heads must be reconciled (R12).
  - Execution evidence for the DB-backed work is not independently confirmed (R15).
- This review makes no claim of production readiness, staging acceptance, live messaging verification, or privacy resolution.

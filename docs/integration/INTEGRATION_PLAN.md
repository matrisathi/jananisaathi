# Integration plan and execution

## Decisions (approved by the user, 21 Nov 2026)
| Question | Decision |
|---|---|
| Canonical repository and base | **Team repository (`origin`)**. Integration branch `integration/w1-w3-consolidation` from `2610823`, with `origin/main` (fetched) merged in, so it can later reach team `main` as a normal pull request |
| Migration reconciliation | Alembic **merge revision** (no edits to existing migrations) |
| Stash (7 Nov UI work) | **Preserved as branch `preserve/ui-polish-stash-2026-11-07`**; not integrated (own reviewed task) |
| Preservation commits | Registration branch: D16 as found + redesign. Security branch: one commit. Audit reports on the integration branch with two redactions. Integration in a temporary worktree removed afterwards |

**Why this base:**
- `2610823` already contains everything committed (team main as of 8 Nov, F004–F038, Week 3).
- The fork's `main` adds no content.
- Merging the team's newer commits, rather than rebasing, keeps every existing commit id, so nothing is rewritten.

## Executed sequence (all local; nothing pushed)
| # | Step | Commit(s) |
|---|---|---|
| 1 | `git fetch origin` (approved). `origin/main` → `773fb25` (#33, #34) | — |
| 2 | Stash preserved as a branch (stash entry left in place) | `preserve/ui-polish-stash-2026-11-07` → `463aaec` |
| 3 | Registration branch: D16 exactly as found (index built from the saved D16 patch, verified byte-identical to the main tree) | `1f1c124` |
| 4 | Registration branch: redesign | `827f703` |
| 5 | Security branch: rounds 1–3 | `3c268cb` |
| 6 | Temporary worktree `jananisaathi-integration`; branch `integration/w1-w3-consolidation` from `2610823` | — |
| 7 | Merge `origin/main` (#33, #34): 4 conflicts resolved (see `CHANGE_INVENTORY.md`) | `598c29a` |
| 8 | Merge `feat/registration-redesign`: 1 conflict (`client.ts`) | `13f75ec` |
| 9 | Merge `security/week1-week3-remediation`: 3 conflicts (`people.py`, `seed_dev.py`, `test_db_grants.py`) | `2299a82` |
| 10 | Integration fixes: merge revision `b7c3e9d1f2a4`; trends audit scope; demo seed guard and `SEED_PASSWORD`; demo seed added to the DB-entry-point tests | `db5e417` |
| 11 | Audit reports (redacted) | `507da86` |
| 12 | Integration reports (this folder) | final commit |

## Security fixes preserved: none discarded
Every fix from `3c268cb` is in the merged code. The combined suite runs each fix's tests (`TEST_REPORT.md`):
- admin self-grant and disabled-account rules
- org-scoped audit view, scope middleware, same-org denial scoping
- fail-closed ENV and the DB-target guard on every entry point (now including the registration demo seed)
- `SEED_PASSWORD`
- 422 sanitising
- held delivery callbacks with lock
- adapter tests
- rollback fixes.

## Registration features preserved
- Six-step wizard, drafts, role restrictions (server-side), duplicate detection
- One-row-per-person search with alternate-number matching. In the merged search, the security audit scope is added after the query.
- Provisional EDD, review, Registration tab
- `test_registration.py` and `test_registration_integration.py`.

## After this branch
- **The single source of truth is `integration/w1-w3-consolidation`.** The temporary integration worktree is removed after the final commit.
- **Retiring the two other worktrees** is the user's decision; all their work is committed. Steps (non-destructive to history):
  - `git worktree remove ../jananisaathi-registration`
  - `git worktree remove ../jananisaathi-remediation`
- **Main working tree:** its uncommitted D16 copy is now redundant (identical to `1f1c124`), and its audit reports are committed (redacted). Cleaning it is the user's call; nothing was deleted.
- **Pushing** the integration branch and opening a PR to team `main` needs the manager's approval and repository write access (audit P0-2).

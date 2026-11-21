# Final integration status: Week 1–3 consolidation

**Date:** 21 Nov 2026. **Canonical baseline:** branch `integration/w1-w3-consolidation`, in the team repository's history: `2610823` + team `main` (`773fb25`) + registration + security. **Not pushed.**

## Status
| Item | State |
|---|---|
| One codebase with everything committed | ✅ team main (#33, #34) + F004–F038 + Week 3 + D16 + registration redesign + security rounds 1–3 + audit reports + these reports |
| One migration history | ✅ single head `b7c3e9d1f2a4` (approved merge revision); fresh, upgrade-from-either-branch, rollback-to-branch-point and rollback-to-base all verified on a disposable DB |
| Security fixes preserved | ✅ none discarded; all security tests run and pass in the combined suite (including round-2/3 DB tests run for the first time) |
| Registration preserved | ✅ wizard, drafts, roles, duplicate check, one-row search with alternate numbers, provisional EDD, review, Registration tab, tests |
| Tests | ✅ backend **757 passed**; frontend **143 passed**; ruff, mypy, tsc clean; build OK; live smoke 11/11 |
| Human review | ❌ none yet: required before integration into team `main` |
| Gates SG1–SG3 | ❌ not accepted (see `W1-W3_CONSOLIDATED_VERIFICATION.md`) |
| Production readiness | ❌ not claimed |

## Local branch map after this work (nothing pushed; no ref deleted)
| Branch | Commit | Role |
|---|---|---|
| `integration/w1-w3-consolidation` | (this commit) | **Canonical baseline for Week 4–5** |
| `feat/registration-redesign` | `827f703` | Merged; can be retired |
| `security/week1-week3-remediation` | `3c268cb` | Merged; can be retired |
| `feat/d05-content-w3-messaging` | `2610823` | Merged (the base) |
| `preserve/ui-polish-stash-2026-11-07` | `463aaec` | **Not merged**: separate reviewed task |
| `origin/feat/team-accounts` (PR #35) | — | Open team PR, not merged; integrate after it lands |

## Blockers and decisions before Week 4–5
| # | Item | Owner | Blocks Week 4–5 start? |
|---|---|---|---|
| 1 | Human code review of `integration/w1-w3-consolidation`, then a PR to team `main` (needs write access, audit P0-2) | Tech lead, manager | **Yes**: Week 4–5 should branch from the reviewed baseline |
| 2 | Push authorisation and repository write access | Manager | Yes (to share the baseline) |
| 3 | Doctor sign-off: D05 (ANC template, urgent wording), D16 (EDD = LMP + 280, trimester boundaries, risk values), M008 roles | Doctor | No for Week 4 engineering; yes for any clinical go-live and SG2 |
| 4 | Policy: admin-created clinical accounts (C3, D-1..D-6); audit visibility (P-A..P-E); historical audit rows | Manager | No |
| 5 | Provider decision (D06): live WhatsApp; SG3 | Manager | No for engineering; yes for SG3 |
| 6 | Staging deployment (AT05, SG1–SG3 manual scripts) | Developers | No for engineering; yes for gates |
| 7 | PRIVACY-01: possibly real photo; owner actions in `docs/security/remediation-week1-week3/PRIVACY_INVESTIGATION.md` | Privacy owner | No (outside the repo), but urgent |
| 8 | Developer local setup: `ENV` required; development needs a **local** database; `SEED_PASSWORD` required. The main tree's `.env` (development + shared DB) will be refused | Developer | **Yes, for running the app locally** |
| 9 | The shared team database's migration state is unknown; record its revision before applying this history anywhere shared | Whoever administers it | No |

## Retiring the extra worktrees (your decision; all content is committed)
> ⚠ **Each worktree has a directory junction** `apps/web/node_modules` pointing at the **main folder's** `node_modules`. Remove the junction **first** with `cmd /c rmdir <worktree>\apps\web\node_modules` (this deletes only the link). Then run `git worktree remove <folder>`. Never delete a worktree folder with a recursive file delete while the junction exists.

- `C:\…\MCH\jananisaathi-registration`: branch committed (`827f703`)
- `C:\…\MCH\jananisaathi-remediation`: branch committed (`3c268cb`)
- `C:\…\MCH\jananisaathi-integration`: this temporary worktree; removed at the end of this task as agreed, after its junction.

**Main working tree** (`jananisaathi`, branch `feat/d05-content-w3-messaging`):
- Its uncommitted D16 copy is identical to commit `1f1c124`.
- Its audit reports are committed (redacted) in `507da86`.
- Nothing was deleted.

**To make it the single workspace on the consolidated baseline:**
1. Move the redundant uncommitted files aside, or discard them, once you are satisfied they are committed.
2. Run `git switch integration/w1-w3-consolidation`.

## Environment left running (local, disposable)
- PostgreSQL clusters on `localhost:5433` and `:5434` (session scratch data).
- The integrated dev servers, stopped before the temporary worktree is removed.

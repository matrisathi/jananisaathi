# Workspace transition report

**Goal:** make `integration/w1-w3-consolidation` @ `baca700` the primary development baseline in the main folder `C:\Users\Lenovo\Documents\MCH\jananisaathi`, without losing work, creating a new clone or worktree, pushing, or touching team `main`.
**Date:** 2026-11-21

## 1. Current state (Verified, read-only)
| Folder | Branch @ commit | State |
|---|---|---|
| `jananisaathi` (main folder) | `feat/d05-content-w3-messaging` @ `2610823` | **26 uncommitted entries** (13 modified, 12 untracked files, 1 untracked directory `docs/audit/` with 7 files) = 32 files |
| `jananisaathi-registration` (worktree) | `feat/registration-redesign` @ `827f703` | clean |
| `jananisaathi-remediation` (worktree) | `security/week1-week3-remediation` @ `3c268cb` | clean |
| `jananisaathi-integration` | — | empty leftover folder (was locked by Windows when the temporary worktree was removed); not a worktree |

**Other state:**
- `integration/w1-w3-consolidation` exists locally at `baca700`. It is **not checked out** in any folder.
- The stash entry `ui-presentation-polish (7 Nov)` is intact and is also preserved as the branch `preserve/ui-polish-stash-2026-11-07` → `463aaec`.
- `2610823..baca700` contains **no dependency manifest changes**, so the existing `.venv` and `node_modules` stay valid after a switch.

## 2. The 26 uncommitted entries (Verified by script)
Each file was compared with `git show` at `1f1c124` (the D16 commit on the registration branch) and at `baca700`. Line endings were normalised.

| Group | Entries | Classification | Evidence |
|---|---|---|---|
| D16 structured registration: the 13 modified files plus 11 untracked files (migration `e4c1…`, `registration.py` router/model/schema, `dating_math.py`, `seed_registration_demo.py`, `test_registration.py`, `dating.ts/.test.ts`, `registrationForm.ts`, `registrationReview.ts`) | 24 entries / 24 files | **Already represented**. Every file is identical to `1f1c124`. At `baca700`, 18 are identical and 6 are newer: the redesign and security work changed them afterwards. | Byte compare |
| `docs/decisions/D16-structured-registration.md` | 1 | **Already represented** (identical at `1f1c124`; at the tip) | Byte compare |
| `docs/audit/` (7 audit/remediation reports) | 1 dir / 7 files | **Represented, except two deliberately redacted fragments.** The tip versions equal these originals after two redactions of sensitive detail (PRIVACY-01). | Compare after redaction |
| The two redacted fragments | (inside `docs/audit/`) | **Unique and sensitive.** They must not enter git. They need a private backup outside the repository. | — |

**Duplicates / no longer required:**
- Every D16 file is a superseded copy of committed work, so it is no longer required in the working tree.
- **Nothing will be deleted.** Per your instruction, the entries are kept (see §3).

**Ignored, not part of the 26 entries, and left untouched:**
- `apps/api/.env`: contains shared-DB credentials. It is **sensitive**. Do not commit or copy it.
- `apps/api/.data/`: contains the PRIVACY-01 photo. It was **not opened, copied or moved**.
- `.venv/` and `node_modules/`
- These files stay in place across a branch switch because they are ignored.

## 3. Why I did not switch automatically
- `git switch integration/w1-w3-consolidation` **refuses**: 11 of the untracked paths and all 13 modified paths also exist on the target branch with different content.
- The switch can only happen after moving these entries out of the working tree. That changes your folder, so you asked for approval first.
- **No switch, stash, commit or file move has been made.**

## 4. Proposed steps (need your approval)
Run these in `C:\Users\Lenovo\Documents\MCH\jananisaathi`:

1. **Private backup outside the repo.** Copy only the 32 listed files (not `.env`, not `.data`) to:
   `C:\Users\Lenovo\Documents\MCH\_localdev\preserved\main-folder-wip-2026-11-21\`
   - Keep the relative paths.
   - This keeps the unredacted audit text outside git.
   - Verify the copy with file hashes.
2. **Set aside in git without losing it.** Run:
   `git stash push -u -m "main-folder-d16-wip-2026-11-21"`
   - `-u` takes only untracked files that are not ignored. `.env`, `.data`, `.venv` and `node_modules` are not touched.
   - Immediately record the stash SHA with `git stash list --format='%H %gs'`.
   - Optionally anchor it with the branch `preserve/main-folder-d16-wip-2026-11-21`, so it survives if the stash is cleared.
   - **Note:** the stash includes the unredacted audit docs. It lives only in the local `.git` and is never pushed, because stashes and the preserve branch are not pushed.
3. `git switch integration/w1-w3-consolidation`
4. **Verify:**
   - HEAD = `baca700` and `git status` is clean.
   - `.env`, `.data`, `.venv` and `node_modules` are untouched (timestamps unchanged).
   - The old stash `ui-presentation-polish` is still listed.
5. **Commit the four integration docs** to `docs/integration/` on this branch, in the main folder. This is one commit, needs approval, and is not pushed.

**Afterwards (optional, separate approval):**
- Retire the two worktrees, whose branches remain intact:
  1. Remove the `apps\web\node_modules` junction in each worktree with `cmd /c rmdir`.
  2. Run `git worktree remove`.
- Delete the empty `jananisaathi-integration` folder.

**Expected local-run behaviour after the switch:**
- The current `apps/api/.env` (`ENV=development` + remote shared DB) is **refused** by the fail-closed DB-target checks. That refusal is intended.
- A local PostgreSQL and a local `.env` are needed (see `W4-W5_READINESS.md` §7).

## 5. Rollback
- To return to the previous state:
  1. `git switch feat/d05-content-w3-messaging`
  2. `git stash apply <recorded SHA>`
- The file backup from step 1 is an independent second copy.

## 6. Outcome (performed 2026-11-21 after approval)
| Step | Result |
|---|---|
| 1. Backup | 32 files copied to `C:\Users\Lenovo\Documents\MCH\_localdev\preserved\main-folder-wip-2026-11-21\`. The file list is next to it as `main-folder-wip-2026-11-21.filelist`. SHA-256 check: **0 mismatches** |
| 2. Stash | `c6a502932a17c86adfb13b055381e0f96fe7a57c` "main-folder-d16-wip-2026-11-21". Verified to contain all **32 files** (tracked changes + untracked parent). Anchored by the local branch `preserve/main-folder-d16-wip-2026-11-21` |
| 3. Switch | The main folder is on `integration/w1-w3-consolidation` @ `baca700` |
| 4. Verify | `git status` clean. `.env` and `.data` modification times unchanged. `.venv` and `node_modules` present. The old stash `463aaec` is still listed |
| Not done | No push. Team `main` untouched. No folder deleted. The worktrees are still in place: retiring them needs a separate approval |

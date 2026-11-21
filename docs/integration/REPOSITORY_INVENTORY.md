# Repository inventory (Phase A, before any change)

**Taken:** 21 Nov 2026, read-only. Remote refs as last fetched on 8 Nov; a fetch was approved and run at the start of Phase B (results in §6).

## 1. Structure
The three folders are **one git repository with three worktrees**, not three repositories. They share all branches, history and the stash.

| Folder | Branch | HEAD | Committed beyond `2610823` | Uncommitted |
|---|---|---|---|---|
| `C:\…\MCH\jananisaathi` (main working tree) | `feat/d05-content-w3-messaging` | `2610823` | 0 | 26 entries: D16 (13 modified + 12 new) and 7 audit reports in `docs/audit/` |
| `C:\…\MCH\jananisaathi-registration` | `feat/registration-redesign` | `2610823` | 0 | 46 paths (+1,112/−252): D16 copy + registration redesign |
| `C:\…\MCH\jananisaathi-remediation` | `security/week1-week3-remediation` | `2610823` | 0 | 72 paths (+604/−70 tracked + new files): security rounds 1–3 |

**Other branches:**
- `main`: local, behind `origin/main`
- `feat/f004-f015-f037-f038`: an ancestor of `2610823`
- `preview`: = `personal/main`
- `ui/presentation-polish`: `644757e`.

**Stash `stash@{0}`** (7 Nov, on `644757e`): 21 web files, +1,070. Team page, Insights redesign, phone/date formatting, chart accessibility, landing polish. **Unique** (e.g. `pages/preview/Team.tsx` exists nowhere else). 12 of its files changed again later on the work line.

**Remotes:**
- `origin`: team repository `matrisathi/jananisaathi`
- `personal`: the developer's fork.

## 2. History and divergence (local refs, 8 Nov)
- `2610823` = `origin/main` (`caf397a`) + 3 commits: `0bcbbc5` F004/F015/F037/F038, `7ea1c5d` baseline audit docs, `2610823` Week 3 messaging + D05 path. It is a fast-forward of the team's main as of 8 Nov.
- `personal/main` (`695852b`) has the **same content** as `2610823` (two merge commits; empty content diff).
- **The team's `main` lacks** Week 3 and F004–F038 (audit P0-2).

## 3. Overlap between the uncommitted streams
- **D16:** the main tree's D16 is **byte-identical** to the copy inside `-registration` (tracked diff identical; all 12 new files identical). The only work unique to the main tree is the 7 audit reports.
- **Files changed by both registration and security:** `routers/people.py` (both rewrote search), `main.py`, `models/__init__.py`, `tests/test_db_grants.py`.
- **Behavioural (non-textual) interactions:** `seed_registration_demo.py` versus the new DB-target guard and the `SEED_PASSWORD` rule; registration routes versus audit scoping; registration's new tables versus the exact-grants test.

## 4. Schema and migration history
| Line | Revisions | Head | Parent of new work |
|---|---|---|---|
| `2610823` | 14 (`c000bd49c621` … `d2b6e8f0a1c3`) | `d2b6e8f0a1c3` | — |
| Registration (D16) | + `e4c1a7b9d2f6`: 14 tables; new columns on person, pregnancy_episode, episode_dating, contact_method; new enums | `e4c1a7b9d2f6` | `d2b6e8f0a1c3` |
| Security | + `f3a8c2d1e7b4` (audit_event org/facility), `a6e9d4b2c8f1` (`pending_delivery_status`); downgrade-only edits to `0001`, `0002`, `79d282bcc5f3` | `a6e9d4b2c8f1` | `d2b6e8f0a1c3` |

Combined, these give **two heads** from the same parent. The tables touched are disjoint, so there is no schema conflict. Whether any shared or hosted database has applied either branch is **unknown** (not inspectable under the rules).

## 5. Sensitive material
| Item | Finding |
|---|---|
| `apps/api/.env` (main tree) | Shared remote DB credentials; **gitignored** and never staged |
| `apps/api/.data/` (main tree) | Local file store holding the PRIVACY-01 file; **gitignored**; not accessed |
| Audit reports | Two fragments (shared DB host region; PRIVACY-01 path fragment), redacted when committed |
| Code and diffs of both streams | Scanned (keys, tokens, hosts, credentials, real-looking phone numbers, sensitive file types): **none**. The only number-like hits were git blob ids in diff headers |

## 6. Verification evidence before integration
| Stream | Evidence |
|---|---|
| Registration | Full backend suite **462 passed** (disposable DB); frontend 142 passed; ruff, mypy, tsc clean; build OK; live smoke test |
| Security | Last full DB run **543 passed**, before rounds 2–3. Round 3: 236 DB-free tests passed. Round-2/3 DB tests never run |
| Combined | Never tested (this integration is the first) |

**Fetch result (Phase B):** `origin/main` moved to `773fb25`, two new commits:
- #33: Insights on real data, `/overview/trends`
- #34: dev seed `nurse1`/`asha1`.

New open branch `origin/feat/team-accounts` (PR #35, unmerged; not integrated). No new migrations on the team side.

## 7. Functionality per line
| Area | `2610823` | + Registration | + Security |
|---|---|---|---|
| Auth, sessions, CSRF | ✓ | — | ✓ 422 sanitising, fail-closed ENV / DB target |
| Org/facility isolation | ✓ | — | ✓ admin self-grant blocked; disabled accounts get no new access |
| Audit | ✓ (actor-based org view: leaky) | — | ✓ org-scoped view |
| Registration | Basic form | ✓ six-step wizard, drafts, duplicate check, Registration tab | — |
| Search | Inner join (phoneless missed) | ✓ one row per person | ✓ scope recorded |
| Week 2 care / records | ✓ | Dating basis fields (D16) | — |
| Week 3 messaging | ✓ (simulated) | — | ✓ early-callback hold; adapter tests |
| Migrations | Rollback to base broken | + D16 | ✓ rollback fixed |

# Change inventory: Week 1–3 consolidation

Branch `integration/w1-w3-consolidation`, from `2610823`. Diff summary versus `2610823`: see `FINAL_INTEGRATION_STATUS.md`.

## 1. What came from where
| Source | Commit(s) | Content |
|---|---|---|
| Team `main` | `fecdd86` (#33), `773fb25` (#34) | `/overview/trends` + real Insights page; dev seed `nurse1`/`asha1` |
| D16 (developer, preserved as found) | `1f1c124` | Structured registration backend, migration `e4c1a7b9d2f6`, web form/review logic, D16 decision |
| Registration redesign | `827f703` | Wizard, Registration tab, search fix, tests, report |
| Security remediation | `3c268cb` | Rounds 1–3 (see `docs/security/remediation-week1-week3/`) |
| This integration | `598c29a`, `13f75ec`, `2299a82` (merges), `db5e417`, `507da86`, report commit | Conflict resolutions, integration fixes, audit reports, these docs |

## 2. Conflict resolutions
| Merge | File | Resolution | Why |
|---|---|---|---|
| Team main | `apps/api/app/scripts/seed_dev.py` (3 hunks) | Keep both: `admin1` + `nurse1`/`asha1` | Additive on both sides |
| Team main | `apps/web/src/api/client.ts` | Keep both: admin/inbox APIs + trends API; restored the `inboxApi` closing `};` that git counted as shared context | Additive; end-of-file conflict |
| Team main | `apps/web/src/App.tsx` | Team's real `pages/Insights` + work line's Admin and Workload routes; preview Insights route dropped | #33 replaced the preview page |
| Team main | `apps/web/src/demo/sample.ts` | Neither sample block kept | Both unused after the merge (#33 replaced the Insights samples; Week 3 replaced the Messages samples) |
| Registration | `apps/web/src/api/client.ts` | Trends API (with its closing `};`) + registration types/API | Both appended at end of file |
| Security | `apps/api/app/api/routers/people.py` | Registration's one-row-per-person query, then security's `note_scope_for_facilities` | Both behaviours required |
| Security | `apps/api/app/scripts/seed_dev.py` | Team's `nurse1`/`asha1` names + security's `DEV_PASSWORD` (refused value) | The merged `main()` has the entry-point DB check, mandatory `SEED_PASSWORD`, no printing, and all five users |
| Security | `apps/api/tests/test_db_grants.py` | Union of both branches' table grants | Exact-grants guard must list every table |

**Auto-merged and checked by reading:**
- `apps/api/app/main.py`: registration router, `AuditScopeMiddleware`, 422 handler and startup check all present.
- `apps/api/app/models/__init__.py`: both model sets exported.
- `apps/api/app/api/routers/overview.py`: team trends and security summary scope.
- `apps/web/src/locales/en.json`: valid JSON, all keys.

## 3. Integration-only changes (`db5e417`)
| File | Change | Reason |
|---|---|---|
| `apps/api/alembic/versions/b7c3e9d1f2a4_merge_registration_and_security.py` (new) | Empty merge revision joining the two heads | Approved reconciliation |
| `apps/api/app/api/routers/overview.py` | `/overview/trends` audit event scoped by the single-organisation rule | Team #33's new endpoint predates the security audit-scope fix; without this its events would be invisible in every org audit view |
| `apps/api/app/scripts/seed_registration_demo.py` | ENV must be development/staging; shared DB-target check before connecting; `SEED_PASSWORD` required (no committed default) | Security fail-closed rules apply to this new D16 script |
| `apps/api/tests/test_db_target_safety.py` | Demo seed added to the entry points checked in subprocesses | Prove the guard above |

## 4. Documentation added
| File | Commit |
|---|---|
| `docs/audit/week-1-to-week-3/*.md` (7, two redactions in `GAPS_AND_BLOCKERS.md`) | `507da86` |
| `docs/integration/*.md` (7, this set) | Final commit |

## 5. Branches and refs created (no ref deleted, nothing pushed)
| Ref | Points to | Purpose |
|---|---|---|
| `preserve/ui-polish-stash-2026-11-07` | `463aaec` (the stash commit) | Keep the 7 Nov UI work safe; the stash entry also remains |
| `feat/registration-redesign` | `827f703` | Committed (was uncommitted) |
| `security/week1-week3-remediation` | `3c268cb` | Committed (was uncommitted) |
| `integration/w1-w3-consolidation` | Final commit | The consolidated baseline |

## 6. Not integrated (deliberately)
| Item | Why |
|---|---|
| `preserve/ui-polish-stash-2026-11-07` | Unreviewed UI work on an older base; 12 conflicting files; user chose to keep it separate |
| `origin/feat/team-accounts` (PR #35) | Open, unmerged team PR; integrate once merged on team `main` |
| Main tree's uncommitted D16 | Identical to `1f1c124`, so integrated through it; the files were left in place |

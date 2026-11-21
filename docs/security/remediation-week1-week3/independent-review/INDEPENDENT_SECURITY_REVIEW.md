# Independent security review: `security/week1-week3-remediation`

**Date:** 21 Nov 2026. **Type:** read-only verification. This is not an approval and not a merge.

## Who reviewed, and how independent it is
- **Primary reviewer:** the same AI agent that wrote the remediation. That is a real conflict of interest; read the conclusions with that in mind.
- **Mitigation:** a separate AI agent reviewed the code **blind**: it was not given the remediation docs or the primary reviewer's conclusions. All of its findings were re-checked before inclusion, and one was refuted.
- **This does not replace** the human tech-lead or second-developer review that `CLAUDE.md` requires.

## Scope and method
- **Branch state:** verified, see §1.
- **Code reading:** every changed and new file, using `git diff`, `git diff -U0` and per-file reads.
- **Executed (no database):**
  - URL-parsing snippets using SQLAlchemy's `make_url` and the psycopg dialect's `create_connect_args`, with no connection made
  - an anyio context-propagation snippet
  - `pytest --noconftest` on the two DB-free test files: **80 passed**.
- **Not executed:** every DB-backed test and every migration, because `conftest.py` runs `alembic upgrade head` and the review rules forbid running migrations. These are classed as **Blocked**, and the author's results are treated as unverified claims.
- **Safety:**
  - No database contacted.
  - Before running tests: no DB environment variables, no `.env`, and no PostgreSQL listening on 5432–5434.
  - No provider calls.
  - The PRIVACY-01 file was not accessed.
  - D16 code was not inspected.
  - No file changed except the six reports in this folder; the working-tree status count was unchanged at 30 before writing them.

## 1. Branch and working state
| Item | Observed |
|---|---|
| Folder | `C:/Users/Lenovo/Documents/MCH/jananisaathi-remediation` (a git worktree of the main repository) |
| Branch | `security/week1-week3-remediation` |
| HEAD | `2610823f33e7…`. **No commits on the branch**; `2610823..HEAD` is empty, and the merge-base with `feat/d05-content-w3-messaging` is `2610823`. |
| Remotes | `origin` = team repository, `personal` = personal fork (same as the main folder) |
| Working tree | 22 modified files; 7 new code/test files (2 migrations, 5 test files); `docs/security/` |
| Ignored local items | `apps/web/node_modules` (a junction to the main folder's `node_modules`), `.mypy_cache`, `.ruff_cache` |
| D16 contamination | None. No D16 file names (`registration.py`, `dating_math.py`, `e4c1a7b9d2f6_*`, `test_registration.py`) are present. |

**The branch name is correct, but the branch contains nothing yet.** All remediation is uncommitted working-tree state in this worktree. Anyone checking out `security/week1-week3-remediation` elsewhere gets plain `2610823`.

## 2. Verdict per finding (detail and evidence in `FINDING_BY_FINDING_VERIFICATION.md`)
| Finding | Classification | One-line reason |
|---|---|---|
| SECURITY-01 Admin self-grant | **Verified with limitations** | Direct self-grant and self-promotion are closed server-side. An admin can still reach records through a second account they create with a password they choose (policy-dependent, Medium). |
| SECURITY-02 Cross-org audit | **Verified with limitations** | No cross-org leak found on any filter, page or `has_more`. Introduced completeness regressions: inbox, search and cross-org caregiver events become invisible to every org. No DB-level enforcement. |
| SECURITY-03 Fail-closed config | **Failed verification** (partially fixed) | API and worker fixed. The local-DB check is bypassable via URL query parameters, and alembic, `seed_dev` and the content scripts still act on a remote DB under `ENV=development`. |
| RELIABILITY-01 Early callback | **Verified with limitations** | Design is correct on static review. Tests not executed here; the advisory lock has no deterministic test. |
| RELIABILITY-02 Real adapter tests | **Verified with limitations** | 41 cases executed here against the real class with a mocked transport. No live integration exists. |
| DATABASE-01 Migration rollback | **Verified with limitations** | Static review sound. Execution not reproduced. The `current_user` assumption remains. |
| PRIVACY-01 Media | **Blocked** | Needs owner action. The documentation's handling is appropriate. |

## 3. Diff review: all concerns
Severity reflects this codebase's context: no production deployment, synthetic data, and a shared team DB that may be misused.

| # | Severity | Introduced / incomplete / pre-existing | File:line | Concern | Evidence | Recommended next action |
|---|---|---|---|---|---|---|
| C1 | **Medium** | Incomplete fix | `alembic/env.py:4-29`; `app/scripts/seed_dev.py:34-39,74-110`; `seed_placeholder_template.py:37`; `setup_messaging_sandbox.py:74`; `load_approved_content.py:241` | Entry points other than the API and worker do not apply the development-requires-local-DB rule. `seed_dev` creates accounts with the committed password and prints it. | [S] | Call `check_env` + `check_development_settings` (or `check_runtime_settings`) from alembic `env.py` and every script. Add tests. |
| C2 | **Medium** | Incomplete fix | `app/core/startup_checks.py:51-57` | The local-DB check inspects `url.host` only. `?host=`, `?hostaddr=`, `?service=` or a hostless URL with `PGHOST` still connect remotely. | [X] dialect output in the finding report | Validate the resolved connect arguments and the `PGHOST`/`PGSERVICE` environment, or reject query-string host parameters in development. |
| C3 | **Medium** (policy-dependent) | Pre-existing; not addressed | `app/api/routers/admin.py` `create_staff` (from `:202`) | An admin creates an account with a password they choose and any role, then signs in as it. This defeats the intent of SECURITY-01. | [S] [R] | Manager decision: no admin-set passwords (invite / forced reset), or a two-person rule for clinical roles. |
| C4 | **Medium** | Introduced | `app/api/routers/inbox.py:94-115`; `people.py` search; `caregivers.py:58-72` | Audit completeness regression. These events are now unscoped and appear in no org view: inbox reads/media/link/assign/reply/close, people search, cross-org caregiver grants (ambiguous scope), and denials of same-org members probing other facilities. | [S] [R] | Record scope in `visible_membership`. Decide how to attribute multi-org and denied events (both orgs? target org?). Add an audit-view test per router. Do not restore actor-based visibility. |
| C5 | Low | Introduced | `admin.py:286` | `change_role` does not refuse a disabled target account; `grant_membership` does (`:262`). | [S] | Apply the same check for consistency. |
| C6 | Low | Introduced | `admin.py:262-263` | The 409 response adds a "disabled" bit to the existing admin-only staff-UUID existence probe. | [S] [R] | Optionally return the same 404 for both, or restrict targets to staff connected to the org (policy O6). |
| C7 | Low (reliability) | Pre-existing, amplified | `app/api/routers/webhooks.py:51-69`; `outbox.py:480-484,526` | The async webhook does synchronous DB work, so advisory-lock waits block the event loop. Opposite-order deliveries across processes can deadlock (retried by the provider; no loss). | [S] [R] | Make the route a sync `def`; acquire locks in sorted ID order. |
| C8 | Low | Introduced | `alembic/versions/79d282bcc5f3…py` downgrade, `0002_app_role_grants.py` downgrade | Default privileges are revoked only `FOR ROLE current_user`. A different downgrading role leaves the default ACL in place. 79d282's revoke has no role-existence guard, unlike 0002's. | [S] [R] | Accept as documented, or revoke for the role recorded at upgrade. Test on a hosted-style role layout. |
| C9 | Low | Introduced | `alembic/versions/f3a8c2d1e7b4…py` | `CREATE INDEX` (not `CONCURRENTLY`) on `audit_event` blocks audit inserts while it builds on a large table. | [S] | Plan before any high-volume environment. |
| C10 | Low | Introduced | `f3a8c2d1e7b4` (whole) | Historical audit rows lose org visibility. A downgrade drops the attribution columns, and they cannot be restored. | [S] | Policy: backfill only where it is unambiguous, or keep a platform-level audit view. |
| C11 | Low (test quality) | Introduced | `tests/test_meta_cloud_provider.py:305`; `tests/test_delivery_callback_race.py` (concurrency test); `tests/test_security_admin_remediation.py:385,406,414` | A test that cannot fail (`repr`); no deterministic lock test; tests reach into private state. | [S] | See `TEST_QUALITY_REVIEW.md`. |
| C12 | Info | Pre-existing | `app/services/messaging/provider.py` (`download_media`) | The bearer token is sent to whatever media URL the lookup returns (no allowlist). | [S] [R] | Allowlist the provider's media hosts. |
| C13 | Info | Pre-existing | `alembic/versions/0002_app_role_grants.py:47`; `seed_dev.py:43` | Refusal messages echo the ENV value. The new code avoids this; ENV is not a secret. | [S] | Optional alignment. |

**Checked, with no concern found:**
- No unrelated modifications: 0 frontend and 0 dependency files changed; no clinical content.
- No secrets or credentials added (0 matches for host, token or key patterns across the diff and new files).
- One new log line, with no ID, number or content (`outbox.py` "delivery status held until the message is recorded"). No new `print`.
- No new dependency. No insecure file handling (no file-store changes).
- Tests touch only the disposable localhost test DB. `test_migration_rollback.py` asserts localhost before creating or dropping its database.
- Docs exist for every change. No D16 work incorporated.

**Refuted claim from the blind review:** *"`test_scope_set_by_the_calling_thread_never_reaches_a_request` passes without the middleware because new threads start with an empty context."* The [X] snippet shows that `anyio.from_thread.start_blocking_portal`, which Starlette's `TestClient` uses, propagates the caller's context into the app (`SET-ON-CALLER-THREAD`). This is consistent with the author's first full-run failure, which was caused by exactly that leak. The test is meaningful.

**Partly refuted:** the blind reviewer called `test_filters_pages_and_counts_never_reach_another_org`'s DENIED-filter assertion "vacuous". Its comment ("Denied attempt inside B") is wrong: a random facility id produces an unscoped event, not a B-scoped one. The assertion still fails under the **original** actor-based query, because that DENIED event's actor is a member of A. So it guards against the original bug, but not against B-scoped denials.

## 4. Overall
- Fixes that withstand review:
  - the direct self-grant block
  - audit-view org isolation (no leak found)
  - the early-callback design
  - the adapter tests
  - the static migration logic.
- **SECURITY-03 does not withstand review as claimed.** The audit's own scenario (development configuration acting on the shared DB through seeds and migrations) is still reachable.
- New issues are completeness and robustness gaps (C4 to C10), not new data-exposure vulnerabilities.

**Recommendation:**
- The branch is **suitable for human integration review**, with C1 to C4 raised as review items.
- It is **not recommended for integration yet**:
  - C1/C2 leave P0-5 open.
  - C4 reduces audit visibility without a documented decision.
  - DB-backed tests and migrations have not been independently executed.
  - Migration-heads integration with D16 is unresolved.
  - Nothing is committed.

Not production-ready. No staging acceptance. No live messaging verified. Privacy not resolved.

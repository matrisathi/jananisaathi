# Week 5 test evidence and final verification

**Run:** 2026-11-21, on the working tree of `w4/sg4-sg5-part1` (Week 4 + Week 5).
**Databases:** disposable local PostgreSQL 16 on `localhost:5433`:
- `matrisathi_test` (recreated by the suite);
- `matrisathi_autogen` (migration work);
- `matrisathi_e2e` (live walkthrough).

No shared database. Synthetic data only. No real message was sent.

## 1. Results
| # | Check | Command | Result |
|---|---|---|---|
| 1 | Week 5 API tests + grants + permissions | `pytest tests/test_sg5_child_care.py tests/test_db_grants.py tests/test_permissions.py` | **26 passed** |
| 2 | Week 4 API tests (re-run after Week 5 changes) | `pytest tests/test_sg4_birth.py` | 28 passed (at the Week 4 checkpoint). **Not re-run** as part of a final full suite (see #3) |
| 3 | **Full backend suite with Week 5 code** | `pytest`, run as 5 sequential chunks (see §5) | **849 passed, 0 failed, 0 skipped** (2026-11-21/22). Run in separate, resource-conscious chunks, **not** one uninterrupted invocation |
| 4 | Lint | `ruff check .` | All checks passed |
| 5 | Backend types | `python -m mypy app` | **No issues in 90 source files** |
| 6 | Migrations | Round trip on a disposable DB for each new revision; `alembic check` | Succeeded; no drift; **single head `2b3c4d5e6f02`** |
| 7 | Frontend types | `npx tsc --noEmit` | exit 0 |
| 8 | Frontend tests | `npx vitest run` | **156 passed** (18 files; includes 7 offline-sync tests) |
| 9 | Build | `npm run build` | built; `dist/sw.js` present |
| 10 | **Live end-to-end** (running uvicorn + HTTP) | `python -m tests.e2e.run_e2e_demo` | **22/22 steps passed** |
| 11 | API log privacy | grep of the uvicorn log | 0 synthetic names; 0 errors. **2 phone numbers in access-log query strings** (pre-existing search design; R-1) |

## 2. What the Week 5 tests prove
| Test | Proves |
|---|---|
| `test_AT19_only_a_clinician_approves_the_plan…` | Nurse and coordinator get 403. There are no doses until a clinician approves. The twin's record is separate |
| `test_AT19_outside_dose_then_verification_then_plan_change…` | An outside dose updates the planned row (no duplicate); a second record gives 409. ASHA cannot verify; verbal evidence is refused. A plan change gives version 2: a moved dose updated, a dropped one cancelled, a new one added; recorded doses untouched; exactly one live row per dose |
| `test_AT19_unknown_dose_stays_unknown…` | Unknown has no date or evidence. "Given here" needs a vaccinator and is verified on entry. Idempotency-Key replay works |
| `test_AT19_measurements_are_raw…` | Raw value and unit with `interpretation: NONE`, and no other fields. A wrong unit gives 422. A correction keeps the original |
| `test_AT19_child_work_continues…` | Episode close is doctor only. After closing, the plan, measurements, contacts and referrals all still work |
| `test_milestones…referrals…` | Reported observation only. Clinician-only referral; idempotent; closing needs a reason |
| `test_other_organisations_cannot…` | 404 on read and write |
| `test_AT29_unverified_guardian…` | Unverified gives no access. Verification needs coordinator or clinician plus evidence. Scope is enforced. Revocation gives no access. No phone is taken |
| `test_AT20_replaying_the_same_draft…` | Three sends give one completion, one measurement, one ledger row. A reused ID with different content gives 409 |
| `test_AT20_a_stale_draft_is_a_conflict…` | After an online change: CONFLICT (also on replay). The newer plan stands and no measurement is added. ASHA cannot see conflicts; the coordinator applies |
| `test_AT20_only_the_assigned_worker…` | Another ASHA gets REJECTED NOT_ASSIGNED. Revoked membership gets REJECTED NOT_A_MEMBER. The contact is unchanged. The audit holds no note text |
| `test_AT20_mother_visits_cannot_carry_child_measurements` | 422 |
| `test_AT21_only_approved_matching_versions…` | Audio language mismatch gives 422. Unapproved publish gives 409. No language review gives 409. Coordinator approval gives 403. Approved but unpublished gives public 404. Published gives 200 with `max-age=3600`. Withdrawal blocks the queued message (`CONTENT_WITHDRAWN`), the public link returns 410 `no-store`, and re-publish gives 409 |
| `test_AT21_final_send_rechecks_content_status` | A withdrawn version linked in a race is blocked at send; the provider is never called |
| `test_publishing_a_new_version_supersedes…` | v1 SUPERSEDED, v2 PUBLISHED. Another organisation gets 404 |
| `drafts.test.ts` | Offline → failed → reconnect twice gives one server record. A retry after a lost response reuses the ID. Conflict and rejection are shown. Drafts are frozen after sending. Per-user storage; cleared on sign-out. No measurements for the mother |

## 3. Live end-to-end output (2026-11-21, API on `127.0.0.1:8001`, DB `matrisathi_e2e`)
```
PASS  1 sign in as synthetic staff (coordinator, doctor, nurse, ASHA, admin)
PASS  setup: second facility and receiving nurse created by the org admin  — 201
PASS  3a registration draft saved server-side  — 201
PASS  2 register a mother through the registration API  — 201
PASS  3b duplicate search finds her by phone (one row per person, never merged)
PASS  3c provisional dating from LMP is pending a clinician
PASS  5 episode and registration summary readable
PASS  6-7 birth recorded; twins are two separate child records
PASS     birth retry with the same key returns the same twins
PASS  8 mother and twin A discharged separately; twin B untouched; nurse refused
PASS  9 separate postpartum and newborn contacts; a missed maternal contact makes one task
PASS  10 transfer pending until the named receiving owner accepts
PASS     after acceptance the receiver opens twin B; the sender no longer can
PASS  11 reported loss on a separate episode pauses its queued pregnancy message at once  — paused=1
PASS     simulated worker: pregnancy message never sent; the mother's own reminder is sent  — queued_before=2, fake_sends=1
PASS  12 mother's episode closed; child records unaffected
PASS  13a outside vaccine recorded with source, then verified (no duplicate of the planned dose)
PASS  13b raw measurement recorded with no interpretation
PASS  14-16 offline draft synced twice: one visit, one measurement
PASS  17 audit metadata holds no names or notes
PASS  18 another facility cannot open twin A
PASS  19 no real message was sent (fake provider only)  — fake sends=1

22/22 steps passed
```
**Note:** the first attempt reached 19 steps and then crashed on a defect in the script's own audit query (a JSON-to-text cast). Its loss step also proved nothing, because no message was queued. Both were fixed in the script, and the run above is the second, complete one.

## 4. Not run
| Check | Reason |
|---|---|
| Browser/E2E automation; real offline reload through the service worker | No browser tooling in the repo; manual checklist in `END_TO_END_DEMO_GUIDE.md` §3 |
| Low-end Android device test (W5-B4) | No device |
| CI, staging | Not pushed or deployed |
| Live provider | D06 |

## 5. Complete backend regression (Week 4 + Week 5 code), in five sequential chunks
**How it was run:**
- `pytest --collect-only` found **849 tests in 47 files**.
- The files were split into 5 chunks, proven to cover every file exactly once.
- Each chunk ran as its own `pytest -q -p no:cacheprovider -rfEs <files>` process, one after another, with nothing heavy alongside.
- No parallel plugin (pytest-xdist is not installed).
- Each chunk recreated the disposable `localhost:5433/matrisathi_test`.

| Chunk | Files | Result | Exit | Duration | Free memory before → after |
|---|---|---|---|---|---|
| 1 | DB-target safety, config fail-closed, staging safety, transitions, both validation suites, Meta provider (7) | **441 passed** | 0 | 14 min 20 s | 0.85 → 1.28 GB |
| 2 | access isolation … files API (15) | **154 passed** | 0 | 24 min 43 s | 1.26 → 1.17 GB |
| 3 | handover … overview trends (11) | **89 passed** | 0 | 4 min 17 s | 1.10 → 1.02 GB |
| 4 | permissions … SG2 acceptance (10) | **118 passed** | 0 | 4 min 18 s | 1.00 → 0.95 GB |
| 5 | SG4 birth, SG5 child care, shared phone, webhook lock (4) | **47 passed** | 0 | 2 min 42 s | 1.86 → 2.16 GB |
| **Total** | **47 files** | **849 passed, 0 failed, 0 skipped** | | | |

**Environmental history (no test or application failure):**
- **Earlier single full run:** stopped by Claude Code because of low memory, at about 47%.
- **Chunk 3, first attempt:** interrupted when a session ended. Re-run in full.
- **Chunk 5, first attempt:** Windows could not start processes (0xC000026B; bash fork failures; 0.32 GB free). PostgreSQL shut itself down, so 47 connection errors occurred and **no test executed**. After memory was freed and PostgreSQL completed crash recovery, chunk 5 ran cleanly.
- **Warning:** the one warning in each chunk is a third-party deprecation (anyio in Starlette's TestClient).


# Evidence index

All evidence is under `docs/verification/e2e-week1-week5/evidence/` unless another path is given. All data is synthetic. Nothing in the evidence comes from a real patient, a live provider or a shared database.

## Environment and baseline

| File | What it is |
|---|---|
| `baseline_snapshot.txt` | Git branch `w4/sg4-sg5-part1`, HEAD `b29c48a`, status hash and file hashes at the start of the campaign (no commits made since) |
| `api_routes.txt`, `openapi.json` | The 159 API routes and the OpenAPI schema of the version under test |
| `route_coverage.json` | Routes called by the campaign: 159 of 159 |
| `campaign_state.json` | Synthetic ids and usernames created by the setup step (no passwords) |

## API campaign results (live uvicorn + fresh local DB `matrisathi_verify`)

| File | Section | Result |
|---|---|---|
| `results_s0_setup.json` | Setup: second facility, staff, second organisation, sandbox channel | 4 PASS |
| `results_s1_week1.json` | Week 1 | 68 PASS |
| `results_s2_week2.json` | Week 2 | 76 PASS |
| `results_s3_week3.json` | Week 3 (fake provider; signed synthetic webhooks) | 49 PASS |
| `results_s4_week4.json` | Week 4 | 68 PASS |
| `results_s5_week5.json` | Week 5 | 54 PASS |
| `results_s6_edge_cross.json` | Routes, boundaries, revocation, concurrency, cross-module, log privacy | 34 PASS, 1 FAIL (X-P02 = D-03) |

## Browser results (headless Edge 158 via CDP; production build)

| File | Part | Result |
|---|---|---|
| `results_browser_A.json` | UI walk-through | 33 PASS |
| `results_browser_P.json` (final), `results_browser_P_run1.json` | Offline preparation | 5 PASS each run |
| `results_browser_B.json` | Offline **reload** with servers stopped | 4 FAIL (D-05) |
| `results_browser_N.json` (final), `results_browser_N_run1.json` | Offline on an open page | 4 PASS each run |
| `results_browser_C_run1.json` | Reconnect/sync/sign-out **before** the D-06 fix | 1 PASS, 3 FAIL (D-06 ×2; harness criterion ×1) |
| `results_browser_C.json` | Reconnect/sync/sign-out **after** the D-06 fix | 4 PASS |
| `browser_offline_draft.json` | The offline draft's metadata (operation id, owner id, state, attempts) as stored in IndexedDB |
| `browser_sync_ledger.txt` | Read-only server query: one `sync_operation` row per browser operation id; 0 duplicate operation ids |
| `screenshots/*.png` | 44 screenshots named by check id (e.g. `O06-offline-reload.png` = D-05; `S04-next-user.png`; `N03-offline-draft.png`) |

## Defects

| File | What it is |
|---|---|
| `defects.json` | D-01 … D-06, with reproduction, expected/actual, root cause, status, fix and regression evidence |

## Regression tests added (in the repository, uncommitted)

| File | Defect | Before the fix → after |
|---|---|---|
| `apps/api/tests/test_malformed_ids.py` | D-01 | 4 failed → 4 pass |
| `apps/api/tests/test_verification_regressions.py::test_D02…` | D-02 | failed → pass |
| `apps/api/tests/test_verification_regressions.py::test_D04…` | D-04 | smoke only (passed before as well); live X-C02b is the real evidence |
| `apps/web/src/lib/offline/drafts.test.ts` (D-06 test) | D-06 | failed → pass |

## Harness (in the repository, uncommitted; not collected by pytest)

| Path | What it is |
|---|---|
| `apps/api/tests/e2e/campaign/core.py` | Guard (refuses any DB other than local `matrisathi_verify`), result recording, HTTP users with CSRF, read-only DB session |
| `apps/api/tests/e2e/campaign/s0_setup.py` … `s6_edge_cross.py` | The section scripts |
| `apps/api/tests/e2e/campaign/browser/cdp_verify.mjs` | Browser driver (parts A, P, B, N, C; R = reset browser app state; D = diagnostic dump) |

## Backend regression

The full-suite results are in `FINAL_VERIFICATION_REPORT.md` §4. The run logs are kept outside the repository, in the session scratch directory (`chunk1.log` … `chunk6.log`).

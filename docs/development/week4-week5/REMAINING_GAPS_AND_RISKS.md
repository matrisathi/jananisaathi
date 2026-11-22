# Remaining gaps, risks and decisions (Weeks 4–5)

## Blockers to gate acceptance (not engineering)
| # | Item | Owner |
|---|---|---|
| B-1 | SG1–SG3 not accepted. Weeks 4–5 were built **at risk** | Manager |
| B-2 | M031: maternal and paediatric review of birth, discharge, loss and transfer; all loss and discharge wording is placeholder | Doctor, paediatric reviewer |
| B-3 | Approved postnatal contact schedule and child vaccine schedule (none encoded; staff enter dates from the approved plan) | Doctor, paediatric reviewer (M039) |
| B-4 | 12 education topic packages (M038) and their language and clinical approvals | Manager, reviewers |
| B-5 | Live provider (D06): AT17 shown only with the simulated provider | Manager |
| B-6 | Staging, CI and a push of this branch | Tech lead (needs your approval) |
| B-7 | Low-end Android device test (W5-B4, M040) | Tester |

## Engineering gaps (honest)
| # | Gap | Why / next step |
|---|---|---|
| G-1 | No browser or E2E automation. The real offline reload with the service worker was not exercised | No Playwright in the repo; a manual checklist is in `END_TO_END_DEMO_GUIDE.md` §3. Adding Playwright needs a dependency approval |
| G-2 | No UI or API path to **send** an education content version as a message; `content_version_id` blocking is tested by linking a queued message directly | Needs an approved "education" template with a link variable (none exists) |
| G-3 | Audio for content is a reference string, not an uploaded file | No public-media store; patient file storage must not be reused |
| G-4 | Adding a baby to an already recorded birth is not supported (correction changes event fields only) | Rare; record via correction plus `POST /children` linked to the episode |
| G-5 | Readmission does not create or revise follow-up tasks automatically | The tracker says "only affected future tasks change"; staff plan contacts manually |
| G-6 | Transfers move open tasks, planned contacts, and (for a mother) open appointments and referrals. Investigations and open referrals of a child (child referrals) are not moved | Extend after the facility procedure is confirmed |
| G-7 | Episode closure reasons are a provisional list | **G11** closure states are undecided |
| G-8 | Guardians have no sign-in; the check endpoint is for staff | **D07** option 3 (no patient/guardian sign-in) |
| G-9 | Discharge records the clinician's own instructions; no approved instruction set is linked | Approved instructions (F023) |
| G-10 | `apps/web/src/pages/preview/Children.tsx` and its sample data remain in the tree but are unused | Remove in a clean-up task |

## Risks
| # | Risk | Mitigation / status |
|---|---|---|
| R-1 | **Access logs keep query strings.** The existing people search (`/people?phone=`) puts a phone number in the uvicorn access log; observed in the live run | Pre-existing (Weeks 1–3). Fix before staging: disable or trim access logs, or move search to POST. Not changed here (out of scope) |
| R-2 | Offline drafts sit unencrypted in IndexedDB on the phone | Only drafts and a minimal caseload; deleted on sign-out. Device rules need tech-lead approval (T016) |
| R-3 | A forced session expiry does not delete drafts | Deliberate, so unsent work is not lost; they stay with the same user only |
| R-4 | A message already handed to WhatsApp before a pause cannot be recalled | Counted as `in_flight_count` and shown on the pause card |
| R-5 | `RECORD_DISCHARGE` (and readmission, confirm, lift) is doctor-only; nurses may also discharge in practice | Decision C2 in `WEEK4_REVIEW_CHECKLIST.md` |
| R-6 | Every role still has `REGISTER_MOTHER` and `RECORD_CHILD_CARE` (ASHA included) | Unchanged role policy (M008) |
| R-7 | The stillbirth auto-pause is a product inference | Listed as C7 for the doctor |
| R-8 | `care_task.episode_id` is now nullable; any future code assuming a task always has an episode must handle child tasks | Covered by tests; type is `UUID \| None` everywhere |

## Policy decisions still open
- D07: patient and guardian access.
- P-A/P-B: cross-organisation audit and sharing; this is why cross-organisation transfer is refused.
- G11 (closure states), G12 (loss/readmission/transfer details).
- D06: messaging provider.
- M008: role limits (ASHA, ANM).

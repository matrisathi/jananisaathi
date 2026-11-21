# Remaining risks, policy decisions and human review

## 1. Residual technical risks (known; not fixed by this patch)
| # | Risk | Why it remains | Suggested owner / action |
|---|---|---|---|
| R1 | **Access logs can contain query strings.** For example, a people-search term typed as a patient name appears in uvicorn's access log | Outside validation errors (F4 scope). It is a logging and hosting decision | Tech lead: disable or trim the access log in staging/production, or move search terms to the body |
| R2 | **The message check skips some values.** Values that look like enum codes (all capitals, e.g. a name typed `PRIYA`) and values shorter than 4 characters are not searched for in messages | Our validators use fixed wording, so the check is defence in depth only. Matching codes would destroy useful messages such as "…only for a completed test" | Peer review: new validators must not interpolate submitted values |
| R3 | **Some database scripts are not detected.** The F5 scan catches direct use (`create_engine`, `SessionLocal`, `app.main`, drivers) in runnable modules under `app/` and `alembic/env.py`. A script that opens a connection **through a helper** in another module, or a script outside `apps/api`, is not detected | No reliable bounded way to follow every call path. Runtime guards still apply where `app.core.db` or `app.main` are imported | Peer review of new scripts |
| R4 | **The `REGISTER_MOTHER` re-check on draft update cannot be reached today.** Every role has the capability | It is defensive. The test removes the capability with a monkeypatch | — |
| R5 | **Less detail when a validation bug causes a 500.** The log now records route, location and type, not the traceback | This is deliberate: the traceback text contains `input_value=…` | Developers reproduce locally with synthetic data |
| R6 | **Historical audit rows are unscoped.** Draft discards recorded before this patch stay unscoped (invisible to org admins) | No data migration was allowed or needed | Policy P-C (historical rows) |
| R7 | **The live picker was not checked.** Nobody checked whether the web team picker offers disabled accounts. The server now refuses them | Out of the backend scope | Browser check at Saturday review |

## 2. Policy decisions still open (unchanged by this patch)
| Decision | Effect here |
|---|---|
| **P-B: cross-organisation refusals.** Who may see refusals that cross organisations? | Cross-org refusals (registration, draft read, draft list) remain **unscoped**, so no organisation's admin sees them. The tests pin this as a *characterization*, not as policy |
| **P-A / P-C / P-D / P-E** (multi-org events, historical rows, retention, export) | Unchanged |
| **C3: admin-created clinical accounts** | Unchanged; F3 did not touch provisioning |
| **Assignment roles** | F3 enforces the existing role mapping (coordinator / doctor / nurse-or-ANM / ASHA). Whether ANM may be the "nurse" on a care team is an M008 clinical-role question, not decided here |

## 3. Human review required
| Item | Reviewer |
|---|---|
| **Authentication-boundary changes:**<br>• draft endpoints now refuse non-authors and lapsed members with audited denials;<br>• draft update re-checks a capability;<br>• care assignment refuses disabled accounts | Tech lead (`CLAUDE.md`: auth-boundary changes) |
| **422 contract change:** `input` never echoed, textual `ctx` dropped | Tech lead + frontend peer |
| **Audit event names and metadata:**<br>• `registration.draft_list` / `draft_read` / `draft_update`;<br>• the `count` / `reason` fields | Tech lead; organisation admin view owner |
| The two edited existing tests in `test_validation_error_sanitizing.py`: assertions changed from "echoed" to "redacted" | Peer reviewer, to confirm the change is a strengthening |
| CI run on the pushed branch | Not run: needs push approval |
| Commit of this patch | Needs your approval; **not committed** |

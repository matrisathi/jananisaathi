# Week 4–5 readiness of the consolidated baseline

**Baseline:** `integration/w1-w3-consolidation` @ `baca700` (+ this report commit). **No Week 4–5 implementation has started.**

## 1. What Week 4–5 are (from `docs/delivery/PHASE_PLAN.md` at the tip)
| Tracker week | Phase | Gate | Scope (summary) | Entry criterion (plan) |
|---|---|---|---|---|
| 4 (23–27 Nov) | 3 Birth & postpartum | SG4 | Birth events, twins, child as own subject, discharge per subject (clinician only), loss pausing messages, transfer with accept step, readmission, postnatal contacts, private wellbeing routing, family-planning notes. Tasks W4-A1..A4, W4-B1..B4 | "Phase 2 gate is accepted, **or** Phase 2 is blocked only on the live provider" |
| 5 (30 Nov–4 Dec) | 4 Child care & field work | SG5 part 1 | Child plan, vaccines with source and verification, measurements, milestones, child referrals, offline field drafts (PWA), content publish/withdraw, guardian. Tasks W5-A1..A4, W5-B1..B4 | "the Phase 3 gate is accepted" |

## 2. Verdict
**Technically:** the baseline is a suitable foundation.
- One codebase and one migration head (`b7c3e9d1f2a4`).
- Backend 757 and frontend 143 tests pass on it.
- Episodes are separate from the mother's identity (needed for birth/child records).
- The structured registration baseline, server-side role capabilities, an org-scoped audit trail, a durable outbox with pause/blocked states, and fail-closed configuration are all in place.

**By the plan:** **Week 4 may not formally start yet.**
- Phase 2 (SG3) is **not accepted**, and its blockers are not only the live provider: no staging run, no human review.
- SG1 and SG2 are also unaccepted.
- Starting Week 4 needs an **explicit manager decision**: either accept or waive these gates, or start "at risk" with the gates tracked.
- Week 5 cannot start until SG4 is accepted.

## 3. Blockers (must be resolved or explicitly waived before Week 4 starts)
| # | Blocker | Owner |
|---|---|---|
| B1 | Human review of the consolidated branch; approval to push it and open a PR to team `main` (developer write access, audit P0-2) | Tech lead, manager |
| B2 | A decision on Week 4 entry with SG1–SG3 unaccepted (accept, waive or start at risk) | Manager |
| B3 | Working local environment on the baseline (see §7); the current main-folder `.env` points at the shared DB and is refused by the fail-closed checks | Developer |

## 4. Dependencies
| Dependency | Needed for | Status |
|---|---|---|
| Single canonical repository with the baseline merged | Everyone working from the same code | Pending B1 |
| Open team PR #35 (`feat/team-accounts`) | Avoid a second divergence | Not merged; integrate before or right after Week 4 starts |
| Staging environment (W1-A4 / W1-B2) | SG1–SG4 acceptance scripts | Never deployed |
| Provider (D06) | SG3; loss pause of *real* messages (SG4 exit uses queued messages) | Undecided; build against the existing simulated outbox |
| `preserve/ui-polish-stash-2026-11-07` | Optional UI polish | Separate reviewed task; do not mix into Week 4 |

## 5. Clinical approvals (doctor / paediatric reviewer)
| Item | Blocks |
|---|---|
| **M031:** birth and loss wording (plan: every loss message stays placeholder until approved) | SG4 acceptance, not engineering |
| D05: ANC template and urgent wording; M015/M023 templates and audio | SG2/SG3 acceptance |
| D16: EDD = LMP + 280, trimester boundaries, risk-status values, assessment roles (M008) | Clinical use of registration data in birth records |
| Postnatal contact schedule (48 h, 7–14 d, 6 wk) as listed in the plan | Must come from approved content, not invented |

## 6. Security and policy decisions
| Decision | Relevance to Week 4–5 |
|---|---|
| Admin-created clinical accounts / second-account path (C3, D-1..D-6) | Discharge and loss are clinician-only actions; account provisioning policy matters more |
| Audit visibility for multi-org, cross-org denials, historical rows (P-A..P-E) | Transfer between teams/facilities creates cross-facility events. **Decide how transfer events are scoped before W4-A4** |
| G11 (closure states), G12 (loss, readmission, transfer) gap decisions | Listed by the plan as "to settle" for Phase 3 |
| D07 patient/caregiver access | Child/guardian access in Week 5 |
| PRIVACY-01 owner actions | Independent, but urgent |

## 7. Required environment (for whoever develops Week 4–5)
| Item | Requirement |
|---|---|
| Database | A **local** PostgreSQL 16 (e.g. `infra/docker-compose.yml`). Use `localhost`/`127.0.0.1`/`::1` URLs with no `host`/`hostaddr`/`service` URL parameters, and no `PGHOST`/`PGHOSTADDR`/`PGSERVICE`/`PGSERVICEFILE`/`PGSYSCONFDIR`. A Unix socket is refused |
| `.env` | `ENV=development` (required), local `DATABASE_URL_APP` / `DATABASE_URL_MIGRATOR`, `MATRISATHI_APP_DB_PASSWORD`. **Not** the shared database |
| Seeding | `SEED_PASSWORD` (≥ 12 chars, not the old committed value), then `seed_dev` (coordinator1, doctor1, admin1, nurse1, asha1) and optionally `seed_registration_demo` (same `SEED_PASSWORD`). Passwords are never printed |
| Migrations | `alembic upgrade head` → `b7c3e9d1f2a4`. New Week 4 migrations must be based on `b7c3e9d1f2a4` (single head; `tests/test_migration_rollback.py::test_single_head`) |
| Tooling | Python 3.12 venv (`uv sync`), Node per `.nvmrc`. No dependency changes in the consolidation |
| Tests | `pytest` needs the disposable test DB on `localhost:5433` (conftest). Full suite ≈ 17 min |

## 8. Integration concerns for Week 4–5 code
- **New endpoints must authorize** with `require_facility_membership` / `roles_at_facility` (or pass `organization_id` explicitly). Otherwise their audit events are unscoped and invisible to org admins. Multi-facility transfer events need the P-A/P-B decision.
- **New tables** must be added to `tests/test_db_grants.py` (exact-grants guard) with explicit grants in the migration.
- **New scripts** that open a DB connection must call `check_entry_point_settings` and be added to `tests/test_db_target_safety.py`.
- **Loss pause** must reuse the existing outbox send-time checks and `BLOCKED` state, not a parallel path. Held delivery callbacks (`pending_delivery_status`) are unaffected.
- **Request schemas** with secret-like field names are redacted by the 422 handler automatically. Avoid such names for non-secret fields (e.g. "token" in a non-secret field name would be hidden from validation errors).
- **`docs/delivery/phases.md` and `progress.md` are stale** (they predate Week 3 and the consolidation). Update them before or at the start of Week 4, as `CLAUDE.md` requires.

# Week 4 test evidence (checkpoint)

- **Run:** 2026-11-21, on the working tree of `w4/sg4-sg5-part1` at the end of Week 4 (before any Week 5 code was collected).
- **Database:** the disposable local PostgreSQL 16 on `localhost:5433`. The suite's `conftest.py` drops and recreates `matrisathi_test`. No shared database.
- **Data:** synthetic only. Messages go only to the in-test `FakeProvider`.

| # | Check | Command | Result |
|---|---|---|---|
| 1 | Week 4 API tests | `pytest tests/test_sg4_birth.py` | **28 passed** |
| 2 | Affected existing suites | `pytest tests/test_messaging_outbox.py tests/test_messaging_inbox.py tests/test_care_api.py tests/test_permissions.py tests/test_db_grants.py tests/test_migration_rollback.py tests/test_handover.py tests/test_sg2_acceptance.py` | **78 passed** |
| 3 | **Full backend suite (Week 4 checkpoint)** | `pytest` | **834 passed**, 0 failed, 1 third-party warning (22 min 16 s). Before Week 4: 806 |
| 4 | Lint | `ruff check .` | All checks passed |
| 5 | Types (backend) | `python -m mypy app` | No issues (83 files at the Week 4 checkpoint) |
| 6 | Migration | upgrade → downgrade `b7c3e9d1f2a4` → upgrade on a disposable DB; `alembic check` | All succeeded; no drift; single head `1a2b3c4d5e01` |
| 7 | Frontend types | `npx tsc --noEmit` | exit 0 |
| 8 | Frontend tests | `npx vitest run` | **149 passed** (143 + 6 new: SG4 helpers, child task grouping, nav) |
| 9 | Build | `npm run build` | built |

## What the Week 4 tests prove
| Test | Proves |
|---|---|
| `test_AT15_twins_are_two_people…` | Two children with distinct person ids. Each is linked to the mother and episode. Siblings are visible to each other |
| `test_AT15_updating_one_twin…` | Twin B is byte-identical after twin A changes (version included). The mother is unchanged. A stale version gives 409 |
| `test_AT15_unknown_facts_stay_unknown` | No date or time is stored when precision is unknown. A time needs an exact date |
| `test_birth_is_recorded_once…` | An Idempotency-Key replay returns the same child; a second birth gives 409; one child row exists |
| `test_birth_correction_keeps…` | The earlier event is kept as history; the children are unchanged |
| `test_who_may_record_a_birth` | ASHA gets 403; another organisation or facility gets 404; denials are audited |
| `test_AT29_child_without_episode…` | No episode, mother or date. A cross-facility mother or episode link gives 422. Another organisation's facility gives 404 |
| `test_AT16_*` | Three subjects with independent discharges. Nurse, coordinator and ASHA get 403. Metric-like fields are ignored |
| `test_AT17_one_twin_loss…` | Only twin A's queued message is BLOCKED. The worker sends the other three. The paused message is not a "failure" |
| `test_AT17_final_send_rechecks…` | A message queued in a race (or retried) is blocked at send time. New enqueues for twin A are refused |
| `test_AT17_in_flight…` | A `SENDING` row at pause time is counted as in flight, not hidden |
| `test_AT17_repeated_report…` | One report and one pause |
| `test_AT17_pregnancy_loss…` | Pregnancy messages are paused; the mother's and the twin's continue |
| `test_confirmation_is_clinician_only…` | Confirm and lift are doctor only. Confirming does not lift. Lifting re-queues nothing |
| `test_a_recorded_stillbirth…` | A stillbirth recorded at birth pauses pregnancy messages; the live twin's continue |
| `test_AT18_transfer_needs_acceptance…` | Pending: the sender keeps access and the receiver does not. The ASHA who is not the owner gets 403. Acceptance moves open tasks (dates kept) but not closed ones. Access follows the record. Re-accept is a no-op |
| `test_AT18_mother_and_child…` | They transfer separately; the sibling stays |
| `test_AT18_transfer_rules` | Another organisation, an owner not at the destination, a disabled owner and an ASHA requester are refused. One pending at a time. A decline moves nothing |
| `test_AT18_readmission…` | Doctor only; the earlier discharge is unchanged |
| `test_missed_maternal_contact…` | Exactly one task for the missed maternal contact; the child's contact completes independently. The task shows on `/tasks` |
| `test_child_tasks_show_the_child…` | The task subject is the child |
| `test_contacts_are_idempotent…` | Key replay returns the same contact. Owner at another facility, a disabled owner and another organisation are refused |
| `test_private_concern…` | Routing to an ASHA is refused. The ASHA sees only a hidden count. The audit holds no text or category |
| `test_family_planning_notes…` | ASHA and coordinator get 403; nurse and doctor are allowed |

## Not run at the Week 4 checkpoint
- **CI:** the branch is not pushed.
- **Staging:** never deployed.
- **Live provider:** D06 is undecided. AT17 is shown with the simulated provider only, which the gate does not accept as live evidence.
- **Browser/E2E:** no browser automation exists in the repo.
  - Manual steps are in `docs/delivery/test-scripts/SG4.md`.
  - A live API walkthrough was run after Week 5; see `WEEK5_TEST_EVIDENCE.md` §3.
- **Clinical and paediatric review:** M031.

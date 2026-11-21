# C7: webhook locking and a deterministic concurrency test

## What the earlier test lacked
`test_delivery_callback_race.py::test_concurrent_callback_and_worker_commit_never_lose_the_status` starts a webhook thread and the worker's final transaction at roughly the same time. Nothing ensures the webhook runs while the worker's step 3 has written the provider ID but **not committed**, the only window the advisory lock exists for. With the lock removed, it would usually still pass.

## Production change (no logic change)
`outbox.process` step 3, for an accepted send, now calls a named function, `outbox.record_submission(db, row, provider_message_id)`, holding exactly the code that was inline before:
1. take the lock
2. set `SUBMITTED`
3. store the ID and `submitted_at`
4. `reconcile_pending`.

This lets a test drive the **production** critical section rather than a copy of it. `ruff` and `mypy` are clean. Behaviour is unchanged by construction (the same statements in the same order, in the caller's transaction).

## New test: `apps/api/tests/test_webhook_lock_deterministic.py`
**DB-backed: implemented, NOT run** (this task allows no database). Collected successfully.

| Test | Critical-section state built | Forced concurrency | Proof of contention | Outcome asserted |
|---|---|---|---|---|
| `test_callback_during_the_workers_uncommitted_step_three_waits_then_applies` | Worker session: row `FOR UPDATE`, `record_submission(...)`, `flush()`. The ID is written, **uncommitted**, and the lock is held (asserted: exactly 1 granted holder in `pg_locks`). | The real signed webhook route (`_post`) is started in a thread | A third connection polls `pg_locks` until a backend shows `granted = false` on this advisory key (`classid` = namespace, `objid` = `hashtext(pid)` as unsigned, `objsubid` = 2) | After the worker commits: webhook 200; row `DELIVERED` with `delivered_at`; no held rows |
| `test_worker_during_the_callbacks_uncommitted_transaction_waits_then_reconciles` | Webhook-side session: `apply_status(..., channel_id=…)` returns `None` (the callback is held, **uncommitted**, lock held) | The worker's `record_submission` is started in a thread | Same `pg_locks` wait condition | After the webhook-side commit: the worker applied exactly 1 held callback; row `DELIVERED`; held row removed |

**Why it is deterministic.** The test never sleeps to "give the other thread time". It proceeds only once PostgreSQL itself reports that the second backend is blocked on this specific lock. The wait limit (30 s) is only an upper bound for failure.

**Why it fails without the lock:**
- *Immediately:* if the second side finishes without ever appearing as a waiter, `_await_contention` fails with "the second side did not block: the advisory lock is missing or ineffective".
- *And on outcome:* without the lock in test 1, the webhook finds no committed row and holds the callback, and the worker has already reconciled. The row stays `SUBMITTED` with an orphan held row, so the final assertions fail too.

**Assumptions to confirm when it is run:**
- the `pg_locks` encoding of two-key advisory locks (PostgreSQL 16 documents `classid` = key1, `objid` = key2, `objsubid` = 2)
- the `hashtext` → unsigned `oid` conversion
- that the in-process `TestClient` webhook blocks inside the advisory-lock call.

## Low-priority reliability findings (section 7): documented, not changed
| Item | Defect or limitation? | Severity | Safe narrow fix? | Decision |
|---|---|---|---|---|
| `async def` webhook does synchronous DB work, so a lock wait blocks that worker process's event loop (pre-existing P3-1, slightly amplified) | Limitation | Low | Move `handle_webhook` and commit into `run_in_threadpool`, or make the route sync (needs raw-body handling) | **Not changed.** It alters the webhook's threading and transaction behaviour, and this task cannot execute DB tests to support it. Proposed for a stage with a test database. |
| Two concurrent deliveries with the same IDs in opposite order (different processes) can deadlock; PostgreSQL aborts one, the webhook returns 500, Meta retries | Limitation (no data loss) | Low | Acquire the advisory locks for all statuses in a payload in sorted ID order before applying | **Not changed.** Same reason; proposed. |
| `CREATE INDEX` (not `CONCURRENTLY`) on `audit_event` in `f3a8c2d1e7b4` blocks audit inserts while it builds | Limitation for large tables | Low now (no production) | Would need a migration edit (`postgresql_concurrently=True` outside a transaction) | **Not changed.** Task §8: migration changes need approval. Proposal: keep as is for empty or small tables; for a large production table, build the index concurrently in a manual pre-step and make the migration `IF NOT EXISTS`. |
| Rollback revokes default privileges only `FOR ROLE current_user` | Limitation | Low | Would need a migration edit | **Not changed** (needs approval). Proposal: document "run downgrades as the same role that ran upgrades", or revoke for every role found in `pg_default_acl` granting to `matrisathi_app`. The latter is a broader revoke and needs review. |

"""Second remediation C7: deterministic proof that the provider-message-ID
advisory lock closes the early-callback race (RELIABILITY-01).

The earlier threaded test (test_delivery_callback_race.py) only *may* hit
the critical window. These tests construct it exactly:

- worker first: the worker's step-3 transaction has run
  `outbox.record_submission` (lock held, provider ID written but NOT
  committed); the real signed webhook is then started in a thread;
- callback first: the webhook's `outbox.apply_status` has run in an open
  transaction (lock held, callback held but NOT committed); the worker's
  `record_submission` is then started in a thread.

Each test then waits, not for a time but for an observable database state:
the second backend appears in `pg_locks` waiting (granted = false) on the
advisory lock with this namespace and this ID's hash. Only after contention
is proved does the first transaction commit. If the lock were removed or
ineffective, the second side would never wait: the test fails at once
("did not block"), and the final state would also be wrong.

Synthetic data and the in-test webhook only. Requires the suite's disposable
local test database (conftest), like the other messaging tests.
"""

import os
import threading
import time
import uuid

import psycopg
import pytest
from sqlalchemy import select

from app.core.config import settings
from app.models.messaging import OutboxMessage, OutboxStatus, PendingDeliveryStatus
from app.services.messaging import outbox
from tests.messaging_helpers import app_sessions
from tests.test_delivery_callback_race import SECRET, _post, _setup, _status

WAIT_LIMIT_SECONDS = 30.0  # upper bound only; the test proceeds as soon as contention is observed
NAMESPACE = 0x4D53  # outbox._ADVISORY_LOCK_NAMESPACE


@pytest.fixture(autouse=True)
def _meta_webhook(monkeypatch):  # type: ignore[no-untyped-def]
    monkeypatch.setattr(settings, "messaging_provider", "meta")
    monkeypatch.setattr(settings, "whatsapp_app_secret", SECRET)
    monkeypatch.setattr(settings, "whatsapp_verify_token", "verify-me")


def _observer() -> psycopg.Connection:
    url = os.environ["DATABASE_URL_MIGRATOR"].replace("postgresql+psycopg://", "postgresql://")
    return psycopg.connect(url, autocommit=True)


def _waiters(conn: psycopg.Connection, pid: str) -> list[int]:
    """Backends waiting (not granted) on this ID's advisory lock. A two-key
    advisory lock appears with classid = key1, objid = key2, objsubid = 2."""
    rows = conn.execute(
        """
        SELECT l.pid FROM pg_locks l
        WHERE l.locktype = 'advisory' AND NOT l.granted AND l.objsubid = 2
          AND l.classid = (%s)::integer::oid
          AND l.objid = ((hashtext(%s)::bigint + 4294967296) %% 4294967296)::text::oid
        """,
        (NAMESPACE, pid),
    ).fetchall()
    return [r[0] for r in rows]


def _holder_count(conn: psycopg.Connection, pid: str) -> int:
    return conn.execute(
        """
        SELECT count(*) FROM pg_locks l
        WHERE l.locktype = 'advisory' AND l.granted AND l.objsubid = 2
          AND l.classid = (%s)::integer::oid
          AND l.objid = ((hashtext(%s)::bigint + 4294967296) %% 4294967296)::text::oid
        """,
        (NAMESPACE, pid),
    ).fetchone()[0]


def _await_contention(conn: psycopg.Connection, pid: str, thread: threading.Thread) -> None:
    deadline = time.monotonic() + WAIT_LIMIT_SECONDS
    while time.monotonic() < deadline:
        if _waiters(conn, pid):
            return
        if not thread.is_alive():
            pytest.fail("the second side did not block: the advisory lock is missing or ineffective")
        time.sleep(0.02)
    pytest.fail("no backend was observed waiting on the advisory lock")


def _final(db, msg_id) -> OutboxMessage:  # type: ignore[no-untyped-def]
    db.expire_all()
    return db.get(OutboxMessage, msg_id)


def _pending(db) -> list[PendingDeliveryStatus]:  # type: ignore[no-untyped-def]
    db.expire_all()
    return list(db.execute(select(PendingDeliveryStatus)).scalars())


def test_callback_during_the_workers_uncommitted_step_three_waits_then_applies(db_session):
    _, msg_id = _setup(db_session)
    pid = f"wamid.DET1.{uuid.uuid4().hex[:10]}"
    observer = _observer()
    worker = app_sessions()()
    try:
        row = worker.execute(select(OutboxMessage).where(OutboxMessage.id == msg_id).with_for_update()).scalar_one()
        assert outbox.record_submission(worker, row, pid) == 0  # nothing held yet
        worker.flush()  # provider ID written, NOT committed; lock held
        assert _holder_count(observer, pid) == 1

        responses: list[int] = []
        hook = threading.Thread(target=lambda: responses.append(_post([_status(pid, "delivered")]).status_code))
        hook.start()
        _await_contention(observer, pid, hook)  # proved: the webhook is blocked on this lock

        worker.commit()
        hook.join(timeout=WAIT_LIMIT_SECONDS)
        assert not hook.is_alive() and responses == [200]
    finally:
        worker.close()
        observer.close()

    row = _final(db_session, msg_id)
    assert row.provider_message_id == pid
    assert row.status is OutboxStatus.DELIVERED and row.delivered_at is not None
    assert _pending(db_session) == []  # applied directly, nothing left held


def test_worker_during_the_callbacks_uncommitted_transaction_waits_then_reconciles(db_session):
    _, msg_id = _setup(db_session)
    pid = f"wamid.DET2.{uuid.uuid4().hex[:10]}"
    channel_id = _final(db_session, msg_id).channel_id
    observer = _observer()
    hook = app_sessions()()
    try:
        # The webhook's own call, in an open transaction: nothing matches yet,
        # so the callback is held (uncommitted) while the lock is held.
        assert outbox.apply_status(hook, pid, "delivered", outbox.now_utc(), channel_id=channel_id) is None
        hook.flush()
        assert _holder_count(observer, pid) == 1

        applied: list[int] = []

        def worker_step_three() -> None:
            with app_sessions()() as worker:
                row = worker.execute(
                    select(OutboxMessage).where(OutboxMessage.id == msg_id).with_for_update()
                ).scalar_one()
                applied.append(outbox.record_submission(worker, row, pid))
                worker.commit()

        t = threading.Thread(target=worker_step_three)
        t.start()
        _await_contention(observer, pid, t)  # proved: the worker is blocked on this lock

        hook.commit()
        t.join(timeout=WAIT_LIMIT_SECONDS)
        assert not t.is_alive() and applied == [1]  # it saw the held callback
    finally:
        hook.close()
        observer.close()

    row = _final(db_session, msg_id)
    assert row.status is OutboxStatus.DELIVERED
    assert _pending(db_session) == []  # reconciled and removed

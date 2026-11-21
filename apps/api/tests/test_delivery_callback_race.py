"""RELIABILITY-01 regression tests (Week 1-3 audit P1-7): a delivery
callback that arrives before the worker has stored the provider message ID
is held and applied, never silently dropped.

All payloads are synthetic and go through the signed webhook route; the
provider is the in-test fake, so nothing is sent anywhere.
"""

import hashlib
import hmac
import json
import threading
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.core.config import settings
from app.main import app
from app.models.care import CareTask
from app.models.messaging import InboundEvent, OutboxMessage, OutboxStatus, PendingDeliveryStatus
from app.services.messaging import outbox
from app.services.messaging.provider import SendResult
from tests.conftest import CSRF_HEADERS
from tests.factories import make_mother, make_world
from tests.messaging_helpers import (
    PHONE_NUMBER_ID,
    FakeProvider,
    app_sessions,
    appointment,
    consent,
    local_time,
    setup_channel,
)

PASSWORD = "synthetic-password-123"
SECRET = "synthetic-app-secret"
TOMORROW_11 = local_time(11) + timedelta(days=1)


@pytest.fixture(autouse=True)
def _meta_webhook(monkeypatch):  # type: ignore[no-untyped-def]
    monkeypatch.setattr(settings, "messaging_provider", "meta")
    monkeypatch.setattr(settings, "whatsapp_app_secret", SECRET)
    monkeypatch.setattr(settings, "whatsapp_verify_token", "verify-me")


def _status(pid: str, status: str, ts: int | None = None) -> dict:
    return {"id": pid, "status": status, "timestamp": str(ts or int(datetime.now(timezone.utc).timestamp()))}


def _post(statuses: list[dict], phone_number_id: str = PHONE_NUMBER_ID):  # type: ignore[no-untyped-def]
    body = json.dumps(
        {
            "object": "whatsapp_business_account",
            "entry": [
                {
                    "id": "WABA",
                    "changes": [
                        {
                            "field": "messages",
                            "value": {
                                "messaging_product": "whatsapp",
                                "metadata": {"phone_number_id": phone_number_id},
                                "statuses": statuses,
                            },
                        }
                    ],
                }
            ],
        }
    ).encode()
    sig = "sha256=" + hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()
    r = TestClient(app).post(
        "/api/v1/webhooks/whatsapp",
        content=body,
        headers={"Content-Type": "application/json", "X-Hub-Signature-256": sig},
    )
    assert r.status_code == 200, r.text
    return r


def _setup(db, phone_number_id: str = PHONE_NUMBER_ID, phone: str = "+919000000801"):  # type: ignore[no-untyped-def]
    w = make_world(db, f"cb{uuid.uuid4().hex[:4]}")
    person, ep = make_mother(db, w, "Synthetic Callback Mother", phone)
    setup_channel(w.org.id, phone_number_id=phone_number_id)
    consent(db, person.id, w.coordinator.id)
    appt = appointment(db, w, ep)
    c = TestClient(app)
    assert c.post(
        "/api/v1/auth/login", json={"username": w.coordinator.username, "password": PASSWORD}, headers=CSRF_HEADERS
    ).status_code == 200
    r = c.post(f"/api/v1/appointments/{appt.id}/reminders", json={}, headers=CSRF_HEADERS)
    assert r.status_code == 201, r.text
    return w, uuid.UUID(r.json()["id"])


def _row(db, msg_id) -> OutboxMessage:  # type: ignore[no-untyped-def]
    db.expire_all()
    return db.get(OutboxMessage, msg_id)


def _pending(db) -> list[PendingDeliveryStatus]:  # type: ignore[no-untyped-def]
    db.expire_all()
    return list(db.execute(select(PendingDeliveryStatus)).scalars())


class CallbackBeforeCommitProvider(FakeProvider):
    """Returns a fixed provider ID and, *before returning*, delivers the
    provider's callbacks through the real webhook: exactly the race the
    audit found (the worker has not yet committed provider_message_id)."""

    def __init__(self, pid: str, statuses: list[str]) -> None:
        super().__init__()
        self.pid = pid
        self.statuses = statuses

    def send_template(self, to, template_name, language, parameters):  # type: ignore[no-untyped-def]
        super().send_template(to, template_name, language, parameters)
        _post([_status(self.pid, s) for s in self.statuses])
        return SendResult(provider_message_id=self.pid)


def test_callback_after_the_message_is_recorded_applies_directly(db_session):
    _, msg_id = _setup(db_session)
    outbox.run_once(app_sessions(), lambda _: FakeProvider(), "w1", now=TOMORROW_11)
    pid = _row(db_session, msg_id).provider_message_id
    _post([_status(pid, "delivered")])
    assert _row(db_session, msg_id).status is OutboxStatus.DELIVERED
    assert _pending(db_session) == []


@pytest.mark.parametrize("statuses,expected", [
    (["sent"], OutboxStatus.SUBMITTED),
    (["sent", "delivered"], OutboxStatus.DELIVERED),
    (["delivered", "read"], OutboxStatus.READ),
    (["failed"], OutboxStatus.FAILED),
])
def test_callback_before_the_message_is_recorded_is_held_then_applied(db_session, statuses, expected):
    _, msg_id = _setup(db_session)
    pid = f"wamid.RACE.{uuid.uuid4().hex[:10]}"
    provider = CallbackBeforeCommitProvider(pid, statuses)
    # The worker reports the state after the held callbacks were applied.
    assert outbox.run_once(app_sessions(), lambda _: provider, "w1", now=TOMORROW_11) == {expected.value: 1}

    row = _row(db_session, msg_id)
    assert row.provider_message_id == pid
    assert row.status is expected
    if expected in (OutboxStatus.DELIVERED, OutboxStatus.READ):
        assert row.delivered_at is not None
    if expected is OutboxStatus.FAILED:
        assert db_session.execute(select(func.count()).select_from(CareTask)).scalar_one() == 1
    assert _pending(db_session) == []  # applied and removed
    assert len(provider.sent) == 1  # never resent


def test_a_held_callback_replayed_by_the_provider_is_not_applied_twice(db_session):
    _, msg_id = _setup(db_session)
    pid = f"wamid.RACE.{uuid.uuid4().hex[:10]}"
    _post([_status(pid, "delivered")])
    _post([_status(pid, "delivered")])  # provider retry
    assert len(_pending(db_session)) == 1
    db_session.expire_all()
    events = db_session.execute(
        select(func.count()).select_from(InboundEvent).where(InboundEvent.provider_event_id == f"status:{pid}:delivered")
    ).scalar_one()
    assert events == 1


def test_duplicate_and_out_of_order_callbacks_after_the_race(db_session):
    _, msg_id = _setup(db_session)
    pid = f"wamid.RACE.{uuid.uuid4().hex[:10]}"
    t0 = int(datetime.now(timezone.utc).timestamp())
    # read arrives first, then delivered, then sent, all before the worker commits
    provider = CallbackBeforeCommitProvider(pid, ["read", "delivered", "sent", "read"])
    outbox.run_once(app_sessions(), lambda _: provider, "w1", now=TOMORROW_11)
    assert _row(db_session, msg_id).status is OutboxStatus.READ
    # Late replays of earlier states never move it back.
    _post([_status(pid, "sent", t0), _status(pid, "delivered", t0)])
    assert _row(db_session, msg_id).status is OutboxStatus.READ


def test_unknown_provider_id_is_held_bounded_and_expires(db_session):
    _setup(db_session)
    unknown = f"wamid.UNKNOWN.{uuid.uuid4().hex[:8]}"
    _post([_status(unknown, s) for s in ("sent", "delivered", "read", "failed", "sent")])
    held = _pending(db_session)
    assert sorted(p.status for p in held) == ["delivered", "failed", "read", "sent"]  # one per status
    assert all(p.provider_message_id == unknown for p in held)

    # Not yet expired: the worker's claim keeps it.
    outbox.run_once(app_sessions(), lambda _: FakeProvider(), "w1", now=datetime.now(timezone.utc))
    assert len(_pending(db_session)) == 4
    # After the time limit the worker deletes it.
    later = datetime.now(timezone.utc) + outbox.PENDING_STATUS_TTL + timedelta(minutes=1)
    outbox.run_once(app_sessions(), lambda _: FakeProvider(), "w1", now=later)
    assert _pending(db_session) == []


@pytest.mark.parametrize("bad", [
    {"id": "", "status": "delivered"},
    {"status": "delivered"},
    {"id": "wamid.X", "status": ""},
    {"id": "wamid.X", "status": "deleted"},
    {"id": "wamid.X", "status": "DELIVERED; DROP TABLE x"},
    {"id": "w" * 200, "status": "delivered"},
    {"id": "wamid.X", "status": "delivered", "timestamp": "not-a-number"},
])
def test_invalid_callbacks_change_nothing_and_are_not_held(db_session, bad):
    _, msg_id = _setup(db_session)
    outbox.run_once(app_sessions(), lambda _: FakeProvider(), "w1", now=TOMORROW_11)
    before = _row(db_session, msg_id).status
    _post([bad])
    assert _row(db_session, msg_id).status is before
    if bad.get("timestamp") == "not-a-number":
        assert len(_pending(db_session)) == 1  # valid id and status; time falls back to now
    else:
        assert _pending(db_session) == []


def test_callback_on_another_organisations_channel_cannot_touch_this_message(db_session):
    """Org B's channel reports a status for org A's provider message ID."""
    _, msg_a = _setup(db_session, phone_number_id="SANDBOX-A", phone="+919000000811")
    outbox.run_once(app_sessions(), lambda _: FakeProvider(), "w1", now=TOMORROW_11)
    pid_a = _row(db_session, msg_a).provider_message_id
    _setup(db_session, phone_number_id="SANDBOX-B", phone="+919000000812")

    _post([_status(pid_a, "failed")], phone_number_id="SANDBOX-B")
    row = _row(db_session, msg_a)
    assert row.status is OutboxStatus.SUBMITTED
    assert row.failed_at is None
    # Held for channel B only; it can never be reconciled onto A's message.
    held = _pending(db_session)
    assert len(held) == 1 and held[0].channel_id != row.channel_id
    assert db_session.execute(select(func.count()).select_from(CareTask)).scalar_one() == 0


def test_held_callback_is_reconciled_only_onto_its_own_message(db_session):
    """Two queued messages; a callback held for the second message's ID must
    not be applied to the first when the first is recorded."""
    _, msg1 = _setup(db_session, phone="+919000000821")
    pid2 = f"wamid.SECOND.{uuid.uuid4().hex[:8]}"
    _post([_status(pid2, "failed")])
    outbox.run_once(app_sessions(), lambda _: FakeProvider(), "w1", now=TOMORROW_11)
    assert _row(db_session, msg1).status is OutboxStatus.SUBMITTED
    assert [p.provider_message_id for p in _pending(db_session)] == [pid2]


def test_unmatched_webhook_for_an_unknown_channel_holds_nothing(db_session):
    _setup(db_session)
    _post([_status("wamid.X", "delivered")], phone_number_id="NOT-A-CHANNEL")
    assert _pending(db_session) == []


def test_concurrent_callback_and_worker_commit_never_lose_the_status(db_session):
    """Interleave the webhook with the worker's final transaction in threads,
    many times; the advisory lock means the status is always applied."""
    for i in range(5):
        channel = f"SANDBOX-CONC-{i}"
        _, msg_id = _setup(db_session, phone_number_id=channel, phone=f"+91900000083{i}")
        pid = f"wamid.CONC.{uuid.uuid4().hex[:10]}"
        start = threading.Barrier(2)

        class Provider(FakeProvider):
            def send_template(self, to, template_name, language, parameters):  # type: ignore[no-untyped-def]
                super().send_template(to, template_name, language, parameters)
                start.wait(timeout=10)
                return SendResult(provider_message_id=pid)

        def hook() -> None:
            start.wait(timeout=10)
            _post([_status(pid, "delivered")], phone_number_id=channel)

        t = threading.Thread(target=hook)
        t.start()
        outbox.run_once(app_sessions(), lambda _: Provider(), f"w{i}", now=TOMORROW_11)
        t.join(timeout=30)
        assert _row(db_session, msg_id).status is OutboxStatus.DELIVERED, f"iteration {i}"
        assert _pending(db_session) == []


def test_logs_do_not_contain_message_content_or_numbers(db_session, caplog):
    _setup(db_session)
    caplog.set_level("DEBUG")
    pid = f"wamid.LOG.{uuid.uuid4().hex[:8]}"
    provider = CallbackBeforeCommitProvider(pid, ["delivered"])
    outbox.run_once(app_sessions(), lambda _: provider, "w1", now=TOMORROW_11)
    text = caplog.text
    assert "9000000801" not in text and "Reminder from" not in text

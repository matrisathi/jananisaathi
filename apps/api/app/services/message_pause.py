"""Subject-scoped message pause after a reported loss (W4-A2/W4-A4; M026,
M028; F026; T015; AT17). Design: docs/decisions/M026-pause-transfer.md.

A pause names one subject: the pregnancy (episode) or one child. It works at
three points, all on the existing outbox:

1. **Start** (`start_pause`): in the reporting transaction, every QUEUED
   message about that subject is locked and set to BLOCKED with reason
   PAUSED_AFTER_LOSS. Rows a worker had already moved to SENDING (or the
   provider already accepted, SUBMITTED) cannot be recalled; they are counted
   as "in flight" and recorded on the pause, never hidden.
2. **Queueing** (`refuse_if_paused`): new messages about a paused subject are
   refused.
3. **Send time** (`paused_reason`, called by `outbox.check_at_send_time`
   inside the worker's locked transaction): a message whose subject is
   paused is blocked even if it was queued in a race, deferred, or retried.

Messages about the mother's own care (subject MOTHER) and about any other
child are never touched. A lifted pause does not re-queue anything:
paused messages stay BLOCKED and staff decide what, if anything, to send.
"""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.birth import MessagePause, PauseSubject
from app.models.messaging import MessageSubject, OutboxMessage, OutboxStatus

PAUSE_REASON = "PAUSED_AFTER_LOSS"
IN_FLIGHT_STATES = (OutboxStatus.SENDING, OutboxStatus.SUBMITTED)


def active_pause(db: Session, *, episode_id: uuid.UUID | None = None, child_id: uuid.UUID | None = None) -> MessagePause | None:
    query = select(MessagePause).where(MessagePause.lifted_at.is_(None))
    if child_id is not None:
        query = query.where(MessagePause.child_id == child_id)
    elif episode_id is not None:
        query = query.where(MessagePause.episode_id == episode_id)
    else:
        return None
    return db.execute(query).scalars().first()


def _subject_filter(subject_kind: PauseSubject, episode_id: uuid.UUID | None, child_id: uuid.UUID | None):  # type: ignore[no-untyped-def]
    if subject_kind is PauseSubject.CHILD:
        return (OutboxMessage.subject_kind == MessageSubject.CHILD) & (OutboxMessage.subject_child_id == child_id)
    return (OutboxMessage.subject_kind == MessageSubject.PREGNANCY) & (OutboxMessage.subject_episode_id == episode_id)


def paused_reason(db: Session, msg: OutboxMessage) -> str | None:
    """The send-time check: PAUSED_AFTER_LOSS if the message's subject is paused."""
    if msg.subject_kind is MessageSubject.CHILD:
        pause = active_pause(db, child_id=msg.subject_child_id)
    elif msg.subject_kind is MessageSubject.PREGNANCY:
        pause = active_pause(db, episode_id=msg.subject_episode_id)
    else:
        return None
    return PAUSE_REASON if pause is not None else None


def is_paused(
    db: Session, subject_kind: MessageSubject, episode_id: uuid.UUID | None, child_id: uuid.UUID | None
) -> bool:
    if subject_kind is MessageSubject.CHILD:
        return active_pause(db, child_id=child_id) is not None
    if subject_kind is MessageSubject.PREGNANCY:
        return active_pause(db, episode_id=episode_id) is not None
    return False


def start_pause(
    db: Session,
    *,
    subject_kind: PauseSubject,
    episode_id: uuid.UUID | None,
    child_id: uuid.UUID | None,
    facility_id: uuid.UUID,
    loss_report_id: uuid.UUID | None,
    staff_user_id: uuid.UUID,
) -> MessagePause:
    """Creates the pause (or returns the active one) and blocks queued
    messages about the subject, in the caller's transaction."""
    existing = active_pause(db, episode_id=episode_id, child_id=child_id)
    pause = existing or MessagePause(
        subject_kind=subject_kind,
        episode_id=episode_id if subject_kind is PauseSubject.PREGNANCY else None,
        child_id=child_id if subject_kind is PauseSubject.CHILD else None,
        facility_id=facility_id,
        loss_report_id=loss_report_id,
        created_by_staff_user_id=staff_user_id,
        paused_count=0,
        in_flight_count=0,
    )
    if existing is None:
        db.add(pause)
        db.flush()
    where = _subject_filter(subject_kind, episode_id, child_id)
    queued = db.execute(
        select(OutboxMessage).where(where, OutboxMessage.status == OutboxStatus.QUEUED).with_for_update()
    ).scalars().all()
    for msg in queued:
        msg.status = OutboxStatus.BLOCKED
        msg.status_reason = PAUSE_REASON
        msg.lease_until = None
    in_flight = db.execute(
        select(func.count()).select_from(OutboxMessage).where(where, OutboxMessage.status.in_(IN_FLIGHT_STATES))
    ).scalar_one()
    pause.paused_count = (pause.paused_count or 0) + len(queued)
    pause.in_flight_count = max(pause.in_flight_count or 0, int(in_flight))
    return pause

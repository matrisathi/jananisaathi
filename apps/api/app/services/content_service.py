"""Content distribution rules (F034, T017): only a PUBLISHED, unexpired
version may be distributed. Used by the public content endpoint and by the
outbox at send time, so a withdrawal stops queued sends and old links."""

import uuid
from datetime import datetime

from sqlalchemy.orm import Session

from app.models.child_care import ContentStatus, ContentVersion

# Documented public-cache limit (AT21): a browser or proxy may keep a copy of
# published public education for at most this long; after a withdrawal an
# old cached copy can survive up to this many seconds, never longer.
PUBLIC_CACHE_SECONDS = 3600


def content_block_reason(db: Session, content_version_id: uuid.UUID, now: datetime) -> str | None:
    c = db.get(ContentVersion, content_version_id)
    if c is None or c.status is ContentStatus.WITHDRAWN:
        return "CONTENT_WITHDRAWN"
    if c.status is not ContentStatus.PUBLISHED:
        return "CONTENT_NOT_PUBLISHED"
    if c.expires_on is not None and now.date() > c.expires_on:
        return "CONTENT_EXPIRED"
    return None

import uuid
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any

from app.core.db import AuditSessionLocal
from app.models.audit import AuditEvent, AuditOutcome


@dataclass(frozen=True)
class _Scope:
    """The organisation and facility whose authority the current request
    has proved (see app.core.deps). `ambiguous_*` is set when one request
    passed checks for two different organisations or facilities: the event
    is then left unscoped rather than attributed to either."""

    organization_id: uuid.UUID | None = None
    facility_id: uuid.UUID | None = None
    ambiguous_organization: bool = False
    ambiguous_facility: bool = False


# A ContextVar is local to one request: FastAPI runs each sync endpoint in a
# worker thread on a *copy* of the request's context, so a value set while one
# request is handled can never be seen by another. Anything recorded outside
# a request (the messaging worker, scripts) is unscoped.
_scope: ContextVar[_Scope] = ContextVar("audit_scope", default=_Scope())


class AuditScopeMiddleware:
    """Pure ASGI middleware: every HTTP request starts with an empty audit
    scope, whatever context the server (or a test client) runs it in, so a
    request can never inherit another caller's organisation."""

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        token = _scope.set(_Scope())
        try:
            await self.app(scope, receive, send)
        finally:
            _scope.reset(token)


def note_authorized_scope(organization_id: uuid.UUID, facility_id: uuid.UUID | None = None) -> None:
    """Called by the authorization helpers when an access check *succeeds*,
    so audit events recorded later in the same request carry the
    organisation (and facility) they belong to."""
    current = _scope.get()
    org, amb_org = current.organization_id, current.ambiguous_organization
    if org is None and not amb_org:
        org = organization_id
    elif org != organization_id:
        org, amb_org = None, True
    fac, amb_fac = current.facility_id, current.ambiguous_facility
    if facility_id is not None:
        if fac is None and not amb_fac:
            fac = facility_id
        elif fac != facility_id:
            fac, amb_fac = None, True
    if amb_org:
        fac, amb_fac = None, True
    _scope.set(_Scope(org, fac, amb_org, amb_fac))


def current_scope() -> tuple[uuid.UUID | None, uuid.UUID | None]:
    s = _scope.get()
    return s.organization_id, s.facility_id


def record_event(
    *,
    actor_staff_user_id: uuid.UUID | None,
    action: str,
    entity_type: str,
    entity_id: str | None,
    outcome: AuditOutcome,
    metadata: dict | None = None,
    organization_id: uuid.UUID | None = None,
    facility_id: uuid.UUID | None = None,
) -> None:
    """Writes and commits an audit row on its own session/transaction.

    Deliberately independent of the caller's request-scoped `db` session: if
    the calling request goes on to fail or roll back (e.g. an authorization
    check denies the operation, or an exception is raised afterwards), this
    audit row must still survive. Using a separate connection/transaction
    that commits immediately guarantees that.

    `organization_id` / `facility_id` default to the scope the request has
    been authorized for. The organisation audit view shows only events whose
    organisation_id matches, so an unscoped event is shown to nobody there.
    """
    if organization_id is None:
        organization_id, scoped_facility = current_scope()
        facility_id = facility_id if facility_id is not None else scoped_facility
    session = AuditSessionLocal()
    try:
        session.add(
            AuditEvent(
                actor_staff_user_id=actor_staff_user_id,
                action=action,
                entity_type=entity_type,
                entity_id=entity_id,
                outcome=outcome,
                metadata_json=metadata or {},
                organization_id=organization_id,
                facility_id=facility_id,
            )
        )
        session.commit()
    finally:
        session.close()

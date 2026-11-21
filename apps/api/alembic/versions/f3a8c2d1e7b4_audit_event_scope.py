"""audit_event records the organisation and facility it belongs to

Revision ID: f3a8c2d1e7b4
Revises: d2b6e8f0a1c3
Create Date: 2026-11-21 00:00:00.000000

SECURITY-02 (audit P1-2): the organisation audit view selected events by
actor, so an administrator could see what a shared staff member did in
another organisation. Events now carry the organisation (and facility) whose
access check the action passed, and the view filters on that.

Both columns are nullable and have no foreign key: existing rows cannot be
attributed reliably, so they stay NULL and are not shown in any
organisation's view (fail closed). The app role's existing table-level
INSERT/SELECT on audit_event covers the new columns; no grant changes.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pg

revision: str = "f3a8c2d1e7b4"
down_revision: str | None = "d2b6e8f0a1c3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("audit_event", sa.Column("organization_id", pg.UUID(as_uuid=True), nullable=True))
    op.add_column("audit_event", sa.Column("facility_id", pg.UUID(as_uuid=True), nullable=True))
    op.create_index("ix_audit_event_org_occurred", "audit_event", ["organization_id", "occurred_at"])


def downgrade() -> None:
    op.drop_index("ix_audit_event_org_occurred", table_name="audit_event")
    op.drop_column("audit_event", "facility_id")
    op.drop_column("audit_event", "organization_id")

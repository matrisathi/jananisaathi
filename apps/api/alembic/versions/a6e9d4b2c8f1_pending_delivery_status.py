"""hold delivery callbacks that arrive before the message ID is stored

Revision ID: a6e9d4b2c8f1
Revises: f3a8c2d1e7b4
Create Date: 2026-11-21 00:10:00.000000

RELIABILITY-01 (audit P1-7): a provider 'sent'/'delivered' callback could
arrive before the worker committed provider_message_id; it was marked
processed and dropped. Such callbacks are now held here, bound to the
channel they arrived on, and applied when the worker stores the ID.

The app role needs DELETE: a held row is deleted once applied, or after a
bounded time if it never matches. It holds no message text or phone number.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pg

from app.core.migration_helpers import READ_WRITE, grant_app_role

revision: str = "a6e9d4b2c8f1"
down_revision: str | None = "f3a8c2d1e7b4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "pending_delivery_status",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("channel_id", pg.UUID(as_uuid=True), sa.ForeignKey("messaging_channel.id"), nullable=False),
        sa.Column("provider_message_id", sa.String(128), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint(
            "channel_id", "provider_message_id", "status", name="uq_pending_delivery_status_channel_pid_status"
        ),
        sa.CheckConstraint(
            "status IN ('sent', 'delivered', 'read', 'failed')", name="ck_pending_delivery_status_status"
        ),
    )
    op.create_index("ix_pending_delivery_status_received", "pending_delivery_status", ["received_at"])
    grant_app_role("pending_delivery_status", READ_WRITE)


def downgrade() -> None:
    op.drop_index("ix_pending_delivery_status_received", table_name="pending_delivery_status")
    op.drop_table("pending_delivery_status")

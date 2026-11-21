"""merge the registration and security-remediation migration branches

Revision ID: b7c3e9d1f2a4
Revises: e4c1a7b9d2f6, a6e9d4b2c8f1
Create Date: 2026-11-21 00:00:00.000000

Week 1-3 consolidation. Two lines of work both branched from d2b6e8f0a1c3:
- e4c1a7b9d2f6 structured registration (D16);
- f3a8c2d1e7b4 -> a6e9d4b2c8f1 security remediation (audit scope, held
  delivery callbacks).
They change different tables, so no schema work is needed: this revision only
joins the two heads. No existing migration was edited or re-pointed, so a
database that already applied either branch upgrades normally. Approved
reconciliation strategy (docs/integration/MIGRATION_RECONCILIATION.md).
"""

from collections.abc import Sequence

revision: str = "b7c3e9d1f2a4"
down_revision: str | Sequence[str] | None = ("e4c1a7b9d2f6", "a6e9d4b2c8f1")
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass

"""Add condition_overrides table.

Each row is a reviewer-set verdict on a specific condition after accepting a challenge.
One override per (scan_id, control_id, condition_name) enforced by a unique constraint.

Revision ID: 0021_add_condition_overrides
Revises: 0020_add_condition_challenges
Create Date: 2026-07-19
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0021_add_condition_overrides"
down_revision: str | None = "0020_add_condition_challenges"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "condition_overrides",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "scan_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("scans.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("control_id", sa.String(50), nullable=False),
        sa.Column("condition_name", sa.String(100), nullable=False),
        sa.Column(
            "challenge_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("condition_challenges.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("overridden_present", sa.Boolean(), nullable=False),
        sa.Column("reviewer_name", sa.String(255), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("scan_id", "control_id", "condition_name", name="uq_override_per_condition"),
    )


def downgrade() -> None:
    op.drop_table("condition_overrides")

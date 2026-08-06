"""Add condition_challenges table.

Each row is a user-submitted challenge on a specific condition of a control.
One challenge per (scan_id, control_id, condition_name) enforced by a unique constraint.

Revision ID: 0020_add_condition_challenges
Revises: 0019_project_assessment
Create Date: 2026-07-19
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0020_add_condition_challenges"
down_revision: str | None = "0019_project_assessment"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "condition_challenges",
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
        sa.Column("user_email", sa.String(320), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("reviewer_note", sa.Text(), nullable=True),
        sa.Column("reviewed_by", sa.String(255), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("scan_id", "control_id", "condition_name", name="uq_challenge_per_condition"),
    )


def downgrade() -> None:
    op.drop_table("condition_challenges")

"""Add human-in-the-loop review fields to control_results.

Lets a person make the final call on low-confidence controls: `review_status`
tracks the state (auto / pending_review / confirmed / overridden), and the
human decision is stored alongside (final_outcome, reviewer, note, timestamp).

Revision ID: 0012_review_fields
Revises: 0011_add_llm_cache
Create Date: 2026-06-20
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0012_review_fields"
down_revision: str | None = "0011_add_llm_cache"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "control_results",
        sa.Column("review_status", sa.String(20), nullable=False, server_default="auto"),
    )
    op.add_column("control_results", sa.Column("final_outcome", sa.String(20), nullable=True))
    op.add_column("control_results", sa.Column("reviewer", sa.String(255), nullable=True))
    op.add_column("control_results", sa.Column("reviewer_note", sa.Text(), nullable=True))
    op.add_column(
        "control_results",
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("control_results", "reviewed_at")
    op.drop_column("control_results", "reviewer_note")
    op.drop_column("control_results", "reviewer")
    op.drop_column("control_results", "final_outcome")
    op.drop_column("control_results", "review_status")

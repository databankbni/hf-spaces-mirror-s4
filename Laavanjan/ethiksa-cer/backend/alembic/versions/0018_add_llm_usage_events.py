"""Add llm_usage_events table for per-call token tracking.

Revision ID: 0018_add_llm_usage_events
Revises: 0017_add_cache_mode_to_scans
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0018_add_llm_usage_events"
down_revision: str | None = "0017_add_cache_mode_to_scans"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "llm_usage_events",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("scan_id", sa.dialects.postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("control_id", sa.String(length=50), nullable=False),
        sa.Column("stage", sa.String(length=10), nullable=False),
        sa.Column("prompt_kind", sa.String(length=40), nullable=False),
        sa.Column("model", sa.String(length=60), nullable=False),
        sa.Column("input_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("output_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("cache_hit", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["scan_id"], ["scans.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_llm_usage_events_scan_id", "llm_usage_events", ["scan_id"])


def downgrade() -> None:
    op.drop_index("ix_llm_usage_events_scan_id", table_name="llm_usage_events")
    op.drop_table("llm_usage_events")

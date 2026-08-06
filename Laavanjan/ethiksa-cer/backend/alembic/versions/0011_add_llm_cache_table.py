"""Add llm_cache table — persistent determinism cache for S5/S9 LLM calls.

Moves the LLM idempotency cache out of the ephemeral ``.s9_cache`` directory
and into Postgres so it survives restarts (e.g. on Hugging Face Spaces) and is
shared across workers. See app/models/llm_cache.py and app/pipeline/s9_cache.py.

Revision ID: 0011_add_llm_cache
Revises: 0010_drop_criteria
Create Date: 2026-06-20
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0011_add_llm_cache"
down_revision: str | None = "0010_drop_criteria"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "llm_cache",
        sa.Column("key", sa.String(64), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("key"),
    )


def downgrade() -> None:
    op.drop_table("llm_cache")

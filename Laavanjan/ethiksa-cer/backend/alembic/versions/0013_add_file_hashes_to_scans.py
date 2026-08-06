"""Add file_hashes column to scans for incremental re-scan support.

Stores a {path: sha256} map so a subsequent scan can diff at the file level
instead of only knowing the combined workspace_hash changed.

Revision ID: 0013_add_file_hashes
Revises: 0012_review_fields
Create Date: 2026-06-27
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0013_add_file_hashes"
down_revision: str | None = "0012_review_fields"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "scans",
        sa.Column("file_hashes", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("scans", "file_hashes")

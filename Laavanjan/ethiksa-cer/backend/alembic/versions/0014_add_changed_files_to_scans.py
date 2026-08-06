"""Add changed_files column to scans for incremental re-scan diff reporting.

Stores [{path, status}] where status is modified/added/deleted — used by
the scan progress UI and backend logs to show exactly what changed.

Revision ID: 0014_add_changed_files
Revises: 0013_add_file_hashes
Create Date: 2026-06-27
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0014_add_changed_files"
down_revision: str | None = "0013_add_file_hashes"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "scans",
        sa.Column("changed_files", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("scans", "changed_files")

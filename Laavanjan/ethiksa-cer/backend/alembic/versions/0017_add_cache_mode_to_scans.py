"""Add cache provenance mode to scans.

Revision ID: 0017_add_cache_mode_to_scans
Revises: 0016_add_users_and_admin_audit
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0017_add_cache_mode_to_scans"
down_revision: str | None = "0016_add_users_and_admin_audit"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("scans", sa.Column("cache_mode", sa.String(length=30), nullable=False, server_default="fresh"))
    op.alter_column("scans", "cache_mode", server_default=None)


def downgrade() -> None:
    op.drop_column("scans", "cache_mode")
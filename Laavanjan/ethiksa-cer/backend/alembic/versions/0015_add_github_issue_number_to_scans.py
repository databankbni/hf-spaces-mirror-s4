"""Add github_issue_number to scans for GitHub write-back tracking.

Stores the GitHub issue number created after each scan completes so that
a subsequent re-scan can close the old issue before opening a new one.

Revision ID: 0015_add_github_issue_number
Revises: 0014_add_changed_files
Create Date: 2026-06-27
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0015_add_github_issue_number"
down_revision: str | None = "0014_add_changed_files"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "scans",
        sa.Column("github_issue_number", sa.Integer(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("scans", "github_issue_number")

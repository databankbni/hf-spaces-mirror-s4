"""Drop pass_criteria / partial_criteria / missing_criteria from controls.

The deterministic mapper now reads ONLY the `conditions` JSONB list to
decide pass/partial/missing. The free-text criteria fields are no longer
consulted by any code path and are removed to keep the schema honest.

Downgrade re-adds the columns as empty strings so the table shape is
recoverable, but the original text is gone — restore from a backup or
re-seed from a registry JSON that still contains them.

Revision ID: 0010_drop_criteria
Revises: 0009_control_conditions
Create Date: 2026-06-13
"""

from alembic import op
import sqlalchemy as sa


revision = "0010_drop_criteria"
down_revision = "0009_control_conditions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_column("controls", "pass_criteria")
    op.drop_column("controls", "partial_criteria")
    op.drop_column("controls", "missing_criteria")


def downgrade() -> None:
    op.add_column(
        "controls",
        sa.Column("pass_criteria", sa.Text(), nullable=False, server_default=""),
    )
    op.add_column(
        "controls",
        sa.Column("partial_criteria", sa.Text(), nullable=False, server_default=""),
    )
    op.add_column(
        "controls",
        sa.Column("missing_criteria", sa.Text(), nullable=False, server_default=""),
    )

"""Add `conditions` JSONB column to controls.

Stores the positive yes/no checks the LLM verifier answers per-condition.
The deterministic mapper rolls those booleans up into pass/partial/missing
(see app/pipeline/s5_llm_runner.py and app/pipeline/s9_llm.py).

Revision ID: 0009_control_conditions
Revises: 0008_llm_scan_columns
Create Date: 2026-06-13
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB


revision = "0009_control_conditions"
down_revision = "0008_llm_scan_columns"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "controls",
        sa.Column(
            "conditions",
            JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )


def downgrade() -> None:
    op.drop_column("controls", "conditions")

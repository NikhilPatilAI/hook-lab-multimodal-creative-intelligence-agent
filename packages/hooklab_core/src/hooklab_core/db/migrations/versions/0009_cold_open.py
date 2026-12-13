"""Prompted cold open: the moment a creator asks Hook Surgeon to open on.

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-13
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("surgeon_runs", sa.Column("cold_open_phrase", sa.Text, nullable=True))


def downgrade() -> None:
    op.drop_column("surgeon_runs", "cold_open_phrase")

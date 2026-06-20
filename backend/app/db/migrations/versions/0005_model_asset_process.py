"""Add process id for real model asset tasks.

Revision ID: 0005_model_asset_process
Revises: 0004_model_asset_tasks
Create Date: 2026-06-18
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0005_model_asset_process"
down_revision = "0004_model_asset_tasks"
branch_labels = None
depends_on = None


def _columns(table_name: str) -> set[str]:
    return {column["name"] for column in sa.inspect(op.get_bind()).get_columns(table_name)}


def upgrade() -> None:
    if "process_id" not in _columns("model_asset_tasks"):
        op.add_column("model_asset_tasks", sa.Column("process_id", sa.Integer()))


def downgrade() -> None:
    if "process_id" in _columns("model_asset_tasks"):
        op.drop_column("model_asset_tasks", "process_id")

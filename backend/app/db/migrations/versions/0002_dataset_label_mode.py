"""Add dataset label mapping fields.

Revision ID: 0002_dataset_label_mode
Revises: 0001_initial_platform_schema
Create Date: 2026-06-18
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0002_dataset_label_mode"
down_revision = "0001_initial_platform_schema"
branch_labels = None
depends_on = None


def _column_names(table_name: str) -> set[str]:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    return {column["name"] for column in inspector.get_columns(table_name)}


def upgrade() -> None:
    columns = _column_names("dataset_versions")
    if "label_mode" not in columns:
        op.add_column(
            "dataset_versions",
            sa.Column("label_mode", sa.String(length=64), nullable=False, server_default="directory_name"),
        )
    if "label_map" not in columns:
        op.add_column(
            "dataset_versions",
            sa.Column("label_map", sa.JSON(), nullable=False, server_default="[]"),
        )


def downgrade() -> None:
    columns = _column_names("dataset_versions")
    if "label_map" in columns:
        op.drop_column("dataset_versions", "label_map")
    if "label_mode" in columns:
        op.drop_column("dataset_versions", "label_mode")

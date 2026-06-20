"""Add configurable agent settings.

Revision ID: 0006_agent_settings
Revises: 0005_model_asset_process
Create Date: 2026-06-18
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0006_agent_settings"
down_revision = "0005_model_asset_process"
branch_labels = None
depends_on = None


def _table_names() -> set[str]:
    return set(sa.inspect(op.get_bind()).get_table_names())


def _index_names(table_name: str) -> set[str]:
    if table_name not in _table_names():
        return set()
    return {index["name"] for index in sa.inspect(op.get_bind()).get_indexes(table_name)}


def upgrade() -> None:
    if "agent_settings" not in _table_names():
        op.create_table(
            "agent_settings",
            sa.Column("agent_key", sa.String(length=128), primary_key=True),
            sa.Column("provider_config_id", sa.String(length=64)),
            sa.Column("system_prompt", sa.Text(), nullable=False, server_default=""),
            sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("notes", sa.Text(), nullable=False, server_default=""),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
    if "ix_agent_settings_provider_config_id" not in _index_names("agent_settings"):
        op.create_index("ix_agent_settings_provider_config_id", "agent_settings", ["provider_config_id"])


def downgrade() -> None:
    if "agent_settings" in _table_names():
        op.drop_table("agent_settings")

"""Add agent runtime configuration columns.

Revision ID: 0008_agent_runtime_config
Revises: 0007_generated_plans
Create Date: 2026-06-18
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0008_agent_runtime_config"
down_revision = "0007_generated_plans"
branch_labels = None
depends_on = None


def _table_names() -> set[str]:
    return set(sa.inspect(op.get_bind()).get_table_names())


def _column_names(table_name: str) -> set[str]:
    if table_name not in _table_names():
        return set()
    return {column["name"] for column in sa.inspect(op.get_bind()).get_columns(table_name)}


def _add_column_once(table_name: str, column: sa.Column) -> None:
    if column.name not in _column_names(table_name):
        op.add_column(table_name, column)


def upgrade() -> None:
    if "agent_settings" not in _table_names():
        return
    _add_column_once("agent_settings", sa.Column("runtime_type", sa.String(length=64), nullable=False, server_default="api"))
    _add_column_once("agent_settings", sa.Column("local_service_type", sa.String(length=64), nullable=False, server_default=""))
    _add_column_once("agent_settings", sa.Column("local_base_url", sa.Text(), nullable=False, server_default=""))
    _add_column_once("agent_settings", sa.Column("local_model_name", sa.String(length=255), nullable=False, server_default=""))
    _add_column_once("agent_settings", sa.Column("local_model_path", sa.Text(), nullable=False, server_default=""))


def downgrade() -> None:
    if "agent_settings" not in _table_names():
        return
    columns = _column_names("agent_settings")
    for name in ["local_model_path", "local_model_name", "local_base_url", "local_service_type", "runtime_type"]:
        if name in columns:
            op.drop_column("agent_settings", name)

"""Add training environment and command fields.

Revision ID: 0009_training_environment_commands
Revises: 0008_agent_runtime_config
Create Date: 2026-06-18
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0009_training_environment_commands"
down_revision = "0008_agent_runtime_config"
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
    if "training_plans" not in _table_names():
        return
    _add_column_once("training_plans", sa.Column("environment_setup", sa.JSON(), nullable=False, server_default=sa.text("'[]'")))
    _add_column_once("training_plans", sa.Column("training_commands", sa.JSON(), nullable=False, server_default=sa.text("'[]'")))
    _add_column_once("training_plans", sa.Column("validation_commands", sa.JSON(), nullable=False, server_default=sa.text("'[]'")))


def downgrade() -> None:
    if "training_plans" not in _table_names():
        return
    columns = _column_names("training_plans")
    for name in ["validation_commands", "training_commands", "environment_setup"]:
        if name in columns:
            op.drop_column("training_plans", name)

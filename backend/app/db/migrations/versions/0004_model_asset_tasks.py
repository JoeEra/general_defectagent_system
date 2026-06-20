"""Add model asset download and fine-tune task table.

Revision ID: 0004_model_asset_tasks
Revises: 0003_llm_agent_configuration
Create Date: 2026-06-18
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0004_model_asset_tasks"
down_revision = "0003_llm_agent_configuration"
branch_labels = None
depends_on = None


def _table_names() -> set[str]:
    return set(sa.inspect(op.get_bind()).get_table_names())


def _index_names(table_name: str) -> set[str]:
    if table_name not in _table_names():
        return set()
    return {index["name"] for index in sa.inspect(op.get_bind()).get_indexes(table_name)}


def _create_index_once(name: str, table_name: str, columns: list[str]) -> None:
    if name not in _index_names(table_name):
        op.create_index(name, table_name, columns)


def upgrade() -> None:
    if "model_asset_tasks" not in _table_names():
        op.create_table(
            "model_asset_tasks",
            sa.Column("task_id", sa.String(length=64), primary_key=True),
            sa.Column("project_id", sa.String(length=64), sa.ForeignKey("projects.project_id"), nullable=False),
            sa.Column("task_type", sa.String(length=64), nullable=False),
            sa.Column("status", sa.String(length=64), nullable=False, server_default="queued"),
            sa.Column("progress", sa.Float(), nullable=False, server_default="0"),
            sa.Column("command", sa.Text(), nullable=False, server_default=""),
            sa.Column("target_dir", sa.Text(), nullable=False, server_default=""),
            sa.Column("plan", sa.JSON(), nullable=False, server_default="{}"),
            sa.Column("logs", sa.JSON(), nullable=False, server_default="[]"),
            sa.Column("error_message", sa.Text()),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
    _create_index_once("ix_model_asset_tasks_project_id", "model_asset_tasks", ["project_id"])
    _create_index_once("ix_model_asset_tasks_task_type", "model_asset_tasks", ["task_type"])
    _create_index_once("ix_model_asset_tasks_status", "model_asset_tasks", ["status"])


def downgrade() -> None:
    if "model_asset_tasks" in _table_names():
        op.drop_table("model_asset_tasks")

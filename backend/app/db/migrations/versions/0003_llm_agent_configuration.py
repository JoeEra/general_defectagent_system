"""Add LLM provider configuration and agent task tables.

Revision ID: 0003_llm_agent_configuration
Revises: 0002_dataset_label_mode
Create Date: 2026-06-18
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0003_llm_agent_configuration"
down_revision = "0002_dataset_label_mode"
branch_labels = None
depends_on = None


def _table_names() -> set[str]:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    return set(inspector.get_table_names())


def _index_names(table_name: str) -> set[str]:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if table_name not in _table_names():
        return set()
    return {index["name"] for index in inspector.get_indexes(table_name)}


def _create_index_once(name: str, table_name: str, columns: list[str]) -> None:
    if name not in _index_names(table_name):
        op.create_index(name, table_name, columns)


def upgrade() -> None:
    tables = _table_names()
    if "llm_provider_configs" not in tables:
        op.create_table(
            "llm_provider_configs",
            sa.Column("config_id", sa.String(length=64), primary_key=True),
            sa.Column("name", sa.String(length=255), nullable=False),
            sa.Column("provider", sa.String(length=64), nullable=False),
            sa.Column("model_name", sa.String(length=255), nullable=False),
            sa.Column("base_url", sa.Text()),
            sa.Column("api_key", sa.Text(), nullable=False, server_default=""),
            sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("monthly_budget_cny", sa.Float(), nullable=False, server_default="0"),
            sa.Column("used_budget_cny", sa.Float(), nullable=False, server_default="0"),
            sa.Column("notes", sa.Text(), nullable=False, server_default=""),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
    _create_index_once("ix_llm_provider_configs_provider", "llm_provider_configs", ["provider"])
    _create_index_once("ix_llm_provider_configs_is_default", "llm_provider_configs", ["is_default"])

    tables = _table_names()
    if "llm_usage_events" not in tables:
        op.create_table(
            "llm_usage_events",
            sa.Column("usage_event_id", sa.String(length=64), primary_key=True),
            sa.Column("config_id", sa.String(length=64), sa.ForeignKey("llm_provider_configs.config_id"), nullable=False),
            sa.Column("project_id", sa.String(length=64)),
            sa.Column("task_type", sa.String(length=128), nullable=False),
            sa.Column("prompt_tokens", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("completion_tokens", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("estimated_cost_cny", sa.Float(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
    _create_index_once("ix_llm_usage_events_config_id", "llm_usage_events", ["config_id"])
    _create_index_once("ix_llm_usage_events_project_id", "llm_usage_events", ["project_id"])

    tables = _table_names()
    if "agent_tasks" not in tables:
        op.create_table(
            "agent_tasks",
            sa.Column("task_id", sa.String(length=64), primary_key=True),
            sa.Column("project_id", sa.String(length=64)),
            sa.Column("task_type", sa.String(length=128), nullable=False),
            sa.Column("title", sa.String(length=255), nullable=False),
            sa.Column("status", sa.String(length=64), nullable=False, server_default="pending"),
            sa.Column("steps", sa.JSON(), nullable=False, server_default="[]"),
            sa.Column("result", sa.JSON(), nullable=False, server_default="{}"),
            sa.Column("provider_config_id", sa.String(length=64)),
            sa.Column("error", sa.Text()),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
    _create_index_once("ix_agent_tasks_project_id", "agent_tasks", ["project_id"])
    _create_index_once("ix_agent_tasks_task_type", "agent_tasks", ["task_type"])
    _create_index_once("ix_agent_tasks_status", "agent_tasks", ["status"])
    _create_index_once("ix_agent_tasks_provider_config_id", "agent_tasks", ["provider_config_id"])


def downgrade() -> None:
    for table_name in ["agent_tasks", "llm_usage_events", "llm_provider_configs"]:
        if table_name in _table_names():
            op.drop_table(table_name)

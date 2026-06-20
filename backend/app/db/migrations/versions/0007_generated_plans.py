"""Add generated plan history table.

Revision ID: 0007_generated_plans
Revises: 0006_agent_settings
Create Date: 2026-06-18
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0007_generated_plans"
down_revision = "0006_agent_settings"
branch_labels = None
depends_on = None


def _table_names() -> set[str]:
    return set(sa.inspect(op.get_bind()).get_table_names())


def _index_names(table_name: str) -> set[str]:
    if table_name not in _table_names():
        return set()
    return {index["name"] for index in sa.inspect(op.get_bind()).get_indexes(table_name)}


def upgrade() -> None:
    if "generated_plans" not in _table_names():
        op.create_table(
            "generated_plans",
            sa.Column("plan_id", sa.String(length=64), primary_key=True),
            sa.Column("project_id", sa.String(length=64), nullable=False),
            sa.Column("plan_type", sa.String(length=64), nullable=False),
            sa.Column("title", sa.String(length=255), nullable=False),
            sa.Column("status", sa.String(length=64), nullable=False, server_default="generated"),
            sa.Column("summary", sa.Text(), nullable=False, server_default=""),
            sa.Column("source", sa.String(length=128), nullable=False, server_default="system"),
            sa.Column("payload", sa.JSON(), nullable=False, server_default="{}"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["project_id"], ["projects.project_id"]),
        )
    if "ix_generated_plans_project_id" not in _index_names("generated_plans"):
        op.create_index("ix_generated_plans_project_id", "generated_plans", ["project_id"])
    if "ix_generated_plans_plan_type" not in _index_names("generated_plans"):
        op.create_index("ix_generated_plans_plan_type", "generated_plans", ["plan_type"])
    if "ix_generated_plans_status" not in _index_names("generated_plans"):
        op.create_index("ix_generated_plans_status", "generated_plans", ["status"])


def downgrade() -> None:
    if "generated_plans" in _table_names():
        op.drop_table("generated_plans")

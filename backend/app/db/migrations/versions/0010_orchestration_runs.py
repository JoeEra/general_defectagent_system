"""Add orchestration run, step and approval records.

Revision ID: 0010_orchestration_runs
Revises: 0009_training_environment_commands
Create Date: 2026-07-15
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "0010_orchestration_runs"
down_revision = "0009_training_environment_commands"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "orchestration_runs",
        sa.Column("orchestration_run_id", sa.String(length=64), primary_key=True),
        sa.Column("project_id", sa.String(length=64), nullable=True),
        sa.Column("orchestrator_key", sa.String(length=128), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("user_requirement", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(length=64), nullable=False, server_default="pending"),
        sa.Column("context", sa.JSON(), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("final_result", sa.JSON(), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_orchestration_runs_project_id", "orchestration_runs", ["project_id"])
    op.create_index("ix_orchestration_runs_orchestrator_key", "orchestration_runs", ["orchestrator_key"])
    op.create_index("ix_orchestration_runs_status", "orchestration_runs", ["status"])
    op.create_table(
        "orchestration_steps",
        sa.Column("step_id", sa.String(length=64), primary_key=True),
        sa.Column("orchestration_run_id", sa.String(length=64), sa.ForeignKey("orchestration_runs.orchestration_run_id"), nullable=False),
        sa.Column("agent_key", sa.String(length=128), nullable=False),
        sa.Column("display_name", sa.String(length=255), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=64), nullable=False, server_default="pending"),
        sa.Column("tool_names", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("result", sa.JSON(), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_orchestration_steps_orchestration_run_id", "orchestration_steps", ["orchestration_run_id"])
    op.create_index("ix_orchestration_steps_agent_key", "orchestration_steps", ["agent_key"])
    op.create_index("ix_orchestration_steps_status", "orchestration_steps", ["status"])
    op.create_table(
        "approval_requests",
        sa.Column("approval_request_id", sa.String(length=64), primary_key=True),
        sa.Column("orchestration_run_id", sa.String(length=64), sa.ForeignKey("orchestration_runs.orchestration_run_id"), nullable=False),
        sa.Column("step_id", sa.String(length=64), sa.ForeignKey("orchestration_steps.step_id"), nullable=False),
        sa.Column("tool_name", sa.String(length=128), nullable=False),
        sa.Column("risk_level", sa.String(length=32), nullable=False, server_default="high"),
        sa.Column("status", sa.String(length=64), nullable=False, server_default="pending"),
        sa.Column("payload", sa.JSON(), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("decision_note", sa.Text(), nullable=False, server_default=""),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_approval_requests_orchestration_run_id", "approval_requests", ["orchestration_run_id"])
    op.create_index("ix_approval_requests_step_id", "approval_requests", ["step_id"])
    op.create_index("ix_approval_requests_status", "approval_requests", ["status"])


def downgrade() -> None:
    op.drop_table("approval_requests")
    op.drop_table("orchestration_steps")
    op.drop_table("orchestration_runs")

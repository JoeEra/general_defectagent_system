"""Store external model API credentials in an encrypted column.

Revision ID: 0011_encrypt_llm_provider_credentials
Revises: 0010_orchestration_runs
Create Date: 2026-09-02
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0011_encrypt_llm_provider_credentials"
down_revision = "0010_orchestration_runs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("llm_provider_configs")}
    if "api_key_encrypted" not in columns:
        op.add_column(
            "llm_provider_configs",
            sa.Column("api_key_encrypted", sa.Text(), nullable=False, server_default=""),
        )
    # A migration has no access to the deployment's encryption key.  Do not
    # retain plaintext credentials until somebody re-enters them: mark the
    # configuration and erase the legacy value instead.
    op.execute(
        sa.text(
            "UPDATE llm_provider_configs "
            "SET api_key_encrypted = 'legacy:v1:needs-reentry', api_key = '' "
            "WHERE api_key <> '' AND api_key_encrypted = ''"
        )
    )


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("llm_provider_configs")}
    if "api_key_encrypted" in columns:
        op.drop_column("llm_provider_configs", "api_key_encrypted")

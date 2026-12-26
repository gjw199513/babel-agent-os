"""add prompt ops tables

Revision ID: 20260706_prompt_ops
Revises: 20260706203000
Create Date: 2026-07-06 17:30:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20260706_prompt_ops"
down_revision = "20260706203000"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "chat_service_config",
        sa.Column("prompt_reference", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
    )
    op.add_column(
        "chat_service_config_version",
        sa.Column("prompt_reference", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
    )

    op.create_table(
        "prompt",
        sa.Column("id", sa.UUID(), server_default=sa.text("uuid_generate_v4()"), nullable=False),
        sa.Column("account_id", sa.UUID(), nullable=False),
        sa.Column("name", sa.String(length=255), server_default=sa.text("''::character varying"), nullable=False),
        sa.Column("description", sa.Text(), server_default=sa.text("''::text"), nullable=False),
        sa.Column("tags", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("draft_content", sa.Text(), server_default=sa.text("''::text"), nullable=False),
        sa.Column("default_version_id", sa.UUID(), nullable=True),
        sa.Column("status", sa.String(length=50), server_default=sa.text("'draft'::character varying"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP(0)"), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP(0)"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_prompt_id"),
    )
    op.create_index("prompt_account_id_idx", "prompt", ["account_id"])
    op.create_index("prompt_status_idx", "prompt", ["status"])

    op.create_table(
        "prompt_version",
        sa.Column("id", sa.UUID(), server_default=sa.text("uuid_generate_v4()"), nullable=False),
        sa.Column("prompt_id", sa.UUID(), nullable=False),
        sa.Column("account_id", sa.UUID(), nullable=False),
        sa.Column("version_number", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("content", sa.Text(), server_default=sa.text("''::text"), nullable=False),
        sa.Column("commit_message", sa.String(length=255), server_default=sa.text("''::character varying"), nullable=False),
        sa.Column("structure", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP(0)"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_prompt_version_id"),
    )
    op.create_index("prompt_version_prompt_id_idx", "prompt_version", ["prompt_id"])
    op.create_index("prompt_version_account_id_idx", "prompt_version", ["account_id"])


def downgrade():
    op.drop_index("prompt_version_account_id_idx", table_name="prompt_version")
    op.drop_index("prompt_version_prompt_id_idx", table_name="prompt_version")
    op.drop_table("prompt_version")
    op.drop_index("prompt_status_idx", table_name="prompt")
    op.drop_index("prompt_account_id_idx", table_name="prompt")
    op.drop_table("prompt")
    op.drop_column("chat_service_config_version", "prompt_reference")
    op.drop_column("chat_service_config", "prompt_reference")

"""add agentos solution asset tables

Revision ID: 20260707_agentos_solution_asset
Revises: 20260706_prompt_ops
Create Date: 2026-07-07 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20260707_agentos_solution_asset"
down_revision = "20260706_prompt_ops"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "solution_asset",
        sa.Column("id", sa.UUID(), server_default=sa.text("uuid_generate_v4()"), nullable=False),
        sa.Column("account_id", sa.UUID(), nullable=False),
        sa.Column("workflow_id", sa.UUID(), nullable=True),
        sa.Column("current_version_id", sa.UUID(), nullable=True),
        sa.Column("name", sa.String(length=255), server_default=sa.text("''::character varying"), nullable=False),
        sa.Column("asset_type", sa.String(length=50), server_default=sa.text("'workflow'::character varying"), nullable=False),
        sa.Column("source_type", sa.String(length=50), server_default=sa.text("'text'::character varying"), nullable=False),
        sa.Column("status", sa.String(length=50), server_default=sa.text("'draft'::character varying"), nullable=False),
        sa.Column("description", sa.Text(), server_default=sa.text("''::text"), nullable=False),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP(0)"), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP(0)"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_solution_asset_id"),
    )
    op.create_index("solution_asset_account_id_idx", "solution_asset", ["account_id"])
    op.create_index("solution_asset_workflow_id_idx", "solution_asset", ["workflow_id"])
    op.create_index("solution_asset_status_idx", "solution_asset", ["status"])

    op.create_table(
        "solution_asset_version",
        sa.Column("id", sa.UUID(), server_default=sa.text("uuid_generate_v4()"), nullable=False),
        sa.Column("asset_id", sa.UUID(), nullable=False),
        sa.Column("account_id", sa.UUID(), nullable=False),
        sa.Column("workflow_id", sa.UUID(), nullable=True),
        sa.Column("version_number", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("source_text", sa.Text(), server_default=sa.text("''::text"), nullable=False),
        sa.Column("supplement_text", sa.Text(), server_default=sa.text("''::text"), nullable=False),
        sa.Column("spec", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("mermaid", sa.Text(), server_default=sa.text("''::text"), nullable=False),
        sa.Column("node_summaries", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("node_notes", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("change_summary", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("draft_graph", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("generation_source", sa.String(length=50), server_default=sa.text("'spec_to_graph'::character varying"), nullable=False),
        sa.Column("snapshot", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP(0)"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_solution_asset_version_id"),
    )
    op.create_index("solution_asset_version_asset_id_idx", "solution_asset_version", ["asset_id"])
    op.create_index("solution_asset_version_account_id_idx", "solution_asset_version", ["account_id"])
    op.create_index("solution_asset_version_workflow_id_idx", "solution_asset_version", ["workflow_id"])


def downgrade():
    op.drop_index("solution_asset_version_workflow_id_idx", table_name="solution_asset_version")
    op.drop_index("solution_asset_version_account_id_idx", table_name="solution_asset_version")
    op.drop_index("solution_asset_version_asset_id_idx", table_name="solution_asset_version")
    op.drop_table("solution_asset_version")
    op.drop_index("solution_asset_status_idx", table_name="solution_asset")
    op.drop_index("solution_asset_workflow_id_idx", table_name="solution_asset")
    op.drop_index("solution_asset_account_id_idx", table_name="solution_asset")
    op.drop_table("solution_asset")

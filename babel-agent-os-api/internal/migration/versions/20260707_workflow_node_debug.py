"""add workflow node debug records

Revision ID: 20260707_workflow_node_debug
Revises: 20260707_agentos_solution_asset
Create Date: 2026-07-07 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20260707_workflow_node_debug"
down_revision = "20260707_agentos_solution_asset"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "workflow_node_debug_record",
        sa.Column("id", sa.UUID(), server_default=sa.text("uuid_generate_v4()"), nullable=False),
        sa.Column("account_id", sa.UUID(), nullable=False),
        sa.Column("workflow_id", sa.UUID(), nullable=False),
        sa.Column("workflow_result_id", sa.UUID(), nullable=True),
        sa.Column("node_id", sa.String(length=255), server_default=sa.text("''::character varying"), nullable=False),
        sa.Column("node_type", sa.String(length=255), server_default=sa.text("''::character varying"), nullable=False),
        sa.Column("node_title", sa.String(length=255), server_default=sa.text("''::character varying"), nullable=False),
        sa.Column("inputs", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("outputs", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("status", sa.String(length=255), server_default=sa.text("''::character varying"), nullable=False),
        sa.Column("error", sa.Text(), server_default=sa.text("''::text"), nullable=False),
        sa.Column("latency", sa.Float(), server_default=sa.text("0"), nullable=False),
        sa.Column("run_scope", sa.String(length=50), server_default=sa.text("'workflow'::character varying"), nullable=False),
        sa.Column("run_inputs", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("is_pinned", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP(0)"), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP(0)"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_workflow_node_debug_record_id"),
    )
    op.create_index("workflow_node_debug_record_account_id_idx", "workflow_node_debug_record", ["account_id"])
    op.create_index("workflow_node_debug_record_workflow_id_idx", "workflow_node_debug_record", ["workflow_id"])
    op.create_index("workflow_node_debug_record_node_id_idx", "workflow_node_debug_record", ["node_id"])
    op.create_index("workflow_node_debug_record_pinned_idx", "workflow_node_debug_record", ["is_pinned"])


def downgrade():
    op.drop_index("workflow_node_debug_record_pinned_idx", table_name="workflow_node_debug_record")
    op.drop_index("workflow_node_debug_record_node_id_idx", table_name="workflow_node_debug_record")
    op.drop_index("workflow_node_debug_record_workflow_id_idx", table_name="workflow_node_debug_record")
    op.drop_index("workflow_node_debug_record_account_id_idx", table_name="workflow_node_debug_record")
    op.drop_table("workflow_node_debug_record")

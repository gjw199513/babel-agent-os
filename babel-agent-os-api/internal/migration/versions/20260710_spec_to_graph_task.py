"""add durable spec to graph tasks

Revision ID: 20260710_spec_to_graph_task
Revises: 20260710_multi_agent_chat_service_reference
Create Date: 2026-07-10 16:30:00.000000
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20260710_spec_to_graph_task"
down_revision = "20260710_multi_agent_chat_service_reference"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "spec_to_graph_task",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("account_id", sa.UUID(), nullable=False),
        sa.Column("status", sa.String(length=50), server_default="queued", nullable=False),
        sa.Column("current_step", sa.String(length=50), server_default="requirement", nullable=False),
        sa.Column("request_payload", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("checkpoint", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("progress", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("result", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("error", sa.Text(), server_default=sa.text("''::text"), nullable=False),
        sa.Column("attempt_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_spec_to_graph_task_id"),
    )
    op.create_index("spec_to_graph_task_account_id_idx", "spec_to_graph_task", ["account_id"])
    op.create_index("spec_to_graph_task_status_idx", "spec_to_graph_task", ["status"])
    op.create_index("spec_to_graph_task_updated_at_idx", "spec_to_graph_task", ["updated_at"])


def downgrade():
    op.drop_index("spec_to_graph_task_updated_at_idx", table_name="spec_to_graph_task")
    op.drop_index("spec_to_graph_task_status_idx", table_name="spec_to_graph_task")
    op.drop_index("spec_to_graph_task_account_id_idx", table_name="spec_to_graph_task")
    op.drop_table("spec_to_graph_task")

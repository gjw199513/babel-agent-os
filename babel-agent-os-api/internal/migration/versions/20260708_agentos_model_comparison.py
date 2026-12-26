"""add agentos workflow model comparisons

Revision ID: 20260708_agentos_model_comparison
Revises: 20260708_agentos_workflow_graph_version
Create Date: 2026-07-08 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20260708_agentos_model_comparison"
down_revision = "20260708_agentos_workflow_graph_version"
branch_labels = None
depends_on = None


def _is_postgresql() -> bool:
    return op.get_bind().dialect.name == "postgresql"


def _uuid_column(name: str, nullable: bool = False) -> sa.Column:
    server_default = sa.text("uuid_generate_v4()") if _is_postgresql() and name == "id" else None
    return sa.Column(name, sa.UUID(), server_default=server_default, nullable=nullable)


def _string_default(value: str) -> sa.TextClause:
    if _is_postgresql():
        return sa.text(f"'{value}'::character varying")
    return sa.text(f"'{value}'")


def _text_default(value: str) -> sa.TextClause:
    if _is_postgresql():
        return sa.text(f"'{value}'::text")
    return sa.text(f"'{value}'")


def _json_type():
    if _is_postgresql():
        return postgresql.JSONB(astext_type=sa.Text())
    return sa.JSON()


def _json_default(value: str) -> sa.TextClause:
    if _is_postgresql():
        return sa.text(f"'{value}'::jsonb")
    return sa.text(f"'{value}'")


def upgrade():
    op.create_table(
        "workflow_model_comparison",
        _uuid_column("id"),
        _uuid_column("account_id"),
        _uuid_column("workflow_id"),
        _uuid_column("chat_service_id", nullable=True),
        _uuid_column("graph_version_id", nullable=True),
        sa.Column("node_id", sa.String(length=255), server_default=_string_default(""), nullable=False),
        sa.Column("node_title", sa.String(length=255), server_default=_string_default(""), nullable=False),
        sa.Column("prompt", sa.Text(), server_default=_text_default(""), nullable=False),
        sa.Column("prompt_reference", _json_type(), server_default=_json_default("{}"), nullable=False),
        sa.Column("input_context", _json_type(), server_default=_json_default("{}"), nullable=False),
        sa.Column("model_configs", _json_type(), server_default=_json_default("[]"), nullable=False),
        sa.Column("results", _json_type(), server_default=_json_default("[]"), nullable=False),
        sa.Column("condition_hash", sa.String(length=64), server_default=_string_default(""), nullable=False),
        sa.Column("status", sa.String(length=50), server_default=_string_default("succeeded"), nullable=False),
        sa.Column("condition_changed", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("change_warning", sa.Text(), server_default=_text_default(""), nullable=False),
        sa.Column("is_pinned", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_workflow_model_comparison_id"),
    )
    op.create_index("workflow_model_comparison_account_id_idx", "workflow_model_comparison", ["account_id"])
    op.create_index("workflow_model_comparison_workflow_id_idx", "workflow_model_comparison", ["workflow_id"])
    op.create_index("workflow_model_comparison_node_id_idx", "workflow_model_comparison", ["node_id"])
    op.create_index("workflow_model_comparison_pinned_idx", "workflow_model_comparison", ["is_pinned"])


def downgrade():
    op.drop_index("workflow_model_comparison_pinned_idx", table_name="workflow_model_comparison")
    op.drop_index("workflow_model_comparison_node_id_idx", table_name="workflow_model_comparison")
    op.drop_index("workflow_model_comparison_workflow_id_idx", table_name="workflow_model_comparison")
    op.drop_index("workflow_model_comparison_account_id_idx", table_name="workflow_model_comparison")
    op.drop_table("workflow_model_comparison")

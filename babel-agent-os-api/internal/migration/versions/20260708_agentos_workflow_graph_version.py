"""add agentos workflow graph versions

Revision ID: 20260708_agentos_workflow_graph_version
Revises: 20260707_agentos_solution_asset
Create Date: 2026-07-08 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20260708_agentos_workflow_graph_version"
down_revision = "20260707_agentos_solution_asset"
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
        "workflow_graph_version",
        _uuid_column("id"),
        _uuid_column("account_id"),
        _uuid_column("workflow_id"),
        sa.Column("version_number", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("source", sa.String(length=50), server_default=_string_default("manual_edit"), nullable=False),
        sa.Column("commit_message", sa.Text(), server_default=_text_default(""), nullable=False),
        sa.Column("change_summary", _json_type(), server_default=_json_default("[]"), nullable=False),
        sa.Column("diff", _json_type(), server_default=_json_default("{}"), nullable=False),
        sa.Column("graph", _json_type(), server_default=_json_default("{}"), nullable=False),
        sa.Column("tags", _json_type(), server_default=_json_default("[]"), nullable=False),
        sa.Column("related_context", _json_type(), server_default=_json_default("{}"), nullable=False),
        _uuid_column("created_by"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_workflow_graph_version_id"),
    )
    op.create_index("workflow_graph_version_account_id_idx", "workflow_graph_version", ["account_id"])
    op.create_index("workflow_graph_version_workflow_id_idx", "workflow_graph_version", ["workflow_id"])
    op.create_index("workflow_graph_version_source_idx", "workflow_graph_version", ["source"])


def downgrade():
    op.drop_index("workflow_graph_version_source_idx", table_name="workflow_graph_version")
    op.drop_index("workflow_graph_version_workflow_id_idx", table_name="workflow_graph_version")
    op.drop_index("workflow_graph_version_account_id_idx", table_name="workflow_graph_version")
    op.drop_table("workflow_graph_version")

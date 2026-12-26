"""add agentos workflow run traces

Revision ID: 20260708_agentos_workflow_run_trace
Revises: 20260708_agentos_chat_service_channel_config
Create Date: 2026-07-08 21:30:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20260708_agentos_workflow_run_trace"
down_revision = "20260708_agentos_chat_service_channel_config"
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
        "workflow_run_trace",
        _uuid_column("id"),
        _uuid_column("account_id"),
        _uuid_column("workflow_id"),
        _uuid_column("workflow_result_id", nullable=True),
        _uuid_column("chat_service_id", nullable=True),
        _uuid_column("graph_version_id", nullable=True),
        sa.Column("run_scope", sa.String(length=50), server_default=_string_default("workflow"), nullable=False),
        sa.Column("collector", sa.String(length=50), server_default=_string_default("agentseek"), nullable=False),
        sa.Column("source", sa.String(length=50), server_default=_string_default("workflow_debug"), nullable=False),
        sa.Column("status", sa.String(length=50), server_default=_string_default("running"), nullable=False),
        sa.Column("inputs", _json_type(), server_default=_json_default("{}"), nullable=False),
        sa.Column("outputs", _json_type(), server_default=_json_default("{}"), nullable=False),
        sa.Column("summary", sa.Text(), server_default=_text_default(""), nullable=False),
        sa.Column("error", sa.Text(), server_default=_text_default(""), nullable=False),
        sa.Column("node_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("failed_node_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("total_latency", sa.Float(), server_default=sa.text("0"), nullable=False),
        sa.Column("slowest_node", _json_type(), server_default=_json_default("{}"), nullable=False),
        sa.Column("metadata", _json_type(), server_default=_json_default("{}"), nullable=False),
        sa.Column("started_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_workflow_run_trace_id"),
    )
    op.create_index("workflow_run_trace_account_id_idx", "workflow_run_trace", ["account_id"])
    op.create_index("workflow_run_trace_workflow_id_idx", "workflow_run_trace", ["workflow_id"])
    op.create_index("workflow_run_trace_result_id_idx", "workflow_run_trace", ["workflow_result_id"])
    op.create_index("workflow_run_trace_status_idx", "workflow_run_trace", ["status"])

    op.create_table(
        "workflow_run_trace_event",
        _uuid_column("id"),
        _uuid_column("trace_id"),
        _uuid_column("workflow_id"),
        _uuid_column("workflow_result_id", nullable=True),
        _uuid_column("debug_record_id", nullable=True),
        sa.Column("position", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("event_type", sa.String(length=50), server_default=_string_default("node_run"), nullable=False),
        sa.Column("node_id", sa.String(length=255), server_default=_string_default(""), nullable=False),
        sa.Column("node_type", sa.String(length=255), server_default=_string_default(""), nullable=False),
        sa.Column("node_title", sa.String(length=255), server_default=_string_default(""), nullable=False),
        sa.Column("status", sa.String(length=50), server_default=_string_default(""), nullable=False),
        sa.Column("latency", sa.Float(), server_default=sa.text("0"), nullable=False),
        sa.Column("summary", sa.Text(), server_default=_text_default(""), nullable=False),
        sa.Column("payload", _json_type(), server_default=_json_default("{}"), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_workflow_run_trace_event_id"),
    )
    op.create_index("workflow_run_trace_event_trace_id_idx", "workflow_run_trace_event", ["trace_id"])
    op.create_index("workflow_run_trace_event_workflow_id_idx", "workflow_run_trace_event", ["workflow_id"])
    op.create_index("workflow_run_trace_event_node_id_idx", "workflow_run_trace_event", ["node_id"])
    op.create_index("workflow_run_trace_event_status_idx", "workflow_run_trace_event", ["status"])

    op.create_table(
        "workflow_run_trace_usage",
        _uuid_column("id"),
        _uuid_column("trace_id"),
        _uuid_column("event_id", nullable=True),
        _uuid_column("workflow_id"),
        sa.Column("node_id", sa.String(length=255), server_default=_string_default(""), nullable=False),
        sa.Column("provider", sa.String(length=100), server_default=_string_default(""), nullable=False),
        sa.Column("model", sa.String(length=255), server_default=_string_default(""), nullable=False),
        sa.Column("prompt_tokens", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("completion_tokens", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("total_tokens", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("total_price", sa.Float(), server_default=sa.text("0"), nullable=False),
        sa.Column("usage_metadata", _json_type(), server_default=_json_default("{}"), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_workflow_run_trace_usage_id"),
    )
    op.create_index("workflow_run_trace_usage_trace_id_idx", "workflow_run_trace_usage", ["trace_id"])
    op.create_index("workflow_run_trace_usage_event_id_idx", "workflow_run_trace_usage", ["event_id"])
    op.create_index("workflow_run_trace_usage_workflow_id_idx", "workflow_run_trace_usage", ["workflow_id"])


def downgrade():
    op.drop_index("workflow_run_trace_usage_workflow_id_idx", table_name="workflow_run_trace_usage")
    op.drop_index("workflow_run_trace_usage_event_id_idx", table_name="workflow_run_trace_usage")
    op.drop_index("workflow_run_trace_usage_trace_id_idx", table_name="workflow_run_trace_usage")
    op.drop_table("workflow_run_trace_usage")
    op.drop_index("workflow_run_trace_event_status_idx", table_name="workflow_run_trace_event")
    op.drop_index("workflow_run_trace_event_node_id_idx", table_name="workflow_run_trace_event")
    op.drop_index("workflow_run_trace_event_workflow_id_idx", table_name="workflow_run_trace_event")
    op.drop_index("workflow_run_trace_event_trace_id_idx", table_name="workflow_run_trace_event")
    op.drop_table("workflow_run_trace_event")
    op.drop_index("workflow_run_trace_status_idx", table_name="workflow_run_trace")
    op.drop_index("workflow_run_trace_result_id_idx", table_name="workflow_run_trace")
    op.drop_index("workflow_run_trace_workflow_id_idx", table_name="workflow_run_trace")
    op.drop_index("workflow_run_trace_account_id_idx", table_name="workflow_run_trace")
    op.drop_table("workflow_run_trace")

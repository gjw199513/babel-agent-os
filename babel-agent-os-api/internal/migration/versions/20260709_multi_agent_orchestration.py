"""add multi agent orchestration table

Revision ID: 20260709_multi_agent_orchestration
Revises: 20260708_rename_app_assistant_to_services
Create Date: 2026-07-09 10:15:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20260709_multi_agent_orchestration"
down_revision = "20260708_rename_app_assistant_to_services"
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
        "multi_agent_orchestration",
        _uuid_column("id"),
        _uuid_column("account_id"),
        sa.Column("name", sa.String(length=255), server_default=_string_default(""), nullable=False),
        sa.Column("mode", sa.String(length=50), server_default=_string_default(""), nullable=False),
        sa.Column("icon", sa.String(length=255), server_default=_string_default(""), nullable=False),
        sa.Column("description", sa.Text(), server_default=_text_default(""), nullable=False),
        sa.Column("graph", _json_type(), server_default=_json_default("{}"), nullable=False),
        sa.Column("draft_graph", _json_type(), server_default=_json_default("{}"), nullable=False),
        sa.Column("status", sa.String(length=50), server_default=_string_default("draft"), nullable=False),
        sa.Column("published_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_multi_agent_orchestration_id"),
    )
    op.create_index("multi_agent_orchestration_account_id_idx", "multi_agent_orchestration", ["account_id"])
    op.create_index("multi_agent_orchestration_mode_idx", "multi_agent_orchestration", ["mode"])
    op.create_index("multi_agent_orchestration_status_idx", "multi_agent_orchestration", ["status"])

    bind = op.get_bind()
    orchestration_table = sa.table(
        "multi_agent_orchestration",
        sa.Column("id", sa.UUID()),
        sa.Column("account_id", sa.UUID()),
        sa.Column("name", sa.String(length=255)),
        sa.Column("mode", sa.String(length=50)),
        sa.Column("icon", sa.String(length=255)),
        sa.Column("description", sa.Text()),
        sa.Column("graph", _json_type()),
        sa.Column("draft_graph", _json_type()),
        sa.Column("status", sa.String(length=50)),
        sa.Column("published_at", sa.DateTime()),
        sa.Column("updated_at", sa.DateTime()),
        sa.Column("created_at", sa.DateTime()),
    )
    workflow_rows = bind.execute(sa.text("""
        SELECT id, account_id, name, tool_call_name, icon, description, graph, draft_graph,
               status, published_at, updated_at, created_at
        FROM workflow
        WHERE tool_call_name LIKE 'multi_agent_%'
    """)).mappings().all()
    if workflow_rows:
        bind.execute(
            orchestration_table.insert(),
            [
                {
                    "id": row["id"],
                    "account_id": row["account_id"],
                    "name": row["name"],
                    "mode": _mode_from_tool_call_name(row["tool_call_name"]),
                    "icon": row["icon"],
                    "description": row["description"],
                    "graph": row["graph"],
                    "draft_graph": row["draft_graph"],
                    "status": row["status"],
                    "published_at": row["published_at"],
                    "updated_at": row["updated_at"],
                    "created_at": row["created_at"],
                }
                for row in workflow_rows
            ],
        )
    bind.execute(sa.text("DELETE FROM workflow WHERE tool_call_name LIKE 'multi_agent_%'"))


def downgrade():
    op.drop_index("multi_agent_orchestration_status_idx", table_name="multi_agent_orchestration")
    op.drop_index("multi_agent_orchestration_mode_idx", table_name="multi_agent_orchestration")
    op.drop_index("multi_agent_orchestration_account_id_idx", table_name="multi_agent_orchestration")
    op.drop_table("multi_agent_orchestration")


def _mode_from_tool_call_name(tool_call_name: str | None) -> str:
    name = tool_call_name or ""
    for mode in ("hierarchical", "supervisor", "workflow", "swarm"):
        if name.startswith(f"multi_agent_{mode}_"):
            return mode
    return ""

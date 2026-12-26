"""add multi agent chat service references

Revision ID: 20260710_multi_agent_chat_service_reference
Revises: 20260709_multi_agent_orchestration
Create Date: 2026-07-10 09:30:00.000000

"""
import json
import uuid

from alembic import op
import sqlalchemy as sa


revision = "20260710_multi_agent_chat_service_reference"
down_revision = "20260709_multi_agent_orchestration"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "multi_agent_chat_service_reference",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("account_id", sa.UUID(), nullable=False),
        sa.Column("chat_service_id", sa.UUID(), nullable=False),
        sa.Column("orchestration_id", sa.UUID(), nullable=False),
        sa.Column("graph_version_id", sa.UUID(), nullable=True),
        sa.Column("agent_key", sa.String(length=255), server_default="", nullable=False),
        sa.Column("agent_title", sa.String(length=255), server_default="", nullable=False),
        sa.Column("chat_service_config_id", sa.UUID(), nullable=True),
        sa.Column("config_fingerprint", sa.String(length=64), server_default="", nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_multi_agent_chat_service_reference_id"),
        sa.UniqueConstraint(
            "orchestration_id",
            "agent_key",
            name="uq_multi_agent_chat_service_reference_orchestration_agent",
        ),
    )
    op.create_index(
        "multi_agent_chat_service_reference_account_id_idx",
        "multi_agent_chat_service_reference",
        ["account_id"],
    )
    op.create_index(
        "multi_agent_chat_service_reference_chat_service_id_idx",
        "multi_agent_chat_service_reference",
        ["chat_service_id"],
    )
    op.create_index(
        "multi_agent_chat_service_reference_orchestration_id_idx",
        "multi_agent_chat_service_reference",
        ["orchestration_id"],
    )

    _backfill_references()


def downgrade():
    op.drop_index(
        "multi_agent_chat_service_reference_orchestration_id_idx",
        table_name="multi_agent_chat_service_reference",
    )
    op.drop_index(
        "multi_agent_chat_service_reference_chat_service_id_idx",
        table_name="multi_agent_chat_service_reference",
    )
    op.drop_index(
        "multi_agent_chat_service_reference_account_id_idx",
        table_name="multi_agent_chat_service_reference",
    )
    op.drop_table("multi_agent_chat_service_reference")


def _backfill_references() -> None:
    bind = op.get_bind()
    rows = bind.execute(sa.text(
        "SELECT id, account_id, draft_graph FROM multi_agent_orchestration"
    )).mappings().all()
    reference_table = sa.table(
        "multi_agent_chat_service_reference",
        sa.Column("id", sa.UUID()),
        sa.Column("account_id", sa.UUID()),
        sa.Column("chat_service_id", sa.UUID()),
        sa.Column("orchestration_id", sa.UUID()),
        sa.Column("graph_version_id", sa.UUID()),
        sa.Column("agent_key", sa.String(length=255)),
        sa.Column("agent_title", sa.String(length=255)),
        sa.Column("chat_service_config_id", sa.UUID()),
        sa.Column("config_fingerprint", sa.String(length=64)),
    )
    references = []
    for row in rows:
        graph = row["draft_graph"] or {}
        if isinstance(graph, str):
            graph = json.loads(graph)
        for node in graph.get("nodes", []) if isinstance(graph, dict) else []:
            if not isinstance(node, dict) or node.get("node_type") != "agent":
                continue
            chat_service_id = node.get("chat_service_id")
            agent_key = str(node.get("id") or "")
            if not chat_service_id or not agent_key:
                continue
            references.append({
                "id": uuid.uuid4(),
                "account_id": row["account_id"],
                "chat_service_id": uuid.UUID(str(chat_service_id)),
                "orchestration_id": row["id"],
                "graph_version_id": None,
                "agent_key": agent_key,
                "agent_title": str(node.get("title") or "Agent"),
                "chat_service_config_id": None,
                "config_fingerprint": "",
            })
    if references:
        bind.execute(reference_table.insert(), references)

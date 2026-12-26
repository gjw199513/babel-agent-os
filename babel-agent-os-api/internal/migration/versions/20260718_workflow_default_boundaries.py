"""backfill empty workflow drafts with start and end boundaries

Revision ID: 20260718_workflow_default_boundaries
Revises: 20260717_unified_protocol_tools
Create Date: 2026-07-18 16:30:00.000000
"""
import json
import uuid

from alembic import op
import sqlalchemy as sa


revision = "20260718_workflow_default_boundaries"
down_revision = "20260717_unified_protocol_tools"
branch_labels = None
depends_on = None


def _default_draft_graph() -> dict:
    start_id = str(uuid.uuid4())
    end_id = str(uuid.uuid4())
    return {
        "nodes": [
            {
                "id": start_id,
                "node_type": "start",
                "title": "开始",
                "description": "工作流入口",
                "position": {"x": 160, "y": 240},
                "inputs": [],
            },
            {
                "id": end_id,
                "node_type": "end",
                "title": "结束",
                "description": "工作流出口",
                "position": {"x": 560, "y": 240},
                "outputs": [],
            },
        ],
        "edges": [{
            "id": str(uuid.uuid4()),
            "source": start_id,
            "source_type": "start",
            "source_handle_id": None,
            "target": end_id,
            "target_type": "end",
        }],
    }


def _is_empty_draft_graph(graph: object) -> bool:
    if isinstance(graph, str):
        try:
            graph = json.loads(graph)
        except json.JSONDecodeError:
            return True
    return (
        not isinstance(graph, dict)
        or not isinstance(graph.get("nodes"), list)
        or not graph["nodes"]
    )


def upgrade():
    bind = op.get_bind()
    rows = bind.execute(
        sa.text("SELECT id, draft_graph FROM workflow")
    ).mappings().all()
    workflow_table = sa.table(
        "workflow",
        sa.column("id"),
        sa.column("draft_graph", sa.JSON()),
    )
    for row in rows:
        if _is_empty_draft_graph(row["draft_graph"]):
            bind.execute(
                workflow_table.update()
                .where(workflow_table.c.id == row["id"])
                .values(draft_graph=_default_draft_graph())
            )


def downgrade():
    # 边界节点是可用的业务数据，降级时不删除，以免误清空用户后续编辑内容。
    pass

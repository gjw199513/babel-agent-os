#!/usr/bin/env python
"""为当前本地账号创建可见的数据资产 + Workflow 验收样例。

该脚本只新增或刷新带有 ``验收：数据资产`` 前缀的资产，不删除用户已有数据。
执行后可在数据库管理页和 Workflow 画布中直接查看、修改和重新调试。
"""
from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from uuid import UUID, uuid4

API_ROOT = Path(__file__).resolve().parents[1]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)

from app.http.app import app
from app.http.module import injector
from internal.model import Account, UserDataAsset, Workflow
from internal.service import DataAssetService, WorkflowService
from internal.entity.workflow_entity import WorkflowStatus
from pkg.sqlalchemy import SQLAlchemy


ASSET_NAME = "验收：客户线索"
WORKFLOW_NAME = "验收：数据资产追加与查询"
WORKFLOW_TOOL_NAME = "data_asset_acceptance_append_query"


def variable(name: str, value: object, variable_type: str = "string") -> dict:
    return {
        "name": name,
        "type": variable_type,
        "required": True,
        "value": {"type": "literal", "content": value},
        "meta": {},
    }


def edge(source: UUID, source_type: str, target: UUID, target_type: str) -> dict:
    return {
        "id": str(uuid4()),
        "source": str(source),
        "source_type": source_type,
        "source_handle_id": None,
        "target": str(target),
        "target_type": target_type,
    }


def build_graph() -> dict:
    start_id, append_id, query_id, end_id = (uuid4() for _ in range(4))
    schema = [
        {"name": "customer_name", "type": "text", "nullable": True, "default": None, "description": "客户姓名"},
        {"name": "email", "type": "string", "nullable": True, "default": None, "description": "邮箱"},
        {"name": "status", "type": "string", "nullable": True, "default": "new", "description": "跟进状态"},
        {"name": "amount", "type": "decimal", "nullable": True, "default": None, "description": "预计金额"},
        {"name": "source", "type": "string", "nullable": True, "default": "manual", "description": "数据来源"},
    ]
    append_rows = [
        {"customer_name": "工作流新增客户", "email": "workflow-demo@example.com", "status": "new", "amount": 12800},
    ]
    nodes = [
        {
            "id": str(start_id),
            "node_type": "start",
            "title": "验收输入",
            "inputs": [],
        },
        {
            "id": str(append_id),
            "node_type": "tool",
            "title": "追加客户线索",
            "type": "builtin_tool",
            "provider_id": "data_asset",
            "tool_id": "data_asset_append",
            "params": {},
            "inputs": [
                variable("table_name", ASSET_NAME),
                variable("rows", append_rows, "list[object]"),
                variable("schema", schema, "list[object]"),
                variable("idempotency_key", "seed-data-asset-acceptance"),
            ],
            "outputs": [{"name": "text", "type": "string", "value": {"type": "generated", "content": None}}],
        },
        {
            "id": str(query_id),
            "node_type": "tool",
            "title": "查询客户线索",
            "type": "builtin_tool",
            "provider_id": "data_asset",
            "tool_id": "data_asset_query",
            "params": {},
            "inputs": [
                variable("table_name", ASSET_NAME),
                variable("filters", {}, "json"),
                variable("limit", 20, "int"),
            ],
            "outputs": [{"name": "text", "type": "string", "value": {"type": "generated", "content": None}}],
        },
        {
            "id": str(end_id),
            "node_type": "end",
            "title": "验收结果",
            "outputs": [
                {
                    "name": "result",
                    "type": "string",
                    "value": {"type": "ref", "content": {"ref_node_id": str(query_id), "ref_var_name": "text"}},
                },
            ],
        },
    ]
    return {
        "nodes": nodes,
        "edges": [
            edge(start_id, "start", append_id, "tool"),
            edge(append_id, "tool", query_id, "tool"),
            edge(query_id, "tool", end_id, "end"),
        ],
    }


def ensure_asset(service: DataAssetService, account: Account) -> tuple[dict, bool]:
    schema = [
        {"name": "customer_name", "type": "text", "nullable": True, "default": None, "description": "客户姓名"},
        {"name": "email", "type": "string", "nullable": True, "default": None, "description": "邮箱"},
        {"name": "status", "type": "string", "nullable": True, "default": "new", "description": "跟进状态"},
        {"name": "amount", "type": "decimal", "nullable": True, "default": None, "description": "预计金额"},
        {"name": "source", "type": "string", "nullable": True, "default": "manual", "description": "数据来源"},
    ]
    existing = service.db.session.query(UserDataAsset).filter(
        UserDataAsset.account_id == account.id,
        UserDataAsset.name == ASSET_NAME,
        UserDataAsset.status == "active",
    ).one_or_none()
    created = existing is None
    baseline_rows = [
        {"customer_name": "张三", "email": "zhangsan@example.com", "status": "new", "amount": 12000, "source": "form"},
        {"customer_name": "李四", "email": "lisi@example.com", "status": "contacted", "amount": 8600, "source": "workflow"},
        {"customer_name": "王五", "email": "wangwu@example.com", "status": "qualified", "amount": 25600, "source": "form"},
    ]
    if existing is None:
        result = service.append_rows(account, ASSET_NAME, schema, baseline_rows)
        return result["asset"], created
    current_rows = service.query_rows_by_name(ASSET_NAME, account, {}, 500)["rows"]
    known_emails = {str(row.get("email")) for row in current_rows}
    missing_rows = [row for row in baseline_rows if row["email"] not in known_emails]
    if missing_rows:
        service.append_rows(account, ASSET_NAME, schema, missing_rows)
    return service._asset_dict(existing), created


def ensure_workflow(service: WorkflowService, db: SQLAlchemy, account: Account) -> tuple[Workflow, int]:
    graph = build_graph()
    workflow = db.session.query(Workflow).filter(
        Workflow.account_id == account.id,
        Workflow.name == WORKFLOW_NAME,
    ).one_or_none()
    should_refresh_graph = workflow is None
    if workflow is None:
        workflow = service.create(Workflow, **{
            "account_id": account.id,
            "name": WORKFLOW_NAME,
            "tool_call_name": WORKFLOW_TOOL_NAME,
            "icon": "",
            "description": "向验收：客户线索追加一条记录，再查询并返回当前数据。可在画布中修改表名、字段和记录。",
            "graph": {},
            "draft_graph": {"nodes": [], "edges": []},
            "is_debug_passed": False,
            "status": WorkflowStatus.DRAFT,
        })
    elif not (workflow.draft_graph or {}).get("nodes"):
        should_refresh_graph = True
    if should_refresh_graph:
        service.update_draft_graph(workflow.id, graph, account)
    events = 0
    asset_service = injector.get(DataAssetService)
    existing_rows = asset_service.query_rows_by_name(ASSET_NAME, account, {}, 500)["rows"]
    already_seeded = any(row.get("email") == "workflow-demo@example.com" for row in existing_rows)
    if not workflow.is_debug_passed or not already_seeded:
        for _ in service.debug_workflow(workflow.id, {}, account):
            events += 1
    return workflow, events


def main() -> None:
    with app.app_context():
        db = injector.get(SQLAlchemy)
        account_id = json.loads((API_ROOT / "storage/local/local-account.json").read_text())["account_id"]
        account = db.session.get(Account, UUID(account_id))
        if account is None:
            raise RuntimeError(f"本地账号不存在: {account_id}")
        data_asset_service = injector.get(DataAssetService)
        workflow_service = injector.get(WorkflowService)
        asset, created = ensure_asset(data_asset_service, account)
        workflow, events = ensure_workflow(workflow_service, db, account)
        rows = data_asset_service.query_rows_by_name(ASSET_NAME, account, {}, 50)["rows"]
        print(json.dumps({
            "account_id": str(account.id),
            "asset": asset,
            "row_count": len(rows),
            "asset_created": created,
            "workflow_id": str(workflow.id),
            "workflow_url": f"http://127.0.0.1:52300/space/workflows/{workflow.id}",
            "data_asset_url": "http://127.0.0.1:52300/space/data-assets",
            "debug_events": events,
            "note": "Workflow 每次调试都会追加一条 workflow-demo@example.com 记录。",
        }, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()

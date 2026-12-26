#!/usr/bin/env python
# pyright: reportArgumentType=false, reportAttributeAccessIssue=false
"""Create visible, debugged Workflow acceptance assets for the local account.

The scenario graphs are built by the same executable acceptance cases used in
``test_workflow_business_scenarios.py``.  This script intentionally excludes
the mocked HTTP case: a UI asset must never claim it can call a fake endpoint.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any, Callable

# Run correctly both as ``python scripts/...`` and as a module.
API_ROOT = Path(__file__).resolve().parents[1]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from app.http.app import app
from app.http.module import injector
from internal.entity.workflow_entity import WorkflowStatus
from internal.model import Account, Workflow
from internal.service.workflow_service import WorkflowService
from pkg.sqlalchemy import SQLAlchemy


ICON_URL = "https://cdn.imooc.com/icon.png"
SOURCE_WORKFLOW_NAME = "SOP 导入验收：商品逐项审核"


def load_scenario_module() -> Any:
    source = Path(__file__).resolve().parents[1] / "test/internal/core/test_workflow_business_scenarios.py"
    spec = importlib.util.spec_from_file_location("workflow_acceptance_scenarios", source)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载验收场景：{source}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def capture_graphs(module: Any) -> dict[str, Any]:
    """Execute the real acceptance builders and retain their validated graphs."""
    real_workflow = module.Workflow
    captured: list[Any] = []

    class CapturingWorkflow:
        def __init__(self, workflow_config: Any, **kwargs: Any):
            captured.append(workflow_config)
            self._delegate = real_workflow(workflow_config=workflow_config, **kwargs)

        def __getattr__(self, name: str) -> Any:
            return getattr(self._delegate, name)

    module.Workflow = CapturingWorkflow

    def capture_case(key: str, callback: Callable[[], None], cases: dict[str, Any]) -> None:
        start = len(captured)
        callback()
        if len(captured) == start:
            raise RuntimeError(f"场景[{key}]没有构建工作流")
        cases[key] = captured[start]

    cases: dict[str, Any] = {}
    capture_case("订单 JSON 通知", module.test_customer_service_pipeline_extracts_json_and_renders_a_message, cases)
    capture_case(
        "金额风控分支",
        lambda: module.test_risk_routing_chooses_one_conditional_path_then_runs_shared_review(1200, "high"),
        cases,
    )
    capture_case("变量兜底", module.test_variable_aggregator_uses_the_first_non_empty_fallback_value, cases)
    capture_case(
        "循环候选选优",
        lambda: module.test_fixed_count_loop_supports_explicit_selection_modes("max_score", 2),
        cases,
    )
    capture_case("批量标签展平", module.test_iteration_flattens_multiple_records_emitted_by_each_child_run, cases)
    capture_case("图片预览", module.test_image_composer_generates_a_real_png_data_url_for_preview, cases)

    return cases


def to_graph(config: Any) -> dict[str, Any]:
    return {
        "nodes": [node.model_dump(mode="json") for node in config.nodes],
        "edges": [edge.model_dump(mode="json") for edge in config.edges],
    }


def create_or_refresh_asset(
        service: WorkflowService,
        db: SQLAlchemy,
        account: Account,
        name: str,
        config: Any,
        inputs: dict[str, Any],
) -> tuple[Workflow, int]:
    tool_call_name = f"workflow_acceptance_{name.encode('utf-8').hex()[:28]}"
    workflow = db.session.query(Workflow).filter(
        Workflow.account_id == account.id,
        Workflow.name == f"验收：{name}",
    ).one_or_none()
    if workflow is None:
        workflow = service.create(Workflow, **{
            "account_id": account.id,
            "name": f"验收：{name}",
            "tool_call_name": tool_call_name,
            "icon": ICON_URL,
            "description": f"Workflow 业务场景验收：{name}。可直接修改输入并在调试面板查看节点结果。",
            "graph": {},
            "draft_graph": {"nodes": [], "edges": []},
            "is_debug_passed": False,
            "status": WorkflowStatus.DRAFT,
        })
        service.commit_graph_version(
            workflow, account, source="acceptance_seed", commit_message="创建可见验收工作流",
            previous_graph={}, next_graph=workflow.draft_graph, tags=["acceptance", "workflow"],
        )
    elif str(workflow.tool_call_name) != tool_call_name:
        # Repair the first seeded draft made before the identifier prefix was
        # retained; the old hexadecimal-only value cannot be compiled.
        service.update(workflow, **{"tool_call_name": tool_call_name})

    service.update_draft_graph(workflow.id, to_graph(config), account)
    event_count = 0
    for _ in service.debug_workflow(workflow.id, inputs, account):
        event_count += 1
    return workflow, event_count


def main() -> None:
    module = load_scenario_module()
    cases = capture_graphs(module)
    db = injector.get(SQLAlchemy)
    service = injector.get(WorkflowService)

    with app.app_context():
        source = db.session.query(Workflow).filter(Workflow.name == SOURCE_WORKFLOW_NAME).one_or_none()
        if source is None:
            raise RuntimeError(f"找不到当前项目基准工作流：{SOURCE_WORKFLOW_NAME}")
        account = db.session.get(Account, source.account_id)
        if account is None:
            raise RuntimeError("找不到基准工作流所属账号")

        inputs_by_case = {
            "订单 JSON 通知": {"order_json": '{"customer": {"name": "王小明"}}'},
            "金额风控分支": {"amount": 1200},
            "变量兜底": {"default_copy": "系统默认文案"},
            "循环候选选优": {"seed": "夏季上新"},
            "批量标签展平": {"items": [{"tags": ["新品", "图书"]}, {"tags": ["推荐"]}]},
            "图片预览": {"title": "夏季上新"},
        }
        created: list[str] = []
        for name, config in cases.items():
            workflow, events = create_or_refresh_asset(
                service, db, account, name, config, inputs_by_case[name],
            )
            created.append(
                f"验收：{name}|{workflow.id}|events={events}|"
                f"http://127.0.0.1:52300/space/workflows/{workflow.id}"
            )
        print("\n".join(created))


if __name__ == "__main__":
    main()

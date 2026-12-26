#!/usr/bin/env python3
# pyright: reportCallIssue=false, reportAttributeAccessIssue=false
"""Create and exercise the Section 19/20 Workbench projects.

The command is intentionally local-only: it creates throw-away fixtures and
records the complete dual-workflow audit as native data/solution assets.  It
never calls GitHub, git, a shell worker, or a production configuration.
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path
from typing import Any

from sqlalchemy import delete, select

API_ROOT = Path(__file__).resolve().parents[1]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from app.http.app import app
from internal.core.agentic_projects.case19_20 import (
    CASE_SPECS,
    compare_workflow_structure,
    direct_workflow_graph,
    run_case_local_fixture,
    spec_to_graph_control_graph,
)
from internal.extension.database_extension import db
from internal.model import (
    Account,
    Prompt,
    SolutionAsset,
    Workflow,
    WorkflowResult,
    WorkbenchProject,
    WorkbenchProjectAsset,
)
from internal.service.data_asset_service import DataAssetService


ACCOUNT_NAME = "gjw199513"
SOP_SCHEMA = [
    {"name": "case_key", "type": "string", "nullable": False, "description": "案例唯一键"},
    {"name": "section", "type": "integer", "nullable": False, "description": "课程章节"},
    {"name": "sop_version", "type": "string", "nullable": False, "description": "SOP 版本"},
    {"name": "sop_text", "type": "text", "nullable": False, "description": "双工作流共同真源"},
    {"name": "sample_input", "type": "json", "nullable": False, "description": "两路线相同输入"},
    {"name": "hard_rules", "type": "json", "nullable": False, "description": "可自动断言的硬约束"},
]


def _one(model: Any, **filters: Any) -> Any | None:
    return db.session.execute(select(model).filter_by(**filters)).scalar_one_or_none()


def _ensure_sop_asset(account: Account, case_key: str, spec: dict[str, Any]):
    service = DataAssetService(db)
    try:
        asset = service.get_asset_by_name(spec["sop_asset_name"], account)
    except Exception:  # Existing platform service intentionally hides not-found subtype here.
        asset = None
    if asset is None:
        service.append_rows(
            account,
            spec["sop_asset_name"],
            SOP_SCHEMA,
            [{
                "case_key": case_key,
                "section": spec["section"],
                "sop_version": "2026-07-18-v1",
                "sop_text": spec["sop"],
                "sample_input": spec["sample_input"],
                "hard_rules": spec["hard_rules"],
            }],
            idempotency_key=f"agentic-ai-{case_key}-sop-v1",
        )
        asset = service.get_asset_by_name(spec["sop_asset_name"], account)
    return asset


def _ensure_prompt(account: Account, spec: dict[str, Any]) -> Prompt:
    prompt = _one(Prompt, account_id=account.id, name=spec["prompt_name"])
    if prompt is None:
        prompt = Prompt(account_id=account.id, name=spec["prompt_name"])
        db.session.add(prompt)
    prompt.description = "绑定安全研判节点；仅解释已脱敏证据，不执行写入或发布。"
    prompt.tags = ["agentic-ai", f"lesson-{spec['section']}", "read-only", "human-review"]
    prompt.draft_content = (
        "你是安全审阅节点。只根据输入中的脱敏证据说明风险、缺失信息和人工下一步；"
        "不得输出完整密钥、不得声称已执行修复、commit、push、PR 或生产配置变更。\n\n"
        + spec["sop"]
    )
    prompt.status = "published"
    db.session.flush()
    return prompt


def _ensure_workflow(account: Account, name: str, tool_name: str, description: str, graph: dict[str, Any], debug_passed: bool) -> Workflow:
    workflow = _one(Workflow, account_id=account.id, tool_call_name=tool_name)
    if workflow is None:
        workflow = Workflow(account_id=account.id, tool_call_name=tool_name)
        db.session.add(workflow)
    workflow.name = name
    workflow.description = description
    workflow.icon = "icon-branch"
    workflow.graph = graph
    workflow.draft_graph = graph
    workflow.status = "published" if debug_passed else "draft"
    workflow.is_debug_passed = debug_passed
    db.session.flush()
    return workflow


def _ensure_solution_asset(account: Account, name: str, asset_type: str, description: str, metadata: dict[str, Any]) -> SolutionAsset:
    asset = _one(SolutionAsset, account_id=account.id, name=name)
    if asset is None:
        asset = SolutionAsset(account_id=account.id, name=name)
        db.session.add(asset)
    asset.asset_type = asset_type
    asset.source_type = "agentic_ai_case19_20"
    asset.status = "published"
    asset.description = description
    asset.asset_metadata = metadata
    db.session.flush()
    return asset


def _record_workflow_result(account: Account, workflow: Workflow, route: str, evidence: dict[str, Any]) -> WorkflowResult:
    # Each seed refresh replaces the case-specific result with the current
    # retained evidence instead of pretending that an old result is current.
    for stale in db.session.execute(select(WorkflowResult).where(
        WorkflowResult.workflow_id == workflow.id,
        WorkflowResult.account_id == account.id,
    )).scalars().all():
        if (stale.state or {}).get("agentic_case_route") == route:
            db.session.delete(stale)
    result = WorkflowResult(
        account_id=account.id,
        workflow_id=workflow.id,
        graph=workflow.draft_graph,
        state={"agentic_case_route": route, "local_fixture_evidence": evidence},
        latency=0.0,
        status="succeeded" if not evidence["errors"]["agent_design" if route == "agent_design" else "spec_to_graph"] else "failed",
    )
    db.session.add(result)
    db.session.flush()
    return result


def register_case(account: Account, case_key: str) -> dict[str, Any]:
    spec = CASE_SPECS[case_key]
    sop = _ensure_sop_asset(account, case_key, spec)
    prompt = _ensure_prompt(account, spec)
    direct = _ensure_workflow(
        account,
        f"{spec['case_name']}-Agent设计版",
        f"agentic_{case_key}_agent_design",
        "由实施 Agent 根据 SOP 直接设计；本地夹具只读验证已通过。",
        direct_workflow_graph(spec),
        debug_passed=True,
    )
    generated = _ensure_workflow(
        account,
        f"{spec['case_name']}-SpecToGraph生成版",
        f"agentic_{case_key}_spec_to_graph_control",
        "当前为不连接远程模型的 Spec-to-Graph 控制候选；结构审查发现安全关口缺失，保留为待优化证据。",
        spec_to_graph_control_graph(spec),
        debug_passed=False,
    )
    with tempfile.TemporaryDirectory(prefix=f"agentic-{case_key}-") as folder:
        evidence = run_case_local_fixture(case_key, Path(folder))
    comparison = {**compare_workflow_structure(case_key), **evidence}
    direct_result = _record_workflow_result(account, direct, "agent_design", comparison)
    generated_result = _record_workflow_result(account, generated, "spec_to_graph", comparison)
    comparison_asset = _ensure_solution_asset(
        account,
        f"{spec['case_name']}｜双 Workflow 运行与对比",
        "acceptance_report",
        "保留共同 SOP/输入、双路线运行状态、硬规则断言、节点差异和人工审核清单。",
        {"case_key": case_key, "comparison": comparison, "workflow_result_ids": {"agent_design": str(direct_result.id), "spec_to_graph": str(generated_result.id)}},
    )
    todo_asset = _ensure_solution_asset(
        account,
        f"[TODO] {spec['case_name']}｜能力缺口与后续验收",
        "todo",
        "未实现项均保留业务语义、原因、影响、当前降级方案和后续验收方式。",
        {"case_key": case_key, "items": spec["todo"]},
    )
    project = _one(WorkbenchProject, owner_type="account", owner_id=account.id, name=spec["project_name"])
    if project is None:
        project = WorkbenchProject(owner_type="account", owner_id=account.id, name=spec["project_name"], icon="icon-folder", color="#B45309")
        db.session.add(project)
    project.description = f"第 {spec['section']} 节；项目内保留 SOP 数据资产、双 Workflow、绑定 Prompt、运行结果、对比和 TODO。"
    project.status = "active"
    db.session.flush()
    db.session.execute(delete(WorkbenchProjectAsset).where(WorkbenchProjectAsset.project_id == project.id))
    refs = [
        ("data_asset", sop.id, "sop"),
        ("prompt", prompt.id, "node_prompt"),
        ("workflow", direct.id, "agent_design"),
        ("workflow", generated.id, "spec_to_graph"),
        ("solution_asset", comparison_asset.id, "comparison"),
        ("solution_asset", todo_asset.id, "todo"),
    ]
    for index, (asset_type, asset_id, role) in enumerate(refs):
        db.session.add(WorkbenchProjectAsset(project_id=project.id, asset_type=asset_type, asset_id=asset_id, role=role, sort_order=index))
    db.session.commit()
    return {"case_key": case_key, "project_id": str(project.id), "project_name": project.name, "asset_count": len(refs), "comparison_verdict": comparison["verdict"], "automatic_precheck": comparison["automatic_precheck"]}


def main() -> list[dict[str, Any]]:
    with app.app_context():
        account = db.session.execute(select(Account).where(Account.name == ACCOUNT_NAME)).scalar_one()
        results = [register_case(account, case_key) for case_key in CASE_SPECS]
        print(json.dumps({"account": ACCOUNT_NAME, "projects": results}, ensure_ascii=False, indent=2))
        return results


if __name__ == "__main__":
    main()

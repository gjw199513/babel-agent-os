#!/usr/bin/env python
"""Seed the lesson 16/17/18 engineering projects into Workbench.

Scope is deliberately limited to the supplied Agentic AI feasibility document:
AI Quant CLI, multi-file-refactor and Claude Code infrastructure.  The seed is
idempotent and keeps package manifests in SolutionAsset metadata/snapshots.
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy import select

API_ROOT = Path(__file__).resolve().parents[1]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from app.http.app import app
from internal.extension.database_extension import db
from internal.lib.id_generator import uuid7
from internal.model import (
    Account,
    MultiAgentOrchestration,
    Skill,
    SkillVersion,
    SolutionAsset,
    SolutionAssetVersion,
    Tool,
    ToolProvider,
    Workflow,
    WorkbenchProject,
    WorkbenchProjectAsset,
)

ACCOUNT_NAME = "gjw199513"
BUILTIN_DIR = API_ROOT / "internal/core/builtin_workflows/builtin_workflows"
SOURCE_DOC = "babel-agent-os-website-research/agentic-ai/Babel-AgentOS复刻第12-20节项目可行性方案.md"

PROJECTS = {
    "ai_quant": {
        "name": "AI Quant CLI（第18节）",
        "description": "第18节 PDF三表解析、勾稽门槛、证据型研判、图表 Worker 与 HTML 报告解决方案。",
        "workflow": "ai_quant_cli_workflow",
        "skill": ("AI Quant CLI 投研 Skill", "ai_quant_cli", "把年报结构化数据交给 AI Quant DAG；L4 结论必须带 statement/account/period/value evidence。"),
        "agent": ("AI Quant 财务研判 Agent", "ai_quant", "将利润质量、现金流、资产负债、总审拆为可回溯判断角色。"),
        "tools": [("ai_quant", "AI Quant 财务分析 Worker", ["validate_financials", "build_quant_report"])],
        "manifest": ["solution.yaml", "skills/ai_quant_cli/SKILL.md", "workflows/ai_quant_cli_workflow.yaml", "agents/financial_judgement.yaml", "tools/ai_quant.yaml", "workers/python_financial_report.yaml", "configs/financials.schema.json", "schemas/findings.schema.json", "samples/financials.sample.json", "acceptance/golden_identity.json", "acceptance/failure_missing_evidence.json"],
        "schema": {"financials": "object", "findings": "list[object]", "charts": "list[object]", "output_dir": "string"},
        "samples": ["data/宁德时代2025年年度报告.pdf", "data/比亚迪2025年年度报告.pdf"],
        "acceptance": ["balance_identity.ok=true", "every finding has evidence", "HTML artifact exists", "failed gate blocks report"],
    },
    "multi_file_refactor": {
        "name": "Multi-file Refactor（第17节）",
        "description": "第17节隔离 financial-automation 与 CRM-Assistant 快照，抽取共享 FeishuClient 并以测试/diff 为门槛。",
        "workflow": "multi_file_refactor_workflow",
        "skill": ("多文件安全重构 Skill", "multi_file_refactor", "只在隔离工作区检索、编辑和验证；不覆盖原始项目。"),
        "agent": ("重构审查 Agent", "refactor", "读取依赖图，分批修改并报告每次 diff 与测试。"),
        "tools": [("code_execution", "Execution Agent 沙箱 Worker", ["create_workspace", "read_workspace_file", "write_workspace_file", "run_workspace_check"])],
        "manifest": ["solution.yaml", "skills/multi_file_refactor/SKILL.md", "workflows/multi_file_refactor_workflow.yaml", "agents/refactor_agent.yaml", "tools/code_execution.yaml", "workers/git_workspace.yaml", "configs/workspace.schema.json", "samples/refactor_run.sample.json", "acceptance/baseline_tests.json", "acceptance/diff_check.json"],
        "schema": {"workspace_root": "string", "source_dir": "string", "run_id": "string", "allowed_checks": ["compile", "pytest", "unittest", "diff_check"]},
        "samples": ["claude-code/multi-file-refactor/setup.sh", "claude-code/multi-file-refactor/README.md"],
        "acceptance": ["source snapshot remains unchanged", "workspace path is contained", "only allowlisted checks run", "publish_allowed=false"],
    },
    "claude_code": {
        "name": "Claude Code Execution Agent 基础设施（第16节）",
        "description": "第16节概念课落地为 Execution Agent Connector：隔离目录、受控文件操作、命令白名单、审计轨迹和发布审批闸门。",
        "workflow": "claude_code_execution_agent_workflow",
        "skill": ("Claude Code 受控执行 Skill", "claude_code_execution", "将 Claude Code 的检索/编辑/测试映射到无网络 Worker；提交推送永远独立审批。"),
        "agent": ("Claude Code Execution Agent", "execution", "只修改授权工作区并返回命令、diff、测试证据。"),
        "tools": [("code_execution", "Execution Agent 沙箱 Worker", ["create_workspace", "read_workspace_file", "write_workspace_file", "run_workspace_check"])],
        "manifest": ["solution.yaml", "skills/claude_code_execution/SKILL.md", "workflows/claude_code_execution_agent_workflow.yaml", "agents/execution_agent.yaml", "tools/code_execution.yaml", "workers/execution_agent_connector.py", "configs/execution_policy.schema.json", "samples/execution_trace.sample.json", "acceptance/no_network.json", "acceptance/publish_gate.json"],
        "schema": {"network_enabled": False, "max_seconds": 30, "allowed_checks": ["compile", "pytest", "unittest", "diff_check"], "publish": "separate_approval"},
        "samples": ["claude-code/README.md", "claude-code/multi-file-refactor/lesson17-lab.md"],
        "acceptance": ["network_enabled=false", "all commands recorded", "diff returned", "commit/push unavailable"],
    },
}


def _workflow(name: str, account_id) -> Workflow:
    row = db.session.execute(select(Workflow).where(Workflow.account_id == account_id, Workflow.tool_call_name == name)).scalar_one_or_none()
    if row:
        return row
    path = BUILTIN_DIR / f"{name}.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    row = Workflow(id=uuid7(), account_id=account_id, name=data["name"], tool_call_name=data["tool_call_name"], icon="icon-branch", description=data.get("description", ""), graph=data, draft_graph=data, is_debug_passed=False, status="draft")
    db.session.add(row)
    db.session.flush()
    return row


def _skill(account_id, spec: tuple[str, str, str]) -> Skill:
    display_name, original_name, description = spec
    row = db.session.execute(select(Skill).where(Skill.account_id == account_id, Skill.display_name == display_name)).scalar_one_or_none()
    files = [{"path": "SKILL.md", "content": f"# {display_name}\n\n{description}\n\n来源：{SOURCE_DOC}\n"}]
    if not row:
        row = Skill(id=uuid7(), account_id=account_id, display_name=display_name, original_name=original_name, description=description, storage_prefix=f"agentic-ai/{original_name}", draft_files=files, draft_manifest=[{"path": "SKILL.md", "storage": "reference"}], status="draft", static_scan_status="passed")
        db.session.add(row)
        db.session.flush()
    else:
        row.draft_files = files
        row.draft_manifest = [{"path": "SKILL.md", "storage": "reference"}]
    version = db.session.execute(select(SkillVersion).where(SkillVersion.skill_id == row.id).order_by(SkillVersion.version_number.desc())).scalars().first()
    if not version:
        version = SkillVersion(id=uuid7(), skill_id=row.id, account_id=account_id, version_number=1, files=files, manifest=row.draft_manifest, commit_message="agentic-ai 16-18 solution seed")
        db.session.add(version)
        db.session.flush()
        row.default_version_id = version.id
    return row


def _agent(account_id, spec: tuple[str, str, str]) -> MultiAgentOrchestration:
    name, key, description = spec
    row = db.session.execute(select(MultiAgentOrchestration).where(MultiAgentOrchestration.account_id == account_id, MultiAgentOrchestration.name == name)).scalar_one_or_none()
    if row:
        return row
    graph = {"mode": "supervisor", "agents": [{"key": key, "title": name, "description": description}], "publish_gate": "separate_approval"}
    row = MultiAgentOrchestration(id=uuid7(), account_id=account_id, name=name, mode="supervisor", icon="icon-mind-mapping", description=description, graph=graph, draft_graph=graph, status="draft")
    db.session.add(row)
    db.session.flush()
    return row


def _tools(account_id, specs):
    rows = []
    for source_name, label, tool_names in specs:
        provider = db.session.execute(select(ToolProvider).where(ToolProvider.account_id == account_id, ToolProvider.name == label)).scalar_one_or_none()
        if not provider:
            provider = ToolProvider(id=uuid7(), account_id=account_id, source_type="worker", name=label, description=f"{source_name} Worker protocol; source {SOURCE_DOC}", status="active", transport="local", config={"provider_id": source_name, "network_enabled": False, "source_doc": SOURCE_DOC})
            db.session.add(provider)
            db.session.flush()
        existing = {row.tool_key for row in db.session.execute(select(Tool).where(Tool.provider_id == provider.id)).scalars().all()}
        for tool_name in tool_names:
            if tool_name not in existing:
                db.session.add(Tool(id=uuid7(), account_id=account_id, provider_id=provider.id, source_type="worker", tool_key=tool_name, name=tool_name, description=f"受控 {tool_name} 动作", status="active", enabled=True, method="LOCAL", input_schema={"type": "object"}, tool_metadata={"source_doc": SOURCE_DOC, "publish_allowed": False}))
        rows.append(provider)
    return rows


def _solution_asset(account_id, project_key: str, spec: dict[str, Any], role: str, workflow: Workflow | None = None) -> SolutionAsset:
    name = spec["name"] if role == "solution" else f"{spec['name']}｜{role}"
    row = db.session.execute(select(SolutionAsset).where(SolutionAsset.account_id == account_id, SolutionAsset.name == name)).scalar_one_or_none()
    metadata = {"project_key": project_key, "package_role": role, "source_doc": SOURCE_DOC, "manifest": spec["manifest"], "config_schema": spec["schema"], "samples": spec["samples"], "acceptance": spec["acceptance"], "package_version": "1.0.0", "license_notice": "上游项目保留原始许可证与来源说明"}
    if not row:
        row = SolutionAsset(id=uuid7(), account_id=account_id, workflow_id=workflow.id if workflow else None, name=name, asset_type="solution_asset", source_type="agentic_ai_lesson", status="draft", description=spec["description"], asset_metadata=metadata)
        db.session.add(row)
        db.session.flush()
        version = SolutionAssetVersion(id=uuid7(), asset_id=row.id, account_id=account_id, workflow_id=workflow.id if workflow else None, version_number=1, source_text=SOURCE_DOC, spec=spec["schema"], node_summaries=[{"role": role, "manifest_count": len(spec["manifest"])}], draft_graph=workflow.graph if workflow else {}, generation_source="agentic_ai_seed", snapshot=metadata, change_summary=["scope limited to lesson 16-18"])
        db.session.add(version)
        db.session.flush()
        row.current_version_id = version.id
    else:
        row.asset_metadata = metadata
    return row


def _project(account_id, project_key: str, spec: dict[str, Any], refs: list[tuple[str, Any, str]]) -> WorkbenchProject:
    row = db.session.execute(select(WorkbenchProject).where(WorkbenchProject.owner_id == account_id, WorkbenchProject.name == spec["name"], WorkbenchProject.status == "active")).scalar_one_or_none()
    if not row:
        row = WorkbenchProject(owner_type="account", owner_id=account_id, name=spec["name"], description=spec["description"], icon="icon-folder", color="#2563EB")
        db.session.add(row)
        db.session.flush()
    for index, (asset_type, asset_id, role) in enumerate(refs):
        exists = db.session.execute(select(WorkbenchProjectAsset).where(WorkbenchProjectAsset.project_id == row.id, WorkbenchProjectAsset.asset_type == asset_type, WorkbenchProjectAsset.asset_id == asset_id)).scalar_one_or_none()
        if not exists:
            db.session.add(WorkbenchProjectAsset(project_id=row.id, asset_type=asset_type, asset_id=asset_id, role=role, sort_order=index))
    return row


def main() -> dict[str, Any]:
    seeded = []
    with app.app_context():
        account = db.session.execute(select(Account).where(Account.name == ACCOUNT_NAME)).scalar_one()
        for key, spec in PROJECTS.items():
            workflow = _workflow(spec["workflow"], account.id)
            skill = _skill(account.id, spec["skill"])
            agent = _agent(account.id, spec["agent"])
            providers = _tools(account.id, spec["tools"])
            primary = _solution_asset(account.id, key, spec, "solution", workflow)
            component_refs = [_solution_asset(account.id, key, spec, role) for role in ("config_schema", "samples", "acceptance", "manifest")]
            refs = [("solution_asset", primary.id, "solution")] + [("solution_asset", row.id, "package_component") for row in component_refs] + [("workflow", workflow.id, "workflow")] + [("skill", skill.id, "skill")] + [("multi_agent", agent.id, "agent")] + [("tool_provider", provider.id, "tool_worker") for provider in providers]
            project = _project(account.id, key, spec, refs)
            seeded.append({"project_id": str(project.id), "name": project.name, "asset_count": len(refs), "manifest_count": len(spec["manifest"])})
        db.session.commit()
    return {"source_doc": SOURCE_DOC, "projects": seeded}


if __name__ == "__main__":
    import json
    print(json.dumps(main(), ensure_ascii=False, indent=2))

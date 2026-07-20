"""Idempotent Workbench/asset registration for sections 12, 19 and 20.

The registry is intentionally data-driven so one seed command can make each
project visible and packageable through the existing Workbench APIs.  Every
project receives manifest, Workflow, Skill, Agent, Worker/Tool, config schema,
sample and acceptance assets; references are stored in WorkbenchProjectAsset.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select

from internal.extension.database_extension import db
from internal.model import (
    MultiAgentOrchestration,
    Skill,
    SolutionAsset,
    Tool,
    ToolProvider,
    Workflow,
    WorkbenchProject,
    WorkbenchProjectAsset,
)


PROJECT_SPECS: tuple[dict[str, Any], ...] = (
    {
        "key": "xhs-publisher",
        "name": "XHS 图文自动发布",
        "description": "第12节：单账号串行、人工扫码、草稿/发布审批的浏览器 Worker 方案。",
        "workflow": {"name": "XHS 发布审批 Workflow", "tool_call_name": "xhs_publisher_workflow", "graph": {"nodes": ["validate", "duplicate_check", "browser_job", "human_approval", "publish", "evidence"]}},
        "skill": {"display_name": "XHS Publisher Skill", "description": "校验图文并控制外置 Browser Job 的扫码续跑和人工审批。"},
        "agent": {"name": "XHS 发布审阅 Agent", "mode": "review", "description": "只负责重复发布与发布前内容判断。"},
        "worker": {"name": "XHS Browser Worker", "tool_key": "xhs_browser_job", "description": "外置 Playwright Worker 协议：start/status/resume/cancel/artifacts。"},
        "schema": {"account_key": "string", "title": "string", "body": "string", "images": "string[]", "mode": ["draft", "publish"]},
        "sample": {"title": "新品体验", "body": "后端 API 验收样例", "mode": "draft", "images": ["cover.png"]},
        "acceptance": ["不启动浏览器", "扫码后恢复同一 job_id", "人工确认后才允许发布", "截图/DOM/结果留痕"],
    },
    {
        "key": "github-secret-auditor",
        "name": "GitHub Secret Auditor",
        "description": "第19节：只读巡检优先，隔离修复预览，审批后分支/PR 发布。",
        "workflow": {"name": "Secret Auditor Workflow", "tool_call_name": "github_secret_auditor_workflow", "graph": {"nodes": ["snapshot", "skillspector_scan", "agent_review", "report", "repair_preview", "publish_approval"]}},
        "skill": {"display_name": "GitHub Secret Auditor Skill", "description": "执行只读规则扫描并输出脱敏报告，不持有发布权。"},
        "agent": {"name": "Secret Review Agent", "mode": "audit", "description": "复核疑似密钥并绑定文件、行号和哈希证据。"},
        "worker": {"name": "Git Workspace Worker", "tool_key": "git_workspace_audit", "description": "隔离工作区与测试/diff 产物；默认 allow_push=false。"},
        "schema": {"repository": "path", "allow_push": "boolean", "publish_mode": ["branch_or_pr", "none"]},
        "sample": {"repository": "./snapshot", "allow_push": False, "publish_mode": "none"},
        "acceptance": ["扫描结果脱敏", "不修改原仓库", "修复预览需人工审批", "禁止默认推主分支"],
    },
    {
        "key": "security-guardian",
        "name": "Security Guardian",
        "description": "第20节：只读证据采集、脱敏、审计建议和复检状态，不自动修改生产配置。",
        "workflow": {"name": "Security Guardian Workflow", "tool_call_name": "security_guardian_workflow", "graph": {"nodes": ["scope", "evidence_collector", "redactor", "static_scan", "risk_agent", "recommendation", "remediation", "verification"]}},
        "skill": {"display_name": "Security Guardian Skill", "description": "采集 Skill 来源/哈希、工具权限、HTTP 出站、Code 节点、审批和运行轨迹。"},
        "agent": {"name": "Security Risk Agent", "mode": "governance", "description": "将证据归因成风险并提出治理建议，不能宣称已治理。"},
        "worker": {"name": "Evidence Collector Worker", "tool_key": "security_evidence_collector", "description": "只读文件证据、哈希、大小和脱敏副本。"},
        "schema": {"roots": "path[]", "scope": "string", "read_only": "boolean"},
        "sample": {"roots": ["./skills", "./config"], "scope": "platform", "read_only": True},
        "acceptance": ["detected/recommendation_generated/remediation_confirmed/verified 分离", "证据复制时脱敏", "第一版不改生产配置", "复检有独立产物"],
    },
)


def _one(model, *conditions):
    return db.session.execute(select(model).where(*conditions)).scalar_one_or_none()


def register_project(account_id, spec: dict[str, Any]) -> dict[str, Any]:
    """Create/reuse one project's assets and return a package manifest."""
    project = _one(WorkbenchProject, WorkbenchProject.owner_id == account_id, WorkbenchProject.name == spec["name"], WorkbenchProject.status == "active")
    if project is None:
        project = WorkbenchProject(owner_type="account", owner_id=account_id, name=spec["name"], description=spec["description"], icon="icon-folder", color="#2563EB")
        db.session.add(project)
        db.session.flush()

    workflow_spec = spec["workflow"]
    workflow = _one(Workflow, Workflow.account_id == account_id, Workflow.tool_call_name == workflow_spec["tool_call_name"])
    if workflow is None:
        workflow = Workflow(account_id=account_id, name=workflow_spec["name"], tool_call_name=workflow_spec["tool_call_name"], description=spec["description"], graph=workflow_spec["graph"], draft_graph=workflow_spec["graph"], status="draft")
        db.session.add(workflow)
        db.session.flush()

    skill_spec = spec["skill"]
    skill = _one(Skill, Skill.display_name == skill_spec["display_name"])
    if skill is None:
        skill = Skill(account_id=account_id, display_name=skill_spec["display_name"], original_name=skill_spec["display_name"], description=skill_spec["description"], draft_manifest=[{"path": "SKILL.md", "description": skill_spec["description"]}], status="draft")
        db.session.add(skill)
        db.session.flush()

    agent_spec = spec["agent"]
    agent = _one(MultiAgentOrchestration, MultiAgentOrchestration.account_id == account_id, MultiAgentOrchestration.name == agent_spec["name"])
    if agent is None:
        agent = MultiAgentOrchestration(account_id=account_id, name=agent_spec["name"], mode=agent_spec["mode"], description=agent_spec["description"], graph={"role": agent_spec["mode"]}, draft_graph={"role": agent_spec["mode"]}, status="draft")
        db.session.add(agent)
        db.session.flush()

    worker_spec = spec["worker"]
    provider = _one(ToolProvider, ToolProvider.account_id == account_id, ToolProvider.name == worker_spec["name"])
    if provider is None:
        provider = ToolProvider(account_id=account_id, source_type="worker", name=worker_spec["name"], description=worker_spec["description"], status="active", transport="job", config={"protocol": ["start", "status", "resume", "cancel", "artifacts"], "browser_started_by_api": False})
        db.session.add(provider)
        db.session.flush()
    tool = _one(Tool, Tool.provider_id == provider.id, Tool.tool_key == worker_spec["tool_key"])
    if tool is None:
        tool = Tool(account_id=account_id, provider_id=provider.id, source_type="worker", tool_key=worker_spec["tool_key"], name=worker_spec["name"], description=worker_spec["description"], status="active", enabled=True, method="JOB", input_schema=spec["schema"], tool_metadata={"external_worker": True})
        db.session.add(tool)
        db.session.flush()

    assets: list[tuple[str, Any, str]] = [
        ("workflow", workflow.id, "workflow"),
        ("skill", skill.id, "skill"),
        ("multi_agent", agent.id, "agent"),
        ("tool_provider", provider.id, "worker"),
    ]
    metadata_assets = {
        "config_schema": spec["schema"],
        "sample": spec["sample"],
        "acceptance": spec["acceptance"],
    }
    for asset_type, payload in metadata_assets.items():
        name = f"{spec['name']}｜{asset_type}"
        row = _one(SolutionAsset, SolutionAsset.account_id == account_id, SolutionAsset.name == name)
        if row is None:
            row = SolutionAsset(account_id=account_id, name=name, asset_type=asset_type, source_type="agentic_project", status="published", description=f"{spec['name']} {asset_type}", asset_metadata={"project_key": spec["key"], "payload": payload})
            db.session.add(row)
            db.session.flush()
        # Workbench references the canonical solution_asset type while the
        # row's asset_type records whether it is schema, sample or acceptance.
        assets.append(("solution_asset", row.id, asset_type))

    manifest_name = f"{spec['name']}｜solution manifest"
    manifest = _one(SolutionAsset, SolutionAsset.account_id == account_id, SolutionAsset.name == manifest_name)
    if manifest is None:
        manifest = SolutionAsset(account_id=account_id, name=manifest_name, asset_type="solution_manifest", source_type="agentic_project", status="published", description=spec["description"], asset_metadata={"project_key": spec["key"], "version": "1.0.0", "source_sections": [12, 19, 20], "packageable": True})
        db.session.add(manifest)
        db.session.flush()
    assets.append(("solution_asset", manifest.id, "manifest"))

    # This registry owns the references for these named projects.  Replacing
    # the set removes stale aliases from an earlier seed while preserving all
    # underlying assets and their histories.
    for stale in db.session.execute(select(WorkbenchProjectAsset).where(WorkbenchProjectAsset.project_id == project.id)).scalars().all():
        db.session.delete(stale)
    db.session.flush()
    for index, (asset_type, asset_id, role) in enumerate(assets):
        db.session.add(WorkbenchProjectAsset(project_id=project.id, asset_type=asset_type, asset_id=asset_id, role=role, sort_order=index))
    db.session.flush()
    refs = [{"asset_type": asset_type, "asset_id": str(asset_id), "role": role} for asset_type, asset_id, role in assets]
    manifest.asset_metadata = {**(manifest.asset_metadata or {}), "assets": refs, "config_schema": spec["schema"], "sample": spec["sample"], "acceptance": spec["acceptance"]}
    return {"project_id": str(project.id), "project_key": spec["key"], "name": project.name, "package": {"version": "1.0.0", "assets": refs, "manifest_asset_id": str(manifest.id)}}


def register_all(account_id) -> list[dict[str, Any]]:
    results = [register_project(account_id, spec) for spec in PROJECT_SPECS]
    db.session.commit()
    return results

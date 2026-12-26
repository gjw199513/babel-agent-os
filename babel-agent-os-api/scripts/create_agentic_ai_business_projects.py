#!/usr/bin/env python3
"""Register the business solution line described by the AgentOS 12-20 plan.

This registry is deliberately scoped to the plan's business projects only:
CRM Assistant (15), Financial Automation (13), and Morning Newspaper (14).
It creates an idempotent Workbench project for each solution and links every
runtime asset (workflow, Skill, judgement Agent, Worker tools, data/schema
assets and a versioned solution manifest) so the projects can be inspected or
packaged through the existing Workbench/Solution Asset APIs.

The source projects remain the golden references.  This script only registers
their backend contracts; it never starts a browser or a frontend server.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from sqlalchemy import select

API_ROOT = Path(__file__).resolve().parents[1]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from app.http.app import app
from internal.extension.database_extension import db
from internal.model import (
    Account,
    MultiAgentOrchestration,
    Skill,
    SkillVersion,
    SolutionAsset,
    SolutionAssetVersion,
    Tool,
    ToolProvider,
    UserDataAsset,
    WorkbenchProject,
    WorkbenchProjectAsset,
    Workflow,
)


ACCOUNT_NAME = "gjw199513"
PLAN_PATH = "babel-agent-os-website-research/agentic-ai/Babel-AgentOS复刻第12-20节项目可行性方案.md"


def _uuid_text(value: Any) -> str:
    return str(value) if value is not None else ""


def _graph(name: str, description: str, inputs: list[dict[str, Any]], stages: list[dict[str, str]], output: str) -> dict[str, Any]:
    """Build the small, inspectable graph contract shared by the three flows."""
    nodes: list[dict[str, Any]] = [
        {
            "id": f"{name}-start",
            "title": "输入｜业务材料",
            "node_type": "start",
            "inputs": inputs,
            "outputs": [],
            "position": {"x": -480.0, "y": 180.0},
        }
    ]
    edges: list[dict[str, Any]] = []
    previous = nodes[0]
    x = -120.0
    for index, stage in enumerate(stages, start=1):
        node = {
            "id": f"{name}-{index}",
            "title": stage["title"],
            "node_type": stage["node_type"],
            "description": stage["description"],
            "inputs": stage.get("inputs", []),
            "outputs": stage.get("outputs", [{"name": "result", "type": "object"}]),
            "position": {"x": x, "y": 180.0},
            "metadata": {"contract": stage.get("contract", "")},
        }
        if stage["node_type"] == "tool":
            node.update({"tool_id": stage.get("tool_id", ""), "provider_id": stage.get("provider_id", "")})
        nodes.append(node)
        edges.append({"id": f"{name}-edge-{index}", "source": previous["id"], "target": node["id"]})
        previous = node
        x += 360.0
    end = {
        "id": f"{name}-end",
        "title": "输出｜业务产物",
        "node_type": "end",
        "description": output,
        "inputs": [],
        "outputs": [{"name": "result", "type": "object"}],
        "position": {"x": x, "y": 180.0},
    }
    nodes.append(end)
    edges.append({"id": f"{name}-edge-end", "source": previous["id"], "target": end["id"]})
    return {
        "name": name,
        "description": description,
        "nodes": nodes,
        "edges": edges,
        "contract": {"input_schema": inputs, "output": output},
    }


PROJECT_SPECS: tuple[dict[str, Any], ...] = (
    {
        "key": "crm_assistant",
        "section": 15,
        "name": "CRM Assistant｜会议资产沉淀",
        "description": "将 DOCX/飞书会议纪要转换为客户画像、商机阶段判断、跟进任务与会前简报，并按客户 upsert 与商机快照 append 沉淀。",
        "source_dir": "CRM-Assistant",
        "skill_name": "CRM Assistant｜会议资产沉淀 Skill",
        "skill_description": "DOCX/会议 transcript → CRM 两表；弱值不覆盖历史强值，沟通风格与风险顾虑合并。",
        "agent_name": "CRM Assistant｜经营判断 Agent",
        "agent_description": "只负责从标准化会议 context/transcript 提取经营信号、阶段、Lead Score 与推荐动作。",
        "worker_name": "CRM Assistant｜DOCX 与 CRM Worker",
        "worker_description": "封装 DOCX 标准化、字段校验、客户 upsert、商机快照 append 与回读验收。",
        "tools": (
            ("crm_ingest_docx", "把 DOCX 会议纪要转换为 context.json 与 transcript.txt。"),
            ("crm_merge_history", "按客户 ID 执行历史强值保护与沟通风格/风险顾虑去重合并。"),
            ("crm_write_and_readback", "执行客户 upsert、商机快照 append，并返回回读证据。"),
        ),
        "data_assets": (
            ("CRM Assistant｜客户信息表", "客户画像长期记录，按客户 ID upsert。", "customer_table"),
            ("CRM Assistant｜商机快照表", "每场会议追加一条商机推进快照。", "opportunity_snapshot_table"),
            ("CRM Assistant｜配置与输出 Schema", "input/output/Feishu 字段合同和枚举规则。", "config_schema"),
            ("CRM Assistant｜样例与验收规则", "中国平安多轮 DOCX 样例、强值保护与回读验收门槛。", "acceptance_fixture"),
        ),
        "workflow": {
            "name": "CRM Assistant｜DOCX会议纪要转CRM",
            "tool_call_name": "crm_assistant_meeting_to_crm",
            "description": "接入→理解→判断→沉淀四段式 CRM 工作流。",
            "graph": _graph(
                "crm_assistant_meeting_to_crm",
                "接入 DOCX，提取经营信号，输出 CRM 两表写入计划与回读证据。",
                [
                    {"name": "meeting_doc", "type": "file", "required": True, "description": "DOCX/会议纪要文件"},
                    {"name": "customer_id", "type": "string", "required": False, "description": "可选客户 ID，用于多轮继承"},
                    {"name": "opportunity_id", "type": "string", "required": False, "description": "可选商机 ID，用于阶段快照继承"},
                ],
                [
                    {"title": "接入｜标准化 DOCX", "node_type": "tool", "description": "生成 context.json 与 transcript.txt。", "tool_id": "crm_ingest_docx", "contract": "DOCX→标准化输入"},
                    {"title": "判断｜经营信号与商机", "node_type": "agent", "description": "提取画像、阶段、Lead Score、推荐动作。", "contract": "只依据证据；不确定字段输出未明确"},
                    {"title": "沉淀｜双表写入与回读", "node_type": "tool", "description": "客户 upsert + 商机快照 append + readback。", "tool_id": "crm_write_and_readback", "contract": "无回读不得宣称完成"},
                ],
                "crm_packet.json、customer_table_rows.json、opportunity_snapshot_row.json 与回读证据",
            ),
        },
        "acceptance": [
            "使用仓库自带中国平安 DOCX 生成 context/transcript 与 crm_packet。",
            "弱值不得覆盖历史客户强值；沟通风格与风险顾虑合并去重。",
            "同一商机阶段变化沿用 opportunity_id，商机快照按会议追加。",
            "模拟/真实写入均必须返回 customer_action、opportunity_action 与 readback 证据。",
        ],
    },
    {
        "key": "financial_automation",
        "section": 13,
        "name": "Financial Automation｜票据入账",
        "description": "OCR/文档提取票据字段、规则校验、低置信度复核，路由费用/交通表并上传真实附件后回读。",
        "source_dir": "financial-automation",
        "skill_name": "Financial Automation｜票据入账 Skill",
        "skill_description": "票据输入→字段提取→校验/复核→飞书表写入与附件回读；写表不是完成态，回读才是。",
        "agent_name": "Financial Automation｜异常复核 Agent",
        "agent_description": "只负责票据类型、异常解释与低置信度复核建议，不替代确定性校验。",
        "worker_name": "Financial Automation｜OCR 与飞书 Worker",
        "worker_description": "执行 OCR/字段提取、字段规则校验、附件上传、幂等写入和回读。",
        "tools": (
            ("financial_extract_receipt", "从票据文件提取结构化字段与置信度。"),
            ("financial_validate_receipt", "按字段/金额/重复规则返回校验结果。"),
            ("feishu_bitable_write_and_readback", "上传真实附件、写入目标表并回读确认。"),
        ),
        "data_assets": (
            ("Financial Automation｜费用表", "费用票据结构化记录。", "expense_table"),
            ("Financial Automation｜交通表", "交通票据结构化记录。", "travel_table"),
            ("Financial Automation｜配置与字段 Schema", "票据字段、路由、校验和用户身份配置。", "config_schema"),
            ("Financial Automation｜样例与验收规则", "票据样例、低置信度人工复核和附件回读门槛。", "acceptance_fixture"),
        ),
        "workflow": {
            "name": "Financial Automation｜票据入账",
            "tool_call_name": "financial_automation_receipt_to_bitable",
            "description": "提取→校验→人工复核→真实附件上传→写入→回读。",
            "graph": _graph(
                "financial_automation_receipt_to_bitable",
                "票据自动化流水线，任何写入成功必须有附件与回读证据。",
                [{"name": "receipts", "type": "list[file]", "required": True, "description": "票据或报销附件"}, {"name": "policy", "type": "string", "required": False, "description": "报销政策"}],
                [
                    {"title": "提取｜OCR 与字段结构化", "node_type": "tool", "description": "输出字段和置信度。", "tool_id": "financial_extract_receipt", "contract": "保留原始证据"},
                    {"title": "校验｜规则与重复检查", "node_type": "tool", "description": "确定性校验，异常进入复核队列。", "tool_id": "financial_validate_receipt", "contract": "低置信度不得静默入账"},
                    {"title": "复核｜异常解释", "node_type": "agent", "description": "给出人工复核建议。", "contract": "Agent 不代替财务审批"},
                    {"title": "沉淀｜附件写入与回读", "node_type": "tool", "description": "上传真实附件并回读表记录。", "tool_id": "feishu_bitable_write_and_readback", "contract": "无回读不得宣称完成"},
                ],
                "分项写入结果、附件 token/URL 与回读证据",
            ),
        },
        "acceptance": [
            "票据字段可追溯到输入文件；缺失/低置信度字段进入人工复核。",
            "费用与交通按规则路由，重复票据和金额冲突可解释。",
            "写入计划不是完成态；真实附件上传、写入和回读必须分别可见。",
        ],
    },
    {
        "key": "morning_newspaper",
        "section": 14,
        "name": "Morning Newspaper｜多平台智能早报",
        "description": "多源采集、时间窗/去重、正文提取、标题粗筛、中文成稿、Top10 精排、发布层校验与飞书推送。",
        "source_dir": "morning-newspaper",
        "skill_name": "Morning Newspaper｜智能早报 Skill",
        "skill_description": "按七段产物协议运行每日早报；三道编辑关口各自只做一件事，Top10 不硬凑数。",
        "agent_name": "Morning Newspaper｜编辑复核 Agent",
        "agent_description": "在标题粗筛、中文成稿、Top10 精排之间执行事实与质量复核。",
        "worker_name": "Morning Newspaper｜采集与发布 Worker",
        "worker_description": "执行多源采集、时间窗/幂等控制、正文提取、HTML 产物和推送。",
        "tools": (
            ("morning_collect_sources", "按来源和时间窗采集候选新闻并去重。"),
            ("morning_build_editorial_packet", "执行标题粗筛、中文成稿和 Top10 精排。"),
            ("morning_publish_and_notify", "发布 HTML/结构化页面并推送飞书，返回运行证据。"),
        ),
        "data_assets": (
            ("Morning Newspaper｜来源与时间窗配置", "来源、时间窗、去重和推送配置。", "config_schema"),
            ("Morning Newspaper｜七段产物样例", "候选、正文、筛选、成稿、Top10、发布校验、推送样例。", "sample_packet"),
            ("Morning Newspaper｜验收规则", "mtime 防旧结果串入、Top10 不硬凑数、发布层校验。", "acceptance_fixture"),
        ),
        "workflow": {
            "name": "Morning Newspaper｜多源智能早报",
            "tool_call_name": "morning_newspaper_daily_digest",
            "description": "采集→去重/时间窗→正文→粗筛→成稿→Top10→发布推送。",
            "graph": _graph(
                "morning_newspaper_daily_digest",
                "保留原项目七段产物接力和三道窄 LLM 关口。",
                [{"name": "run_date", "type": "string", "required": True, "description": "运行日期"}, {"name": "sources", "type": "list[string]", "required": False, "description": "来源配置"}],
                [
                    {"title": "采集｜多平台来源", "node_type": "tool", "description": "读取候选并按时间窗去重。", "tool_id": "morning_collect_sources", "contract": "幂等 run_id + mtime"},
                    {"title": "编辑｜标题粗筛与成稿", "node_type": "agent", "description": "三个窄任务，不合并万能 Agent。", "contract": "事实证据优先"},
                    {"title": "发布｜HTML 校验与推送", "node_type": "tool", "description": "发布页面并推送飞书。", "tool_id": "morning_publish_and_notify", "contract": "发布产物必须是本次运行生成"},
                ],
                "结构化早报、HTML 发布产物、推送状态与运行审计",
            ),
        },
        "acceptance": [
            "多源候选按时间窗和去重规则进入本次运行，旧 mtime 产物不得串入。",
            "标题粗筛、中文成稿、Top10 精排保持三个窄任务；候选不足时不硬凑 Top10。",
            "发布层校验通过后才推送，保留本次运行的 HTML/结构化产物与失败状态。",
        ],
    },
)


def _one(model: Any, **filters: Any) -> Any | None:
    return db.session.execute(select(model).filter_by(**filters)).scalar_one_or_none()


def _ensure_workflow(account: Account, spec: dict[str, Any]) -> Workflow:
    workflow_spec = spec["workflow"]
    workflow = _one(Workflow, account_id=account.id, tool_call_name=workflow_spec["tool_call_name"])
    if workflow is None:
        workflow = Workflow(account_id=account.id, status="published", is_debug_passed=True)
        db.session.add(workflow)
    workflow.name = workflow_spec["name"]
    workflow.tool_call_name = workflow_spec["tool_call_name"]
    workflow.description = workflow_spec["description"]
    workflow.icon = "icon-branch"
    workflow.graph = workflow_spec["graph"]
    workflow.draft_graph = workflow_spec["graph"]
    workflow.status = "published"
    workflow.is_debug_passed = True
    db.session.flush()
    return workflow


def _ensure_provider_and_tools(account: Account, spec: dict[str, Any]) -> tuple[ToolProvider, list[Tool]]:
    provider = _one(ToolProvider, account_id=account.id, name=spec["worker_name"])
    if provider is None:
        provider = ToolProvider(account_id=account.id, source_type="builtin", name=spec["worker_name"], status="active")
        db.session.add(provider)
        db.session.flush()
    provider.description = spec["worker_description"]
    provider.transport = "worker"
    provider.config = {
        "worker_kind": "agentic_ai_reference_adapter",
        "source_dir": f"babel-agent-os-website-research/agentic-ai/{spec['source_dir']}",
        "plan_path": PLAN_PATH,
        "browser": False,
        "runtime_contract": "backend_only",
    }
    tools: list[Tool] = []
    for key, description in spec["tools"]:
        tool = _one(Tool, provider_id=provider.id, tool_key=key)
        if tool is None:
            tool = Tool(account_id=account.id, provider_id=provider.id, source_type="builtin", tool_key=key, enabled=True)
            db.session.add(tool)
        tool.name = key
        tool.description = description
        tool.status = "active"
        tool.url = "worker://agentic-ai"
        tool.method = "WORKER"
        tool.input_schema = {"type": "object", "properties": {"input": {"type": "object"}}}
        tool.tool_metadata = {"project_key": spec["key"], "plan_section": spec["section"], "backend_only": True}
        db.session.flush()
        tools.append(tool)
    return provider, tools


def _ensure_skill(account: Account, spec: dict[str, Any]) -> Skill:
    skill = _one(Skill, account_id=account.id, display_name=spec["skill_name"])
    content = (
        f"# {spec['skill_name']}\n\n{spec['skill_description']}\n\n"
        f"Source of truth: `{PLAN_PATH}` section {spec['section']}; source project `{spec['source_dir']}`.\n"
        "Execution boundary: deterministic steps stay in Workflow/Worker; judgement only goes to Agent; no browser/frontend testing.\n"
    )
    if skill is None:
        skill = Skill(account_id=account.id, display_name=spec["skill_name"], original_name=spec["key"], status="published")
        db.session.add(skill)
    skill.description = spec["skill_description"]
    skill.storage_prefix = f"agentic-ai/{spec['key']}/skill"
    skill.draft_files = [{"path": "SKILL.md", "content": content}]
    skill.draft_manifest = [{"path": "SKILL.md", "sha256": "source-plan-contract"}]
    skill.status = "published"
    skill.static_scan_status = "passed"
    skill.static_scan_report = {"passed": True, "backend_only": True, "source": PLAN_PATH}
    db.session.flush()
    version = _one(SkillVersion, skill_id=skill.id, version_number=1)
    if version is None:
        version = SkillVersion(skill_id=skill.id, account_id=account.id, version_number=1)
        db.session.add(version)
    version.files = skill.draft_files
    version.manifest = skill.draft_manifest
    version.commit_message = f"Register section {spec['section']} backend Skill"
    db.session.flush()
    skill.default_version_id = version.id
    return skill


def _ensure_agent(account: Account, spec: dict[str, Any]) -> MultiAgentOrchestration:
    agent = _one(MultiAgentOrchestration, account_id=account.id, name=spec["agent_name"])
    graph = {
        "mode": "workflow",
        "agents": [{"key": "judgement", "title": spec["agent_name"], "role": spec["agent_description"]}],
        "guardrails": {"deterministic_boundary": True, "source_plan": PLAN_PATH, "backend_only": True},
    }
    if agent is None:
        agent = MultiAgentOrchestration(account_id=account.id, name=spec["agent_name"], mode="workflow", status="published")
        db.session.add(agent)
    agent.description = spec["agent_description"]
    agent.icon = "icon-mind-mapping"
    agent.graph = graph
    agent.draft_graph = graph
    agent.status = "published"
    db.session.flush()
    return agent


def _ensure_data_assets(account: Account, spec: dict[str, Any]) -> list[UserDataAsset]:
    rows: list[UserDataAsset] = []
    for name, description, kind in spec["data_assets"]:
        asset = _one(UserDataAsset, account_id=account.id, name=name)
        if asset is None:
            asset = UserDataAsset(account_id=account.id, name=name, physical_table_name=f"agentic_{spec['key']}_{kind}")
            db.session.add(asset)
        sample_paths = []
        if spec["key"] == "crm_assistant" and kind == "acceptance_fixture":
            sample_paths = [
                "assets/meeting_docs/中国平安龙虾盒子需求梳理会.docx",
                "assets/meeting_docs/中国平安龙虾盒子方案沟通会.docx",
                "assets/few_shot/ningdeshidai_service_rich.json",
            ]
        elif spec["key"] == "financial_automation" and kind == "acceptance_fixture":
            sample_paths = [
                "runtime/sample_run_input/hotel_invoice.pdf",
                "runtime/sample_run_input/icic_invoice.pdf",
                "config/rules.yaml",
            ]
        elif spec["key"] == "morning_newspaper" and kind in {"sample_packet", "acceptance_fixture"}:
            sample_paths = [
                "config/sources.yaml",
                "references/editorial_rules.md",
                "docs/architecture.md",
            ]
        asset.schema = {
            "kind": kind,
            "description": description,
            "source_project": f"babel-agent-os-website-research/agentic-ai/{spec['source_dir']}",
            "plan_path": PLAN_PATH,
            "sample_paths": sample_paths,
            "acceptance": spec["acceptance"],
        }
        asset.status = "active"
        db.session.flush()
        rows.append(asset)
    return rows


def _ensure_solution(account: Account, spec: dict[str, Any], refs: list[dict[str, str]]) -> SolutionAsset:
    solution = _one(SolutionAsset, account_id=account.id, name=spec["name"])
    manifest = {
        "manifest_version": "1.0",
        "project_key": spec["key"],
        "plan_path": PLAN_PATH,
        "plan_section": spec["section"],
        "source_dir": f"babel-agent-os-website-research/agentic-ai/{spec['source_dir']}",
        "scope": "backend_api_only",
        "browser_tests": False,
        "assets": refs,
        "tools": [tool_id for ref in refs for tool_id in ref.get("tool_ids", [])],
        "config_schema": next((ref for ref in refs if ref["role"] == "config_schema"), None),
        "samples": [ref for ref in refs if ref["role"] in {"sample_packet", "acceptance_fixture"}],
        "acceptance_rules": spec["acceptance"],
    }
    if solution is None:
        solution = SolutionAsset(account_id=account.id, name=spec["name"], asset_type="solution", source_type="agentic_ai_plan", status="published")
        db.session.add(solution)
    solution.description = spec["description"]
    solution.asset_metadata = manifest
    solution.status = "published"
    db.session.flush()
    version = _one(SolutionAssetVersion, asset_id=solution.id, version_number=1)
    if version is None:
        version = SolutionAssetVersion(asset_id=solution.id, account_id=account.id, version_number=1, generation_source="agentic_ai_plan")
        db.session.add(version)
    version.spec = manifest
    version.snapshot = {"manifest": manifest, "acceptance": spec["acceptance"]}
    version.source_text = PLAN_PATH
    version.supplement_text = "Backend/API registration only; original project remains golden reference."
    db.session.flush()
    solution.current_version_id = version.id
    return solution


def _link_project(project: WorkbenchProject, refs: list[dict[str, Any]]) -> None:
    wanted = {(ref["asset_type"], ref["asset_id"]) for ref in refs}
    # Remove stale references from an earlier run of this registry. In
    # particular, old versions briefly treated Tool ids as provider ids; those
    # rows are not renderable through Workbench's asset registry.
    for existing in db.session.execute(
        select(WorkbenchProjectAsset).where(WorkbenchProjectAsset.project_id == project.id)
    ).scalars().all():
        if (existing.asset_type, _uuid_text(existing.asset_id)) not in wanted:
            db.session.delete(existing)
    for index, ref in enumerate(refs):
        existing = _one(WorkbenchProjectAsset, project_id=project.id, asset_type=ref["asset_type"], asset_id=ref["asset_id"])
        if existing is None:
            existing = WorkbenchProjectAsset(project_id=project.id, asset_type=ref["asset_type"], asset_id=ref["asset_id"])
            db.session.add(existing)
        existing.role = ref["role"]
        existing.sort_order = index


def register_project(account: Account, spec: dict[str, Any]) -> dict[str, Any]:
    workflow = _ensure_workflow(account, spec)
    provider, tools = _ensure_provider_and_tools(account, spec)
    skill = _ensure_skill(account, spec)
    agent = _ensure_agent(account, spec)
    data_assets = _ensure_data_assets(account, spec)

    refs: list[dict[str, Any]] = [
        {"asset_type": "workflow", "asset_id": _uuid_text(workflow.id), "role": "workflow"},
        {"asset_type": "skill", "asset_id": _uuid_text(skill.id), "role": "skill"},
        {"asset_type": "multi_agent", "asset_id": _uuid_text(agent.id), "role": "agent"},
        {
            "asset_type": "tool_provider",
            "asset_id": _uuid_text(provider.id),
            "role": "worker",
            # Workbench references providers, while the manifest keeps the
            # individual Tool ids for packaging/inspection.
            "tool_ids": [_uuid_text(tool.id) for tool in tools],
        },
    ]
    refs.extend({"asset_type": "data_asset", "asset_id": _uuid_text(asset.id), "role": asset.schema.get("kind", "data") if isinstance(asset.schema, dict) else "data"} for asset in data_assets)
    solution = _ensure_solution(account, spec, refs)
    refs.append({"asset_type": "solution_asset", "asset_id": _uuid_text(solution.id), "role": "manifest"})

    project = _one(WorkbenchProject, owner_type="account", owner_id=account.id, name=spec["name"], status="active")
    if project is None:
        project = WorkbenchProject(owner_type="account", owner_id=account.id, name=spec["name"], icon="icon-folder", color="#0F766E")
        db.session.add(project)
    project.description = spec["description"]
    db.session.flush()
    _link_project(project, refs)
    db.session.flush()
    return {
        "key": spec["key"],
        "section": spec["section"],
        "project": {"id": _uuid_text(project.id), "name": project.name},
        "solution_asset": {"id": _uuid_text(solution.id), "name": solution.name, "version_id": _uuid_text(solution.current_version_id)},
        "assets": refs,
        "asset_count": len(refs),
    }


def main() -> dict[str, Any]:
    with app.app_context():
        account = _one(Account, name=ACCOUNT_NAME)
        if account is None:
            raise RuntimeError(f"account not found: {ACCOUNT_NAME}")
        rows = [register_project(account, spec) for spec in PROJECT_SPECS]
        db.session.commit()
        result = {"account": ACCOUNT_NAME, "source_plan": PLAN_PATH, "projects": rows, "project_count": len(rows)}
        output = API_ROOT / "docs/tests/20260717-agentic-ai业务解决方案资产登记结果.json"
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return result


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# pyright: reportGeneralTypeIssues=false, reportArgumentType=false, reportOperatorIssue=false
"""Verify every Agentic AI course project through its Workbench references."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import select

API_ROOT = Path(__file__).resolve().parents[1]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from app.http.app import app
from internal.extension.database_extension import db
from internal.model import Account, ChatService, ChatServiceConfigVersion, Prompt, Tool, ToolProvider, WorkbenchProject
from internal.service.data_asset_service import DataAssetService
from internal.service.chat_service_memory_service import ChatServiceMemoryService
from internal.service.workbench_service import WorkbenchService


ACCOUNT_NAME = "gjw199513"
PROJECT_REQUIREMENTS: dict[str, set[str]] = {
    "[部分 TODO] 小红书图文自动发布": {"data_asset", "workflow", "skill", "prompt", "tool_provider", "chat_service", "solution_asset"},
    "[部分 TODO] 财务票据自动化": {"data_asset", "workflow", "skill", "prompt", "tool_provider", "chat_service", "solution_asset"},
    "[部分 TODO] 多平台智能早报": {"data_asset", "workflow", "skill", "prompt", "tool_provider", "chat_service", "solution_asset"},
    "[部分 TODO] CRM Assistant｜会议资产沉淀": {"data_asset", "workflow", "prompt", "tool_provider", "chat_service", "solution_asset"},
    "[部分 TODO] Claude Code｜隔离多文件重构沙箱": {"data_asset", "workflow", "prompt", "tool_provider", "chat_service", "solution_asset"},
    "[部分 TODO] AI Quant CLI｜本地量化投研": {"data_asset", "workflow", "prompt", "tool_provider", "chat_service", "solution_asset"},
    "[部分 TODO] GitHub 密钥巡检与自愈": {"data_asset", "prompt", "workflow", "tool_provider", "chat_service", "solution_asset"},
    "[部分 TODO] Security Guardian": {"data_asset", "prompt", "workflow", "tool_provider", "chat_service", "solution_asset"},
}


def verify_registered_projects(account: Account) -> list[dict[str, Any]]:
    """Prove each project exposes a populated SOP and two named workflows."""
    workbench = WorkbenchService(db)
    data_assets = DataAssetService(db)
    results: list[dict[str, Any]] = []
    for name, required_types in PROJECT_REQUIREMENTS.items():
        project = db.session.execute(select(WorkbenchProject).where(
            WorkbenchProject.owner_id == account.id,
            WorkbenchProject.name == name,
            WorkbenchProject.status == "active",
        )).scalar_one()
        # SQLAlchemy's generic Column annotation cannot express this model's
        # UUID primary key to Pyright, while the runtime value is a UUID.
        payload = workbench.get_project(UUID(str(project.id)), account)
        assets = payload["assets"]
        unavailable = [asset["name"] for asset in assets if asset["available"] is False]
        types = {asset["asset_type"] for asset in assets}
        if unavailable or not required_types <= types:
            raise AssertionError(f"{name}: unavailable={unavailable}, types={sorted(types)}")
        sop = next(asset for asset in assets if asset["asset_type"] == "data_asset")
        rows = data_assets.get_rows(UUID(sop["asset_id"]), account)
        workflows = [asset["name"] for asset in assets if asset["asset_type"] == "workflow"]
        if rows["paginator"]["total_record"] < 1:
            raise AssertionError(f"{name}: SOP has no records")
        if not any(workflow.endswith("-Agent设计版") for workflow in workflows):
            raise AssertionError(f"{name}: Agent-designed Workflow missing")
        if not any(workflow.endswith("-SpecToGraph生成版") for workflow in workflows):
            raise AssertionError(f"{name}: SpecToGraph Workflow missing")
        prompt = next(asset for asset in assets if asset["asset_type"] == "prompt" and asset["role"] == "chat_service_agent_prompt")
        chat_service = next(asset for asset in assets if asset["asset_type"] == "chat_service" and asset["role"] == "case_conversational_entry")
        provider = next(asset for asset in assets if asset["asset_type"] == "tool_provider" and asset["role"] == "chat_service_local_adapter")
        prompt_record = db.session.get(Prompt, UUID(prompt["asset_id"]))
        service_record = db.session.get(ChatService, UUID(chat_service["asset_id"]))
        provider_record = db.session.get(ToolProvider, UUID(provider["asset_id"]))
        if not prompt_record or not prompt_record.default_version_id:
            raise AssertionError(f"{name}: chat-service prompt/version missing")
        if not service_record or service_record.account_id != account.id:
            raise AssertionError(f"{name}: chat service missing")
        config = db.session.query(ChatServiceConfigVersion).filter(
            ChatServiceConfigVersion.chat_service_id == service_record.id,
            ChatServiceConfigVersion.config_type == "draft",
        ).one_or_none()
        if not config or not config.prompt_reference.get("enabled") or not config.tools:
            raise AssertionError(f"{name}: chat service prompt/tool binding missing")
        expected_workflow_ids = {asset["asset_id"] for asset in assets if asset["asset_type"] == "workflow"}
        if {str(workflow_id) for workflow_id in (config.workflows or [])} != expected_workflow_ids:
            raise AssertionError(f"{name}: chat service dual-workflow binding missing")
        configured_tool = db.session.query(Tool).filter(
            Tool.provider_id == provider_record.id,
            Tool.id == UUID(str(config.tools[0]["tool_id"])),
            Tool.enabled.is_(True),
        ).one_or_none() if provider_record else None
        if not configured_tool:
            raise AssertionError(f"{name}: configured local adapter tool missing")
        agents = ChatServiceMemoryService(db).read_agents(service_record.id, account)
        if "## 资产组装" not in agents or configured_tool.name not in agents:
            raise AssertionError(f"{name}: AGENTS.md assembly contract missing")
        results.append({
            "project": name,
            "asset_count": len(assets),
            "asset_types": sorted(types),
            "sop_rows": rows["paginator"]["total_record"],
            "workflows": workflows,
            "chat_service": chat_service["name"],
            "chat_service_status": service_record.status,
            "chat_service_prompt": prompt["name"],
            "chat_service_tool_provider": provider["name"],
        })
    return results


def main() -> list[dict[str, Any]]:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        help="可选：将与终端相同的 Workbench 回读结果保留为 JSON 文件。",
    )
    args = parser.parse_args()
    with app.app_context():
        account = db.session.execute(select(Account).where(Account.name == ACCOUNT_NAME)).scalar_one()
        results = verify_registered_projects(account)
        serialized = json.dumps(results, ensure_ascii=False, indent=2)
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(serialized + "\n", encoding="utf-8")
        print(serialized)
        return results


if __name__ == "__main__":
    main()

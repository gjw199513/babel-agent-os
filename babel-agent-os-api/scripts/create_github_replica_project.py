#!/usr/bin/env python
"""Create the persistent local acceptance project for the GitHub vertical tools.

This is intentionally idempotent: rerunning the acceptance pass reuses the same
named project/services/categories and only refreshes their references. Nothing is
deleted so the local account keeps its test history and generated assets.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from sqlalchemy import select

# Keep the project-creation script runnable both as a module and as
# ``uv run python scripts/create_github_replica_project.py``.
API_ROOT = Path(__file__).resolve().parents[1]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from app.http.app import app
from app.http.module import injector
from internal.entity.chat_service_entity import ChatServiceConfigType, ChatServiceStatus, DEFAULT_CHAT_SERVICE_CONFIG
from internal.extension.database_extension import db
from internal.model import (
    Account,
    ChatService,
    ChatServiceConfigVersion,
    WorkbenchCategory,
    WorkbenchCategoryAsset,
    WorkbenchProject,
    WorkbenchProjectAsset,
    Workflow,
)
from internal.service.chat_service_memory_service import ChatServiceMemoryService
from internal.service.workbench_service import WorkbenchService


ACCOUNT_NAME = "gjw199513"
PROJECT_NAME = "GitHub 工具复刻全量项目"
SERVICE_SPECS = (
    (
        "GitHub复刻服务｜文档与知识处理",
        "将文档、网页、PDF、Office 和 Markdown 解析能力组织成可在对话服务中调用的 Workflow 集合。",
        [
            "github_markitdown_convert_workflow",
            "github_markdown_query_workflow",
            "github_liteparse_document_workflow",
            "github_quarkdown_render_workflow",
            "github_office_preview_workflow",
            "github_pdf_translate_workflow",
            "github_firecrawl_extract_workflow",
            "github_scrapling_extract_workflow",
        ],
    ),
    (
        "GitHub复刻服务｜图表与内容生成",
        "将信息图、图表、提示词、插图、HTML 截图和流程图能力组织成可复用的 Workflow 集合。",
        [
            "github_infographic_render_workflow",
            "github_antv_chart_generate_workflow",
            "github_prompt_optimize_workflow",
            "github_illustration_plan_workflow",
            "github_html_to_image_workflow",
            "github_excalidraw_diagram_workflow",
            "github_mq_transform_workflow",
            "github_fuzzy_search_workflow",
        ],
    ),
    (
        "GitHub复刻服务｜代码与自动化",
        "将代码库上下文、Skill 安全审查、桌面动作预演和网页冒烟检查能力组织成受限 Workflow 集合。",
        [
            "github_codebase_pack_workflow",
            "github_skillspector_scan_workflow",
            "github_macos_action_plan_workflow",
            "github_vibium_browser_check_workflow",
        ],
    ),
)

CATEGORY_SPECS = (
    ("文档与知识处理", SERVICE_SPECS[0][2]),
    ("图表与内容生成", SERVICE_SPECS[1][2]),
    ("代码与自动化", SERVICE_SPECS[2][2]),
)


def _workflow_ids(account_id, tool_call_names: list[str]) -> list:
    rows = db.session.execute(
        select(Workflow).where(
            Workflow.account_id == account_id,
            Workflow.tool_call_name.in_(tool_call_names),
        )
    ).scalars().all()
    by_name = {row.tool_call_name: row for row in rows}
    missing = [name for name in tool_call_names if name not in by_name]
    if missing:
        raise RuntimeError(f"missing imported workflows: {missing}")
    return [by_name[name].id for name in tool_call_names]


def _ensure_service(account: Account, name: str, description: str, workflow_ids: list) -> ChatService:
    service = db.session.execute(
        select(ChatService).where(ChatService.account_id == account.id, ChatService.name == name)
    ).scalar_one_or_none()
    if service is None:
        service = ChatService(
            account_id=account.id,
            name=name,
            icon="https://example.com/github-verticals.png",
            description=description,
            status=ChatServiceStatus.DRAFT.value,
        )
        db.session.add(service)
        db.session.flush()
        config = ChatServiceConfigVersion(
            chat_service_id=service.id,
            version=0,
            config_type=ChatServiceConfigType.DRAFT.value,
            **{
                **DEFAULT_CHAT_SERVICE_CONFIG,
                "workflows": [{"id": str(workflow_id)} for workflow_id in workflow_ids],
            },
        )
        db.session.add(config)
        db.session.flush()
        service.draft_chat_service_config_id = config.id
    else:
        config = db.session.execute(
            select(ChatServiceConfigVersion).where(
                ChatServiceConfigVersion.chat_service_id == service.id,
                ChatServiceConfigVersion.config_type == ChatServiceConfigType.DRAFT.value,
            )
        ).scalar_one_or_none()
        if config is None:
            config = ChatServiceConfigVersion(
                chat_service_id=service.id,
                version=0,
                config_type=ChatServiceConfigType.DRAFT.value,
                **DEFAULT_CHAT_SERVICE_CONFIG,
            )
            db.session.add(config)
            db.session.flush()
            service.draft_chat_service_config_id = config.id
        config.workflows = [{"id": str(workflow_id)} for workflow_id in workflow_ids]
    return service


def main() -> dict:
    with app.app_context():
        account = db.session.execute(select(Account).where(Account.name == ACCOUNT_NAME)).scalar_one()
        all_workflow_names = [name for _, _, names in SERVICE_SPECS for name in names]
        all_workflow_ids = _workflow_ids(account.id, all_workflow_names)

        project = db.session.execute(
            select(WorkbenchProject).where(
                WorkbenchProject.owner_id == account.id,
                WorkbenchProject.name == PROJECT_NAME,
                WorkbenchProject.status == "active",
            )
        ).scalar_one_or_none()
        if project is None:
            project = WorkbenchProject(
                owner_type="account",
                owner_id=account.id,
                name=PROJECT_NAME,
                description="保留 20 个 GitHub 上游项目的窄化 Tool 复刻、Workflow 和三种对话式服务入口；用于后端 API 验收。",
                icon="icon-folder",
                color="#2563EB",
            )
            db.session.add(project)
            db.session.flush()

        service_rows = []
        for name, description, workflow_names in SERVICE_SPECS:
            workflow_ids = _workflow_ids(account.id, workflow_names)
            service = _ensure_service(account, name, description, workflow_ids)
            service_rows.append({"id": str(service.id), "name": service.name, "workflow_ids": [str(x) for x in workflow_ids]})

        references = [("workflow", workflow_id, "github-replica") for workflow_id in all_workflow_ids]
        references.extend(("chat_service", item["id"], "service-entry") for item in service_rows)
        for index, (asset_type, asset_id, role) in enumerate(references):
            existing = db.session.execute(
                select(WorkbenchProjectAsset).where(
                    WorkbenchProjectAsset.project_id == project.id,
                    WorkbenchProjectAsset.asset_type == asset_type,
                    WorkbenchProjectAsset.asset_id == asset_id,
                )
            ).scalar_one_or_none()
            if existing is None:
                db.session.add(WorkbenchProjectAsset(
                    project_id=project.id,
                    asset_type=asset_type,
                    asset_id=asset_id,
                    role=role,
                    sort_order=index,
                ))

        category_rows = []
        for category_name, workflow_names in CATEGORY_SPECS:
            category = db.session.execute(
                select(WorkbenchCategory).where(
                    WorkbenchCategory.owner_id == account.id,
                    WorkbenchCategory.asset_type == "workflow",
                    WorkbenchCategory.name == category_name,
                )
            ).scalar_one_or_none()
            if category is None:
                category = WorkbenchCategory(
                    owner_type="account",
                    owner_id=account.id,
                    asset_type="workflow",
                    name=category_name,
                    sort_order=len(category_rows),
                )
                db.session.add(category)
                db.session.flush()
            wanted_ids = _workflow_ids(account.id, workflow_names)
            existing_refs = db.session.execute(
                select(WorkbenchCategoryAsset).where(WorkbenchCategoryAsset.category_id == category.id)
            ).scalars().all()
            wanted_keys = {("workflow", workflow_id) for workflow_id in wanted_ids}
            for row in existing_refs:
                if (row.asset_type, row.asset_id) not in wanted_keys:
                    db.session.delete(row)
            existing_keys = {(row.asset_type, row.asset_id) for row in existing_refs if (row.asset_type, row.asset_id) in wanted_keys}
            for workflow_id in wanted_ids:
                if ("workflow", workflow_id) not in existing_keys:
                    db.session.add(WorkbenchCategoryAsset(
                        category_id=category.id,
                        asset_type="workflow",
                        asset_id=workflow_id,
                    ))
            category_rows.append({"id": str(category.id), "name": category.name, "asset_ids": [str(x) for x in wanted_ids]})

        db.session.commit()
        injector.get(ChatServiceMemoryService)
        result = {
            "account": ACCOUNT_NAME,
            "project": {"id": str(project.id), "name": project.name},
            "services": service_rows,
            "categories": category_rows,
            "workflow_count": len(all_workflow_ids),
            "project_asset_count": len(references),
        }
        out = Path("docs/tests/20260717-GitHub工具复刻项目创建结果.json")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return result


if __name__ == "__main__":
    main()

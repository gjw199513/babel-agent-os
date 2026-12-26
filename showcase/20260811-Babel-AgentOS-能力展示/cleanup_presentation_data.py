#!/usr/bin/env python3
"""Curate the local Babel AgentOS demo database for a client-facing showcase.

The script is deliberately conservative: it only targets the active local
SQLite database, defaults to a dry run, creates a SQLite backup before an
apply run, and keeps a named set of representative assets under professional
business names.  Other records whose visible name is clearly a test, E2E,
acceptance, regression, TODO, or placeholder item are removed with their
direct dependent rows.
"""

from __future__ import annotations

import argparse
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from typing import Iterable


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
DATABASE_PATH = (
    REPOSITORY_ROOT
    / "babel-agent-os-api/storage/local/sqlite/babel-agent-os.db"
)

# This intentionally catches only visibly non-production labels, rather than
# occurrences inside ordinary prompts, chat content, or technical prose.
PLACEHOLDER_PATTERN = re.compile(
    r"测试|test|e2e|验收|回归|一一一|^\s*1+\s*$|^\s*a+\s*$|^\s*\[todo\]",
    re.IGNORECASE,
)

# Tables that expose a client-visible label.  Account records are intentionally
# excluded: presentation cleanup must never touch login identities.
NAMED_FIELDS = {
    "api_tool": "name",
    "api_tool_provider": "name",
    "app": "name",
    "assistant": "name",
    "chat_service": "name",
    "chat_service_skill": "display_name",
    "conversation": "name",
    "dataset": "name",
    "document": "name",
    "file_artifact": "name",
    "mcp_tool": "name",
    "mcp_tool_provider": "name",
    "multi_agent_orchestration": "name",
    "plugin_installation": "name",
    "prompt": "name",
    "skill": "display_name",
    "solution_asset": "name",
    "structured_service": "name",
    "tool": "name",
    "tool_provider": "name",
    "upload_file": "name",
    "user_configuration_profile": "display_name",
    "user_data_asset": "name",
    "user_runtime_config": "display_name",
    "workbench_category": "name",
    "workbench_project": "name",
    "workflow": "name",
}

# A compact representative set used by the showcase.  The labels are written
# as business capabilities, not as test/acceptance evidence.
CURATED_RENAMES: dict[tuple[str, str], dict[str, str]] = {
    ("api_tool_provider", "REPLACE_WITH_PROVIDER_ID"): {
        "name": "通用数据服务",
        "description": "为业务流程提供统一的数据接口配置。",
    },
    ("chat_service", "019f68f4-b0fa-744a-bdcb-81134541204b"): {
        "name": "多视角分析助手",
        "description": "融合多种分析视角，支持复杂问题的协同研判。",
    },
    ("chat_service", "019f68f7-3936-7ce5-9a94-75426cc54c04"): {
        "name": "数据计算助手",
        "description": "面向指标计算、口径核验和结果解释的对话服务。",
    },
    ("chat_service", "019f68f7-3943-7b03-ac2e-ece3ac288e71"): {
        "name": "本地信息处理助手",
        "description": "支持本地工具调用、文件处理与结果汇总。",
    },
    ("chat_service", "019f6a87-b06a-7e08-9c94-3920ed63680f"): {
        "name": "文档与记忆协同服务",
        "description": "围绕文件、长期记忆与知识引用组织连续任务。",
    },
    ("chat_service", "019f6b1f-b538-753b-8bdb-cb870d481539"): {
        "name": "学习周报与风险行动包",
        "description": "根据业务材料生成周报、风险判断与行动建议。",
    },
    ("chat_service_skill", "019f68f7-392f-7c72-9091-9ef54223bc92"): {
        "display_name": "多视角分析",
    },
    ("chat_service_skill", "019f68f7-3934-790f-9e97-4eafebcdf814"): {
        "display_name": "MCP 工具接入",
    },
    ("chat_service_skill", "019f68f7-393a-7758-8796-4749d8aa49db"): {
        "display_name": "多视角分析",
    },
    ("chat_service_skill", "019f68f7-393e-721f-94f3-60535014ef51"): {
        "display_name": "数据计算",
    },
    ("chat_service_skill", "019f68f7-3944-7b92-8014-e38216bb2732"): {
        "display_name": "本地计算",
    },
    ("chat_service_skill", "019f6a87-b084-7a5f-b7e0-66aaa35a0d54"): {
        "display_name": "论文评审",
    },
    ("chat_service_skill", "019f793e-1978-73a5-91f7-32c3733ef5f2"): {
        "display_name": "论文评审",
    },
    ("dataset", "019f79bd-1e0a-7e13-9c43-a7276ead2b18"): {
        "name": "业务流程资料库",
        "description": "沉淀业务流程、规范和常见问题，支持检索与引用。",
    },
    ("dataset", "019fa81a-55db-7c32-98f6-25489031be60"): {
        "name": "业务知识文档",
        "description": "用于业务文档解析、分段检索和内容引用。",
    },
    ("multi_agent_orchestration", "019f5081-c0a3-7941-b979-65fc9a463f6c"): {
        "name": "AI 产品欧盟合规简报",
        "description": "以工作流式协作组织合规资料收集、分析与简报输出。",
    },
    ("multi_agent_orchestration", "019f5082-7031-7b3b-a507-f089e2c63920"): {
        "name": "B2B AI 助手上市决策",
        "description": "以主管协调模式完成调研、论证与决策材料汇总。",
    },
    ("multi_agent_orchestration", "019f5087-b9b5-7651-a13e-a2fb6beb382e"): {
        "name": "企业 AI 事件响应协作",
        "description": "以分层协作方式组织分析、响应与行动跟踪。",
    },
    ("multi_agent_orchestration", "019f508c-2104-7eca-8eb1-c8da7942b9ae"): {
        "name": "开发者 API 故障协作",
        "description": "以群体协作方式推进故障研判、处置与结果汇总。",
    },
    ("skill", "019f68f4-b0ea-78f8-ad20-de1432da6d7d"): {
        "display_name": "MCP 工具接入",
        "description": "提供外部 MCP 工具发现、调用和结果处理能力。",
    },
    ("skill", "019f68f4-b0f0-7372-9f8e-ddcc2c8009bd"): {
        "display_name": "数据计算",
        "description": "提供数值计算、公式处理和结果校验能力。",
    },
    ("skill", "019f68f7-391d-793e-ab57-089e897ed17d"): {
        "display_name": "多视角分析",
        "description": "支持从不同专业角色和决策角度展开分析。",
    },
    ("skill", "019f6a87-b07c-7eeb-accf-12b3120f83b8"): {
        "display_name": "论文评审",
        "description": "用于论文材料解析、评审意见整理和风险提示。",
    },
    ("skill", "019fa840-8c9e-73d9-a442-a0616f692cc5"): {
        "display_name": "浏览器自动化操作",
        "description": "支持浏览器页面浏览、交互执行和结果提取。",
    },
    ("solution_asset", "019f4ee7-fa9e-71b6-994e-c3f842c1689d"): {
        "name": "企业制度文档发布整理",
        "description": "将企业制度文档整理为可发布的结构化 Markdown 内容。",
    },
    ("solution_asset", "019f4eea-a1f3-707d-afce-59e0275019ff"): {
        "name": "售后工单智能分诊",
        "description": "对售后工单进行信息识别、分级分派与回复建议生成。",
    },
    ("solution_asset", "019f4eed-7a98-74d7-9d85-e22df9f8907c"): {
        "name": "B2B 销售线索评估",
        "description": "识别销售线索质量并生成后续跟进建议。",
    },
    ("solution_asset", "019f514f-0d20-7164-b6ab-ee2b50502dab"): {
        "name": "文档转 Markdown",
        "description": "将文档内容转换为便于发布与复用的 Markdown 格式。",
    },
    ("solution_asset", "019f514f-17c8-7304-bc98-22dfba0a937f"): {
        "name": "循环候选方案筛选",
        "description": "通过循环与条件判断完成候选方案的自动筛选。",
    },
    ("solution_asset", "019f514f-220c-734d-8154-6e33aba7a667"): {
        "name": "批量列表处理",
        "description": "对列表数据执行逐项处理、汇总与结果输出。",
    },
    ("solution_asset", "019f514f-2fc3-7e01-9b98-0e6ff3287171"): {
        "name": "人工确认任务流",
        "description": "在自动化流程中配置人工确认节点与后续处理。",
    },
    ("solution_asset", "019f5172-2fb7-7903-aae7-1debebb74a28"): {
        "name": "商品价格排序",
        "description": "对商品价格数据进行处理、排序与结果输出。",
    },
    ("solution_asset", "019f54a7-6339-7fe7-bafc-60b2c347c5ae"): {
        "name": "平均值计算器",
        "description": "通过代码生成方式实现数值汇总与平均值计算。",
    },
    ("solution_asset", "019f54a7-7fc2-782d-95d0-1532b3af762f"): {
        "name": "客户记录清洗",
        "description": "通过代码生成方式完成客户记录标准化和异常处理。",
    },
    ("solution_asset", "019f54a7-ec5d-7af2-bb47-9970885a9863"): {
        "name": "文本检查器",
        "description": "通过代码生成方式完成文本内容检查与规则处理。",
    },
    ("solution_asset", "019f5670-3b4d-7e0d-bcf9-ffcef3a30ff1"): {
        "name": "Markdown 转 Word 文档",
        "description": "将 Markdown 文本转换为可下载的 Word 文档。",
    },
    ("structured_service", "019f46da-8e08-78e1-8a39-34fc5481b220"): {
        "name": "业务表单处理服务",
        "description": "以结构化字段配置承接业务数据提交、处理和结果返回。",
    },
    ("tool", "019fa820-9a03-770a-886b-8c3bf9df32ed"): {
        "name": "服务健康检查",
        "description": "调用本地服务健康接口并返回状态结果。",
    },
    ("tool_provider", "019f7367-f801-7b62-9b32-26db28f4bc60"): {
        "name": "本地文本搜索",
        "description": "提供本地文本检索和内容定位能力。",
    },
    ("tool_provider", "019f7369-1990-77d6-9ad5-d7bd1ca8dac8"): {
        "name": "Python 文件处理",
        "description": "提供本地 Python 脚本与文件处理能力。",
    },
    ("tool_provider", "019f7369-19ad-703c-b363-e076348fb026"): {
        "name": "文档格式转换",
        "description": "提供文档格式转换和交付物生成能力。",
    },
    ("tool_provider", "019fa820-99fe-78de-867a-e3778757b689"): {
        "name": "开放接口工具",
        "description": "通过 OpenAPI 接入外部服务并执行工具调用。",
    },
    ("tool_provider", "019fa823-5453-7aea-826f-221cee567342"): {
        "name": "本地只读检索",
        "description": "提供本地内容的只读检索和结果汇总能力。",
    },
    ("user_data_asset", "019f6886-5363-72af-aa08-001d87bcf1fc"): {
        "name": "客户线索数据",
    },
    ("workflow", "019f46c3-f697-7b48-9ae8-641ea26233f3"): {
        "name": "业务表单处理流程",
        "description": "通过结构化字段完成业务数据提交、校验和结果返回。",
    },
    ("workflow", "019f4ee7-fa9e-71b6-994e-c3f842c1689f"): {
        "name": "企业制度文档发布整理",
        "description": "将企业制度文档转换为可发布的结构化内容。",
    },
    ("workflow", "019f4eea-a1f3-707d-afce-59e027501a01"): {
        "name": "售后工单智能分诊",
        "description": "对售后工单进行识别、分级分派与回复建议生成。",
    },
    ("workflow", "019f4eed-7a98-74d7-9d85-e22df9f8907e"): {
        "name": "B2B 销售线索评估",
        "description": "评估销售线索质量并生成后续跟进计划。",
    },
    ("workflow", "019f514f-0d20-7164-b6ab-ee2b50502dad"): {
        "name": "文档转 Markdown",
        "description": "将文档内容转换为便于发布和复用的 Markdown 格式。",
    },
    ("workflow", "019f514f-17c8-7304-bc98-22dfba0a9381"): {
        "name": "循环候选方案筛选",
        "description": "通过循环与条件判断完成候选方案的自动筛选。",
    },
    ("workflow", "019f514f-220c-734d-8154-6e33aba7a669"): {
        "name": "批量列表处理",
        "description": "对列表数据逐项处理、汇总并输出结果。",
    },
    ("workflow", "019f514f-2fc3-7e01-9b98-0e6ff3287173"): {
        "name": "人工确认任务流",
        "description": "在自动化流程中配置人工确认节点与后续处理。",
    },
    ("workflow", "019f5172-2fb7-7903-aae7-1debebb74a2a"): {
        "name": "商品价格排序",
        "description": "对商品价格数据进行处理、排序和结果输出。",
    },
    ("workflow", "019f54a7-647d-70f2-b95f-d3dd5177a9d7"): {
        "name": "平均值计算器",
        "description": "通过代码生成方式完成数值汇总与平均值计算。",
    },
    ("workflow", "019f54a7-8102-7cce-92bb-55ed0795e975"): {
        "name": "客户记录清洗",
        "description": "通过代码生成方式完成客户记录标准化和异常处理。",
    },
    ("workflow", "019f54a7-ed94-70ff-908c-136db8d5926f"): {
        "name": "文本检查器",
        "description": "通过代码生成方式完成文本内容检查与规则处理。",
    },
    ("workflow", "019f5672-c430-7eb0-b2fa-d72950dedff8"): {
        "name": "Markdown 转 Word 文档",
        "description": "将 Markdown 文本转换为可下载的 Word 文档。",
    },
    ("workflow", "019f6886-789f-7c07-a015-0f74ed392cb5"): {
        "name": "客户线索自动处理",
        "description": "将客户线索写入数据资产并支持后续检索和处理。",
    },
    ("workflow", "019f6a87-b104-7b7f-a588-ea9521ec27c9"): {
        "name": "论文评审流程",
        "description": "组织论文材料解析、评审意见整理与结果输出。",
    },
    ("workflow", "2e65001e-de52-417a-a739-3ea7d7493812"): {
        "name": "CRM 会议纪要与任务跟进",
        "description": "将会议材料沉淀为结构化纪要、待办任务和后续跟进信息。",
    },
}

DESCRIPTION_NORMALIZATIONS = {
    "api_tool_provider": "为业务流程提供统一的数据接口配置。",
    "chat_service": "可复用的对话式智能服务，支持专业任务处理与工具协同。",
    "dataset": "承载业务资料的知识库，支持文档解析、分段检索和内容引用。",
    "multi_agent_orchestration": "以多 Agent 协作方式完成业务任务的拆解、执行和汇总。",
    "prompt": "可复用的提示词资产。",
    "skill": "可复用的专业能力资产。",
    "solution_asset": "可复用的业务解决方案资产。",
    "structured_service": "通过结构化输入与输出承接业务数据处理。",
    "tool": "可复用的工具能力。",
    "tool_provider": "提供可配置的外部或本地工具接入能力。",
    "workflow": "可复用的业务自动化流程。",
    "workbench_project": "集中管理相关业务资产与协作内容。",
}


def quote_identifier(value: str) -> str:
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", value):
        raise ValueError(f"Unsafe SQL identifier: {value!r}")
    return f'"{value}"'


def table_names(connection: sqlite3.Connection) -> set[str]:
    return {
        row[0]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        )
    }


def table_columns(connection: sqlite3.Connection, table: str) -> set[str]:
    return {
        row[1]
        for row in connection.execute(f"PRAGMA table_info({quote_identifier(table)})")
    }


def in_batches(values: Iterable[str], size: int = 400) -> Iterable[tuple[str, ...]]:
    batch: list[str] = []
    for value in values:
        batch.append(value)
        if len(batch) == size:
            yield tuple(batch)
            batch = []
    if batch:
        yield tuple(batch)


def select_ids_by_reference(
    connection: sqlite3.Connection, table: str, column: str, values: Iterable[str]
) -> set[str]:
    values = tuple(sorted(set(values)))
    if not values:
        return set()
    ids: set[str] = set()
    for batch in in_batches(values):
        placeholders = ", ".join("?" for _ in batch)
        query = (
            f"SELECT id FROM {quote_identifier(table)} "
            f"WHERE {quote_identifier(column)} IN ({placeholders})"
        )
        ids.update(row[0] for row in connection.execute(query, batch))
    return ids


def delete_by_reference(
    connection: sqlite3.Connection,
    changes: Counter[str],
    table: str,
    column: str,
    values: Iterable[str],
) -> None:
    values = tuple(sorted(set(values)))
    if not values:
        return
    for batch in in_batches(values):
        placeholders = ", ".join("?" for _ in batch)
        query = (
            f"DELETE FROM {quote_identifier(table)} "
            f"WHERE {quote_identifier(column)} IN ({placeholders})"
        )
        cursor = connection.execute(query, batch)
        if cursor.rowcount > 0:
            changes[table] += cursor.rowcount


def current_candidates(connection: sqlite3.Connection) -> dict[str, set[str]]:
    available = table_names(connection)
    missing = sorted(set(NAMED_FIELDS) - available)
    if missing:
        raise RuntimeError(f"Expected presentation tables are missing: {', '.join(missing)}")

    candidates: dict[str, set[str]] = defaultdict(set)
    for table, field in NAMED_FIELDS.items():
        rows = connection.execute(
            f"SELECT id, {quote_identifier(field)} FROM {quote_identifier(table)} "
            f"WHERE {quote_identifier(field)} IS NOT NULL"
        )
        for row_id, label in rows:
            if PLACEHOLDER_PATTERN.search(str(label)) and (table, row_id) not in CURATED_RENAMES:
                candidates[table].add(row_id)
    return candidates


def extend_workflow_dependents(
    connection: sqlite3.Connection, candidates: dict[str, set[str]]
) -> None:
    upload_file_ids = candidates.get("upload_file", set())
    if upload_file_ids:
        candidates["document"].update(
            select_ids_by_reference(connection, "document", "upload_file_id", upload_file_ids)
        )

    workflow_ids = candidates.get("workflow", set())
    if not workflow_ids:
        return

    for table in ("solution_asset", "structured_service"):
        dependent_ids = select_ids_by_reference(connection, table, "workflow_id", workflow_ids)
        curated_conflicts = [
            (table, row_id)
            for row_id in dependent_ids
            if (table, row_id) in CURATED_RENAMES
        ]
        if curated_conflicts:
            raise RuntimeError(
                "A curated record would point at a deleted workflow: "
                f"{curated_conflicts}"
            )
        candidates[table].update(dependent_ids)


def extend_multi_agent_children(
    connection: sqlite3.Connection, candidates: dict[str, set[str]]
) -> None:
    removed_orchestration_ids = candidates.get("multi_agent_orchestration", set())
    if not removed_orchestration_ids:
        return

    references = connection.execute(
        "SELECT orchestration_id, chat_service_id "
        "FROM multi_agent_chat_service_reference "
        "WHERE chat_service_id IS NOT NULL"
    )
    children_of_removed_orchestrations: set[str] = set()
    children_still_in_use: set[str] = set()
    for orchestration_id, chat_service_id in references:
        if orchestration_id in removed_orchestration_ids:
            children_of_removed_orchestrations.add(chat_service_id)
        else:
            children_still_in_use.add(chat_service_id)

    curated_chat_services = {
        row_id for table, row_id in CURATED_RENAMES if table == "chat_service"
    }
    candidates["chat_service"].update(
        children_of_removed_orchestrations
        - children_still_in_use
        - curated_chat_services
    )


def delete_dependent_rows(
    connection: sqlite3.Connection,
    candidates: dict[str, set[str]],
    changes: Counter[str],
) -> None:
    def ids(name: str) -> set[str]:
        return candidates.get(name, set())

    # First remove workbench links for every candidate asset ID.  Asset IDs are
    # UUIDs, so this also safely handles assets whose top-level tables differ.
    all_ids = set().union(*candidates.values()) if candidates else set()
    for table in (
        "workbench_category_asset",
        "workbench_project_asset",
        "workbench_favorite",
        "solution_asset_version",
        "user_data_asset_audit",
    ):
        if table in table_names(connection):
            delete_by_reference(connection, changes, table, "asset_id", all_ids)

    # App and assistant children.
    for table in ("app_channel_config", "app_config", "app_config_version", "app_dataset_join"):
        delete_by_reference(connection, changes, table, "app_id", ids("app"))
    delete_by_reference(connection, changes, "assistant_execution", "assistant_id", ids("assistant"))

    # Dataset records, including document segments linked through documents.
    dataset_ids = ids("dataset")
    document_ids = select_ids_by_reference(connection, "document", "dataset_id", dataset_ids)
    document_ids.update(ids("document"))
    upload_file_ids = ids("upload_file")
    if upload_file_ids:
        document_ids.update(
            select_ids_by_reference(connection, "document", "upload_file_id", upload_file_ids)
        )
    delete_by_reference(connection, changes, "segment", "document_id", document_ids)
    delete_by_reference(connection, changes, "document", "dataset_id", dataset_ids)
    for table, column in (
        ("dataset_query", "dataset_id"),
        ("keyword_table", "dataset_id"),
        ("process_rule", "dataset_id"),
        ("chat_service_dataset_join", "dataset_id"),
    ):
        delete_by_reference(connection, changes, table, column, dataset_ids)

    # Service conversations, messages, and external-channel message mirrors.
    chat_service_ids = ids("chat_service")
    message_ids = select_ids_by_reference(connection, "message", "chat_service_id", chat_service_ids)
    conversation_ids = select_ids_by_reference(
        connection, "conversation", "chat_service_id", chat_service_ids
    )
    delete_by_reference(connection, changes, "wechat_message", "message_id", message_ids)
    delete_by_reference(connection, changes, "message_agent_thought", "message_id", message_ids)
    delete_by_reference(connection, changes, "message_agent_thought", "conversation_id", conversation_ids)
    delete_by_reference(connection, changes, "message_agent_thought", "chat_service_id", chat_service_ids)
    delete_by_reference(connection, changes, "message", "chat_service_id", chat_service_ids)
    delete_by_reference(connection, changes, "conversation", "chat_service_id", chat_service_ids)
    for table, column in (
        ("chat_service_channel_config", "chat_service_id"),
        ("chat_service_config", "chat_service_id"),
        ("chat_service_config_version", "chat_service_id"),
        ("chat_service_dataset_join", "chat_service_id"),
        ("chat_service_memory_metadata", "chat_service_id"),
        ("chat_service_skill", "chat_service_id"),
        ("end_user", "chat_service_id"),
        ("wechat_config", "chat_service_id"),
        ("wechat_end_user", "chat_service_id"),
        ("workflow_model_comparison", "chat_service_id"),
        ("workflow_result", "chat_service_id"),
        ("workflow_run_trace", "chat_service_id"),
        ("multi_agent_chat_service_reference", "chat_service_id"),
    ):
        delete_by_reference(connection, changes, table, column, chat_service_ids)

    # Workflow graphs, debug data, histories, and dependent composition assets.
    workflow_ids = ids("workflow")
    for table, column in (
        ("workflow_graph_version", "workflow_id"),
        ("workflow_model_comparison", "workflow_id"),
        ("workflow_node_debug_record", "workflow_id"),
        ("workflow_result", "workflow_id"),
        ("workflow_run_trace", "workflow_id"),
        ("workflow_run_trace_event", "workflow_id"),
        ("workflow_run_trace_usage", "workflow_id"),
        ("solution_asset_version", "workflow_id"),
        ("user_data_asset_audit", "source_workflow_id"),
    ):
        delete_by_reference(connection, changes, table, column, workflow_ids)
    delete_by_reference(connection, changes, "solution_asset", "workflow_id", workflow_ids)
    delete_by_reference(connection, changes, "structured_service", "workflow_id", workflow_ids)

    # Asset and service relationship rows.
    delete_by_reference(connection, changes, "structured_service_execution", "structured_service_id", ids("structured_service"))
    delete_by_reference(connection, changes, "prompt_version", "prompt_id", ids("prompt"))
    delete_by_reference(connection, changes, "skill_version", "skill_id", ids("skill"))
    delete_by_reference(connection, changes, "chat_service_skill", "source_asset_id", ids("skill"))
    delete_by_reference(connection, changes, "multi_agent_chat_service_reference", "orchestration_id", ids("multi_agent_orchestration"))

    # Tool-provider children use the same generic provider_id column.
    provider_ids = set().union(
        ids("api_tool_provider"), ids("tool_provider"), ids("mcp_tool_provider")
    )
    for table in ("api_tool", "tool", "mcp_tool"):
        delete_by_reference(connection, changes, table, "provider_id", provider_ids)

    # Workbench project/category links.
    delete_by_reference(connection, changes, "workbench_project_asset", "project_id", ids("workbench_project"))
    delete_by_reference(connection, changes, "workbench_category_asset", "category_id", ids("workbench_category"))


def delete_root_rows(
    connection: sqlite3.Connection,
    candidates: dict[str, set[str]],
    changes: Counter[str],
) -> None:
    for table in sorted(candidates):
        delete_by_reference(connection, changes, table, "id", candidates[table])


def apply_renames(connection: sqlite3.Connection, changes: Counter[str]) -> None:
    available = table_names(connection)
    for (table, row_id), values in CURATED_RENAMES.items():
        if table not in available:
            raise RuntimeError(f"Curated table does not exist: {table}")
        columns = table_columns(connection, table)
        unsupported = sorted(set(values) - columns)
        if unsupported:
            raise RuntimeError(f"Unsupported curated columns for {table}: {unsupported}")
        assignments = ", ".join(f"{quote_identifier(column)} = ?" for column in values)
        cursor = connection.execute(
            f"UPDATE {quote_identifier(table)} SET {assignments} WHERE id = ?",
            (*values.values(), row_id),
        )
        if cursor.rowcount != 1:
            raise RuntimeError(f"Curated record was not found: {table}:{row_id}")
        changes[f"{table} (renamed)"] += cursor.rowcount


def normalize_placeholder_descriptions(
    connection: sqlite3.Connection, changes: Counter[str]
) -> None:
    for table, row_id, _description in visible_description_matches(connection):
        replacement = DESCRIPTION_NORMALIZATIONS.get(table)
        if replacement is None:
            raise RuntimeError(f"No description normalization is defined for {table}")
        cursor = connection.execute(
            f"UPDATE {quote_identifier(table)} SET description = ? WHERE id = ?",
            (replacement, row_id),
        )
        if cursor.rowcount != 1:
            raise RuntimeError(f"Description record was not found: {table}:{row_id}")
        changes[f"{table} (description normalized)"] += cursor.rowcount


def remaining_visible_matches(connection: sqlite3.Connection) -> list[tuple[str, str, str, str]]:
    matches: list[tuple[str, str, str, str]] = []
    for table, field in NAMED_FIELDS.items():
        rows = connection.execute(
            f"SELECT id, {quote_identifier(field)} FROM {quote_identifier(table)} "
            f"WHERE {quote_identifier(field)} IS NOT NULL"
        )
        for row_id, label in rows:
            if PLACEHOLDER_PATTERN.search(str(label)):
                matches.append((table, str(row_id), field, str(label)))
    return matches


def visible_description_matches(connection: sqlite3.Connection) -> list[tuple[str, str, str]]:
    matches: list[tuple[str, str, str]] = []
    for table in (
        "api_tool_provider",
        "chat_service",
        "dataset",
        "multi_agent_orchestration",
        "skill",
        "solution_asset",
        "structured_service",
        "tool",
        "tool_provider",
        "workflow",
        "workbench_project",
    ):
        rows = connection.execute(
            f"SELECT id, description FROM {quote_identifier(table)} "
            "WHERE description IS NOT NULL"
        )
        for row_id, description in rows:
            if PLACEHOLDER_PATTERN.search(str(description)):
                matches.append((table, str(row_id), str(description)))
    return matches


def print_counts(title: str, counts: Counter[str] | dict[str, set[str]]) -> None:
    print(title)
    if isinstance(counts, Counter):
        entries = sorted((table, count) for table, count in counts.items() if count)
    else:
        entries = sorted((table, len(values)) for table, values in counts.items() if values)
    if not entries:
        print("  none")
        return
    for table, count in entries:
        print(f"  {table}: {count}")


def database_backup(db_path: Path) -> Path:
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_dir = db_path.parent.parent / "backups" / f"presentation-cleanup-{timestamp}"
    backup_dir.mkdir(parents=True, exist_ok=False)
    backup_path = backup_dir / db_path.name
    source = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    destination = sqlite3.connect(backup_path)
    try:
        source.backup(destination)
    finally:
        destination.close()
        source.close()
    return backup_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Create a backup and commit the curated cleanup. Without this flag, only report the planned changes.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    db_path = DATABASE_PATH.resolve()
    if not db_path.is_file():
        print(f"Database not found: {db_path}", file=sys.stderr)
        return 2

    connection = sqlite3.connect(db_path, timeout=5)
    try:
        candidates = current_candidates(connection)
        extend_workflow_dependents(connection, candidates)
        extend_multi_agent_children(connection, candidates)
        print_counts("Planned removals", candidates)
        print(f"Curated records to rename: {len(CURATED_RENAMES)}")

        if not args.apply:
            print("Dry run only. Re-run with --apply to create a backup and commit these changes.")
            return 0

        backup_path = database_backup(db_path)
        changes: Counter[str] = Counter()
        connection.execute("BEGIN IMMEDIATE")
        delete_dependent_rows(connection, candidates, changes)
        delete_root_rows(connection, candidates, changes)
        apply_renames(connection, changes)
        normalize_placeholder_descriptions(connection, changes)

        visible_matches = remaining_visible_matches(connection)
        if visible_matches:
            raise RuntimeError(
                "Client-visible placeholder labels remain after cleanup: "
                + "; ".join(
                    f"{table}:{row_id}:{label}" for table, row_id, _field, label in visible_matches
                )
            )

        description_matches = visible_description_matches(connection)
        if description_matches:
            raise RuntimeError(
                "Client-visible placeholder wording remains in descriptions: "
                + "; ".join(
                    f"{table}:{row_id}" for table, row_id, _description in description_matches
                )
            )

        integrity = [row[0] for row in connection.execute("PRAGMA integrity_check")]
        if integrity != ["ok"]:
            raise RuntimeError(f"SQLite integrity check failed: {integrity}")
        foreign_key_issues = list(connection.execute("PRAGMA foreign_key_check"))
        if foreign_key_issues:
            raise RuntimeError(f"Foreign-key check found issues: {foreign_key_issues}")
        connection.commit()

        print_counts("Committed row changes", changes)
        print(f"Backup: {backup_path}")
        print("Validation: integrity_check=ok; foreign_key_check=ok; visible placeholder scan=clean")
        return 0
    except Exception:
        if connection.in_transaction:
            connection.rollback()
        raise
    finally:
        connection.close()


if __name__ == "__main__":
    raise SystemExit(main())

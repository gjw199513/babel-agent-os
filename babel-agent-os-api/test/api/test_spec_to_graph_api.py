#!/usr/bin/env python
# -*- coding: utf-8 -*-
from copy import deepcopy
from datetime import datetime, timedelta
from io import BytesIO
import json
from typing import Any, cast
from uuid import uuid4

import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.runnables import RunnableLambda
from PIL import Image
from docx import Document

import internal.service.spec_to_graph_service as spec_to_graph_service_module
from internal.core.agentos import SpecToGraphSupervisor
from internal.model import (
    ApiTool,
    SolutionAsset,
    SolutionAssetVersion,
    SpecToGraphTask,
    SystemConfigurationValue,
    UserRuntimeConfig,
    Workflow,
    WorkflowGraphVersion,
)
from internal.service import LanguageModelService
from pkg.response import HttpCode


def _execution_conversation(**answers):
    labels = {
        "heading_mapping": "标题映射",
        "conversion_library": "转换实现",
        "header_footer_policy": "页眉页脚规则",
        "image_output_dir": "图片保存位置",
        "output_delivery": "输出交付方式",
        "external_tool_binding": "外部工具绑定",
        "dataset_binding": "知识库绑定",
    }
    return [
        {
            "stage": "execution_detail_interview",
            "field": field,
            "label": labels[field],
            "question": labels[field],
            "answer": answer,
            "status": "answered",
        }
        for field, answer in answers.items()
    ]


def _word_execution_conversation():
    return _execution_conversation(
        heading_mapping="Word 标题 1-6 对应 Markdown # 到 ######。",
        conversion_library="使用已安装的 python-docx。",
        header_footer_policy="删除全部 Word 页眉页脚区域，正文保持不变。",
        image_output_dir="保存到输出 Markdown 同级 images/ 目录并使用相对路径。",
        output_delivery="返回 Markdown 文本、.md 文件和图片清单。",
    )


def _bound_execution_conversation():
    return _execution_conversation(
        external_tool_binding=(
            '{"type":"api_tool","provider_id":"11111111-1111-1111-1111-111111111111",'
            '"tool_id":"order_query","params":{}}'
        ),
        dataset_binding="dataset_id: 22222222-2222-2222-2222-222222222222",
    )


@pytest.fixture(autouse=True)
def run_spec_to_graph_subagents_without_remote_model(monkeypatch):
    """Keep API coverage deterministic while still building the real DeepAgent graph."""

    def invoke_stages(supervisor, _agent, _prompt):
        supervisor._invoke_stages_directly()

    monkeypatch.setattr(SpecToGraphSupervisor, "_invoke_agent", invoke_stages)


def test_spec_to_graph_preflight_requires_hard_gates(client):
    resp = client.post(
        "/agentos/spec-to-graph/preflight",
        json={
            "source_text": "帮我做一个东西",
        },
    )
    assert resp.status_code == 200
    assert resp.json["code"] == HttpCode.SUCCESS
    data = resp.json["data"]
    assert data["can_generate"] is False
    assert "input_source" in data["missing_fields"]
    assert "expected_output" in data["missing_fields"]
    assert "key_steps" in data["missing_fields"]
    assert data["conversation_turn"]["stage"] == "interview_loop"
    assert all(item["options"] for item in data["questions"])
    assert "核心信息" in data["missing_summary"]
    assert "\n" not in data["missing_summary"]
    assert len(data["questions"]) <= 5


def test_sop_import_session_persists_chat_memory(client):
    source_text = """
目标：把 Word 文档转换成 Markdown。
输入：用户上传的 Word 文档。
输出：保留正文和图片引用的 Markdown 文件。
步骤：
1. 读取 Word 正文和图片。
2. 删除页眉页脚。
3. 转换并输出 Markdown。
"""
    created = client.post(
        "/agentos/sop-import/sessions",
        json={"source_text": source_text, "input_type": "sop"},
    )
    assert created.status_code == 200
    data = created.json["data"]
    assert data["session_id"]
    assert data["request"]["entrypoint"] == "sop_import"
    assert data["status"] == "chatting"
    assert data["next_question"]["field"] == "heading_mapping"
    assert "我已理解" in data["assistant_message"]

    replied = client.post(
        f"/agentos/sop-import/sessions/{data['session_id']}/chat",
        json={"message": "Word 标题 1 到 6 分别对应 Markdown 的 # 到 ######。"},
    )
    assert replied.status_code == 200
    reply_data = replied.json["data"]
    assert reply_data["memory"]["answered_count"] == 1
    assert reply_data["request"]["conversation"][0]["field"] == "heading_mapping"

    restored = client.get(f"/agentos/sop-import/sessions/{data['session_id']}")
    assert restored.status_code == 200
    assert restored.json["data"]["memory"]["answered_count"] == 1
    assert restored.json["data"]["request"]["entrypoint"] == "sop_import"


def test_sop_import_with_model_uses_autonomous_interview_subagent(
    db, test_account, client, monkeypatch
):
    runtime_config = UserRuntimeConfig(
        account_id=test_account.id,
        config_type="chat_model",
        display_name="SOP Interview Model",
        url="http://localhost:11434",
        api_key="",
        model_name="interview-model",
        extra={"provider_style": "ollama"},
    )
    db.session.add(runtime_config)
    db.session.flush()
    monkeypatch.setattr(
        LanguageModelService,
        "load_language_model",
        lambda _service, _config: FakeMessagesListChatModel(responses=[]),
    )
    plan = spec_to_graph_service_module.AutonomousInterviewPlan(
        goal="把客户反馈整理成处理建议",
        input_source="用户提交的客户反馈文本",
        expected_output="",
        key_steps=["提取问题", "生成建议"],
        questions=[
            spec_to_graph_service_module.InterviewQuestionSpec(
                field="expected_output",
                question="建议需要包含哪些字段，是否要标记人工确认？",
                rationale="下游节点需要稳定的输出契约",
            )
        ],
    )
    monkeypatch.setattr(
        spec_to_graph_service_module,
        "run_autonomous_subagent",
        lambda **_kwargs: (
            plan,
            {
                "runtime": "deepagents.create_deep_agent",
                "supervisor": "InterviewSubAgentSupervisor",
                "subagent": "InterviewSubAgent",
                "status": "completed",
            },
        ),
    )

    response = client.post(
        "/agentos/sop-import/sessions",
        json={
            "source_text": "我有一批客户反馈，想自动整理并给出处理建议。",
            "input_type": "sop",
            "model_config": {"runtime_config_id": str(runtime_config.id)},
        },
    )
    assert response.status_code == 200
    data = response.json["data"]
    assert data["request"]["preflight_mode"] == "deepagent_interview"
    assert data["preflight"]["interview_runtime"]["subagent"] == "InterviewSubAgent"
    assert data["next_question"]["question"] == "建议需要包含哪些字段，是否要标记人工确认？"


def test_word_preflight_blocks_graph_until_at_most_five_details_are_answered(client):
    source_text = """
目标：把 Word 文档转换成 Markdown。
输入：用户上传的 Word 文档。
输出：保留正文和图片引用的 Markdown 文件。
步骤：
1. 读取 Word 正文和图片。
2. 删除页眉页脚。
3. 转换并输出 Markdown。
"""
    preflight = client.post(
        "/agentos/spec-to-graph/preflight", json={"source_text": source_text}
    ).json["data"]
    assert preflight["core_complete"] is True
    assert preflight["details_complete"] is False
    assert preflight["can_generate_graph"] is False
    assert 1 <= len(preflight["questions"]) <= 5
    assert {item["field"] for item in preflight["questions"]} == {
        "heading_mapping",
        "conversion_library",
        "header_footer_policy",
        "image_output_dir",
        "output_delivery",
    }

    ready = client.post(
        "/agentos/spec-to-graph/preflight",
        json={
            "source_text": source_text,
            "conversation": _word_execution_conversation(),
        },
    ).json["data"]
    assert ready["can_generate_graph"] is True
    assert ready["questions"] == []


def test_ui_preflight_uses_selected_model_instead_of_rule_only_path(
    db,
    test_account,
    client,
    monkeypatch,
):
    runtime_config_model = cast(Any, UserRuntimeConfig)
    runtime_config = runtime_config_model(
        account_id=test_account.id,
        config_type="chat_model",
        display_name="Requirement Model",
        url="http://localhost:11434",
        api_key="",
        model_name="gemma-test",
        extra={"provider_style": "ollama"},
    )
    db.session.add(runtime_config)
    db.session.flush()
    model = FakeMessagesListChatModel(responses=[])
    calls = {"count": 0}

    def structured_output(_model, _schema):
        def invoke(_input):
            calls["count"] += 1
            return {
                "goal": "把 Word 文件转换成 Markdown",
                "input_source": "用户上传的 Word 文件",
                "expected_output": "仅包含正式正文并保留图片的 Markdown 文件",
                "key_steps": [
                    "解析 Word 正文和图片",
                    "删除页眉页脚",
                    "输出 Markdown 和图片",
                ],
            }

        return RunnableLambda(invoke)

    monkeypatch.setattr(BaseChatModel, "with_structured_output", structured_output)
    monkeypatch.setattr(
        LanguageModelService, "load_language_model", lambda _service, _config: model
    )

    resp = client.post(
        "/agentos/spec-to-graph/preflight",
        json={
            "source_text": (
                "把我的 Word 文件改成 MD 文件，去掉页眉页脚，只输出正式内容，图片需要保留。"
            ),
            "model_config": {"runtime_config_id": str(runtime_config.id)},
            "preflight_mode": "model",
        },
    )

    assert resp.status_code == 200
    data = resp.json["data"]
    assert calls["count"] == 1
    assert data["recognized"]["key_steps"] == [
        "解析 Word 正文和图片",
        "删除页眉页脚",
        "输出 Markdown 和图片",
    ]
    assert data["requirement_runtime"] | {"duration_ms": 0} == {
        "mode": "model",
        "subagent": "RequirementSubAgent",
        "runtime": "langchain.structured_output",
        "runtime_config_id": str(runtime_config.id),
        "display_name": "Requirement Model",
        "model": "gemma-test",
        "duration_ms": 0,
    }
    assert data["requirement_runtime"]["duration_ms"] >= 1
    assert data["request_fingerprint"]

    reused = client.post(
        "/agentos/spec-to-graph/preflight",
        json={
            "source_text": (
                "把我的 Word 文件改成 MD 文件，去掉页眉页脚，只输出正式内容，图片需要保留。"
            ),
            "model_config": {"runtime_config_id": str(runtime_config.id)},
            "preflight_mode": "model",
            "preflight_snapshot": data,
        },
    )
    assert reused.status_code == 200
    assert calls["count"] == 1

    changed = client.post(
        "/agentos/spec-to-graph/preflight",
        json={
            "source_text": "把另一份 Word 文件转换成 MD，并额外输出图片清单。",
            "model_config": {"runtime_config_id": str(runtime_config.id)},
            "preflight_mode": "model",
            "preflight_snapshot": data,
        },
    )
    assert changed.status_code == 200
    assert calls["count"] == 2


def test_preflight_auto_binds_one_matching_account_tool(db, test_account, client):
    tool = ApiTool(
        account_id=test_account.id,
        provider_id=uuid4(),
        name="订单查询",
        description="查询订单状态",
        url="https://example.com/orders",
        method="get",
        parameters=[],
    )
    db.session.add(tool)
    db.session.flush()
    source_text = """
目标：核对客户订单并生成处理建议。
输入：用户提交的订单号。
输出：订单状态和处理建议。
步骤：
1. 提取订单号。
2. 调用订单查询工具核对订单状态。
3. 生成处理建议。
"""
    preflight = client.post(
        "/agentos/spec-to-graph/preflight", json={"source_text": source_text}
    ).json["data"]
    assert preflight["can_generate_graph"] is True
    binding = preflight["resolved_execution_details"]["external_tool_binding"]
    assert "订单查询" in binding
    assert str(tool.provider_id) in binding


def test_spec_to_graph_durable_preview_task_survives_request_boundary(
    app,
    db,
    test_account,
    client,
):
    previous_provider = app.config.get("BABEL_AGENT_OS_TASK_PROVIDER")
    app.config["BABEL_AGENT_OS_TASK_PROVIDER"] = "local"
    runtime_config_model = cast(Any, UserRuntimeConfig)
    runtime_config = runtime_config_model(
        account_id=test_account.id,
        config_type="chat_model",
        display_name="Durable Preview Model",
        url="https://api.example.com/v1",
        api_key="sk-pytest-durable-preview",
        model_name="gemma-4",
        extra={"provider_style": "openai"},
    )
    db.session.add(runtime_config)
    db.session.flush()
    source_text = """
目标：把 Word 文档转换成 Markdown。
输入：用户上传的 Word 文档。
输出：保留正文和图片引用的 Markdown 文件。
步骤：
1. 读取 Word 正文和图片。
2. 删除页眉页脚。
3. 转换并输出 Markdown。
"""
    try:
        created = client.post(
            "/agentos/spec-to-graph/preview-tasks",
            json={
                "source_text": source_text,
                "input_type": "sop",
                "model_config": {"runtime_config_id": str(runtime_config.id)},
                "conversation": _word_execution_conversation(),
            },
        )
        assert created.json["code"] == HttpCode.SUCCESS
        task = created.json["data"]
        assert task["status"] == "completed"
        assert task["progress"]["completed_count"] == 5
        assert task["result"]["can_generate"] is True
        assert task["request"]["source_text"].strip() == source_text.strip()

        restored = client.get(f"/agentos/spec-to-graph/preview-tasks/{task['task_id']}")
        assert restored.json["code"] == HttpCode.SUCCESS
        assert restored.json["data"]["result"]["mermaid"] == task["result"]["mermaid"]

        revised = client.post(
            f"/agentos/spec-to-graph/preview-tasks/{task['task_id']}/revise",
            json={"instruction": "第1步和第2步并行"},
        )
        assert revised.json["code"] == HttpCode.SUCCESS
        revised_task = revised.json["data"]
        assert "n_start --> n_1" in revised_task["result"]["mermaid"]
        assert "n_start --> n_2" in revised_task["result"]["mermaid"]
        assert any(
            node["node_id"].startswith("n_join_")
            for node in revised_task["result"]["node_summaries"]
        )
        assert revised_task["result"]["validation_report"]["passed"] is True

        interrupted_task = (
            db.session.query(SpecToGraphTask)
            .filter(
                SpecToGraphTask.id == task["task_id"],
            )
            .one()
        )
        interrupted_task.status = "running"
        interrupted_task.updated_at = datetime.now() - timedelta(minutes=16)
        db.session.flush()
        interrupted = client.get(
            f"/agentos/spec-to-graph/preview-tasks/{task['task_id']}"
        )
        assert interrupted.json["data"]["status"] == "interrupted"
        assert interrupted.json["data"]["can_resume"] is True
        resumed = client.post(
            f"/agentos/spec-to-graph/preview-tasks/{task['task_id']}/resume"
        )
        assert resumed.json["data"]["status"] == "completed"
        assert resumed.json["data"]["attempt_count"] == 2

        rejected_confirmation = client.post(
            "/agentos/spec-to-graph/confirm",
            json={
                "source_text": source_text,
                "preview_task_id": task["task_id"],
            },
        )
        assert rejected_confirmation.json["code"] != HttpCode.SUCCESS

        confirmed = client.post(
            "/agentos/spec-to-graph/confirm",
            json={
                "source_text": source_text,
                "input_type": "sop",
                "name": f"持久任务确认 {uuid4().hex[:8]}",
                "preview_task_id": task["task_id"],
                "model_config": {"runtime_config_id": str(runtime_config.id)},
                "graph_confirmed": True,
            },
        )
        assert confirmed.json["code"] == HttpCode.SUCCESS
    finally:
        app.config["BABEL_AGENT_OS_TASK_PROVIDER"] = previous_provider


def test_failed_code_node_is_durable_and_can_be_regenerated_in_place(
    app,
    db,
    test_account,
    client,
    monkeypatch,
):
    previous_provider = app.config.get("BABEL_AGENT_OS_TASK_PROVIDER")
    app.config["BABEL_AGENT_OS_TASK_PROVIDER"] = "local"
    runtime_config = UserRuntimeConfig(
        account_id=test_account.id,
        config_type="chat_model",
        display_name="Repair Preview Model",
        url="https://api.example.com/v1",
        api_key="sk-pytest-repair-preview",
        model_name="gemma-4",
        extra={"provider_style": "openai"},
    )
    db.session.add(runtime_config)
    db.session.flush()
    original_code_implementation = spec_to_graph_service_module.code_implementation

    def fail_code_implementation(code, **kwargs):
        if "清洗空字段" in code:
            raise ValueError("生成代码未通过测试")
        return original_code_implementation(code, **kwargs)

    monkeypatch.setattr(
        spec_to_graph_service_module, "code_implementation", fail_code_implementation
    )
    try:
        created = client.post(
            "/agentos/spec-to-graph/preview-tasks",
            json={
                "source_text": """
目标：把客户工单批量整理成统一格式。
输入：一批从表单导出的工单文本。
输出：统一字段的结构化 JSON，包括 order_id、category、priority、summary、reply_draft。
步骤：
1. 提取每条工单的订单号、问题类型和原始描述。
2. 清洗空字段并转换成统一 JSON 格式。
3. 根据问题类型生成回复草稿。
4. 输出结构化 JSON 数组。
""",
                "model_config": {"runtime_config_id": str(runtime_config.id)},
            },
        )
        assert created.json["code"] == HttpCode.SUCCESS
        task = created.json["data"]
        assert task["status"] == "needs_repair"
        assert task["can_regenerate_failed_nodes"] is True
        assert task["result"]["validation_report"]["status"] == "needs_repair"
        failed_nodes = [
            item
            for item in task["result"]["node_summaries"]
            if item.get("status") == "failed"
        ]
        assert len(failed_nodes) == 1
        failed_node_id = failed_nodes[0]["node_id"]
        draft_ids_before = {
            item["source_node_id"]: item["id"]
            for item in task["result"]["draft_graph"]["nodes"]
        }

        monkeypatch.setattr(
            spec_to_graph_service_module,
            "code_implementation",
            original_code_implementation,
        )
        regenerated = client.post(
            f"/agentos/spec-to-graph/preview-tasks/{task['task_id']}/nodes/{failed_node_id}/regenerate",
            json={
                "model_config": {
                    "runtime_config_id": str(runtime_config.id),
                    "model": "gemma-4",
                }
            },
        )
        assert regenerated.json["code"] == HttpCode.SUCCESS
        repaired_task = regenerated.json["data"]
        assert repaired_task["status"] == "completed"
        assert repaired_task["can_regenerate_failed_nodes"] is False
        assert repaired_task["result"]["validation_report"]["runnable"] is True
        repaired_node = next(
            item
            for item in repaired_task["result"]["node_summaries"]
            if item["node_id"] == failed_node_id
        )
        assert repaired_node["status"] == "generated"
        assert repaired_node["regeneration"]["attempt_count"] == 1
        draft_ids_after = {
            item["source_node_id"]: item["id"]
            for item in repaired_task["result"]["draft_graph"]["nodes"]
        }
        assert draft_ids_after == draft_ids_before
    finally:
        app.config["BABEL_AGENT_OS_TASK_PROVIDER"] = previous_provider


def test_user_word_to_markdown_case_generates_and_executes_real_artifacts(
    app,
    db,
    test_account,
    client,
    tmp_path,
):
    """Exercise the exact user scenario through preview, confirmation and SSE execution."""
    previous_provider = app.config.get("BABEL_AGENT_OS_TASK_PROVIDER")
    previous_storage_provider = app.config.get("BABEL_AGENT_OS_STORAGE_PROVIDER")
    previous_files_dir = app.config.get("BABEL_AGENT_OS_LOCAL_FILES_DIR")
    app.config["BABEL_AGENT_OS_TASK_PROVIDER"] = "local"
    app.config["BABEL_AGENT_OS_STORAGE_PROVIDER"] = "local"
    app.config["BABEL_AGENT_OS_LOCAL_FILES_DIR"] = str(tmp_path / "files")
    local_files_system_value = db.session.query(SystemConfigurationValue).filter(
        SystemConfigurationValue.namespace == "local_files",
        SystemConfigurationValue.config_key == "base_directory",
    ).one_or_none()
    previous_local_files_system_value = (
        dict(local_files_system_value.value or {})
        if local_files_system_value is not None
        else None
    )
    if local_files_system_value is None:
        local_files_system_value = SystemConfigurationValue(
            namespace="local_files",
            config_key="base_directory",
            value={"value": str(tmp_path / "files")},
        )
        db.session.add(local_files_system_value)
    else:
        local_files_system_value.value = {"value": str(tmp_path / "files")}
    db.session.flush()

    runtime_config_model = cast(Any, UserRuntimeConfig)
    runtime_config = runtime_config_model(
        account_id=test_account.id,
        config_type="chat_model",
        display_name="Word Flow Test Model",
        url="https://api.example.com/v1",
        api_key="sk-pytest-word-flow",
        model_name="gemma-4",
        extra={"provider_style": "openai"},
    )
    db.session.add(runtime_config)
    db.session.flush()

    source_text = (
        "我想做一个，把我的Word文件改成MD文件。同时，因为Word文件有些页眉页脚，"
        "我需要把这些页眉页脚处理掉。MD文件只需要输出我的正式的内容。"
        "如果遇到图片的话，要把这些图片保留下来。"
    )

    try:
        key = "pytest/word-to-markdown/source.docx"
        source_path = tmp_path / "files" / key
        source_path.parent.mkdir(parents=True)
        document = Document()
        document.sections[0].header.paragraphs[
            0
        ].text = "这是页眉，不能出现在 Markdown 中"
        document.sections[0].footer.paragraphs[
            0
        ].text = "这是页脚，不能出现在 Markdown 中"
        document.add_heading("正式标题", level=1)
        document.add_paragraph("这是需要保留的正式正文。")
        image_buffer = BytesIO()
        Image.new("RGB", (4, 4), "#22c55e").save(image_buffer, format="PNG")
        image_buffer.seek(0)
        document.add_picture(image_buffer)
        document.save(source_path)

        preview_response = client.post(
            "/agentos/spec-to-graph/preview-tasks",
            json={
                "source_text": source_text,
                "input_type": "markdown",
                "conversation": _word_execution_conversation(),
                "model_config": {"runtime_config_id": str(runtime_config.id)},
            },
        )
        assert preview_response.json["code"] == HttpCode.SUCCESS
        task = preview_response.json["data"]
        assert task["status"] == "completed"
        preview = task["result"]
        code_nodes = [
            node
            for node in preview["node_summaries"]
            if node["workflow_node_type"] == "code"
        ]
        assert len(code_nodes) == 3
        assert all(node["status"] == "generated" for node in code_nodes)
        assert all(
            "llm" != node["workflow_node_type"] for node in preview["node_summaries"]
        )

        confirmed = client.post(
            "/agentos/spec-to-graph/confirm",
            json={
                "source_text": source_text,
                "input_type": "markdown",
                "name": f"Word 转 Markdown 端到端测试 {uuid4().hex[:8]}",
                "preview_task_id": task["task_id"],
                "model_config": {"runtime_config_id": str(runtime_config.id)},
                "graph_confirmed": True,
            },
        )
        assert confirmed.json["code"] == HttpCode.SUCCESS
        workflow_id = confirmed.json["data"]["workflow_id"]

        executed = client.post(
            f"/workflows/{workflow_id}/debug",
            json={
                "input": {"id": str(uuid4()), "key": key, "name": "source.docx"},
            },
        )
        assert executed.status_code == 200
        execution_events = executed.get_data(as_text=True)
        assert "event: error" not in execution_events
        event_payloads = [
            json.loads(line.removeprefix("data: "))
            for line in execution_events.splitlines()
            if line.startswith("data: ")
        ]
        result = event_payloads[-1]["outputs"]["result"]
        assert "正式标题" in result["markdown"]
        assert "这是需要保留的正式正文" in result["markdown"]
        assert "这是页眉，不能出现在 Markdown 中" not in result["markdown"]
        assert "这是页脚，不能出现在 Markdown 中" not in result["markdown"]
        assert result["markdown_file"]["url"]
        assert len(result["images"]) == 1
        assert (tmp_path / "files" / result["markdown_file"]["key"]).is_file()
        assert (tmp_path / "files" / result["images"][0]["key"]).is_file()

        failed = client.post(
            f"/workflows/{workflow_id}/debug",
            json={
                "input": {"id": str(uuid4()), "key": key, "name": "unsupported.doc"},
            },
        )
        failure_events = failed.get_data(as_text=True)
        assert "event: error" in failure_events
        failure_payload = json.loads(
            [
                line.removeprefix("data:").strip()
                for line in failure_events.splitlines()
                if line.startswith("data:")
            ][-1]
        )
        assert "Python代码执行失败（ValueError）" in failure_payload["message"]
        assert "仅支持 DOCX" in failure_payload["message"]
    finally:
        app.config["BABEL_AGENT_OS_TASK_PROVIDER"] = previous_provider
        app.config["BABEL_AGENT_OS_STORAGE_PROVIDER"] = previous_storage_provider
        app.config["BABEL_AGENT_OS_LOCAL_FILES_DIR"] = previous_files_dir
        if previous_local_files_system_value is None:
            db.session.delete(local_files_system_value)
        else:
            local_files_system_value.value = previous_local_files_system_value
        db.session.flush()


def test_spec_to_graph_preview_and_confirm_creates_asset_workflow(
    db, test_account, client
):
    runtime_config = UserRuntimeConfig(
        account_id=test_account.id,
        config_type="chat_model",
        display_name="Gemma 4",
        url="https://api.example.com/v1",
        api_key="sk-pytest-secret-key",
        model_name="gemma-4",
        extra={"provider_style": "openai"},
    )
    db.session.add(runtime_config)
    db.session.flush()

    source_text = """
目标：把用户提交的客服 SOP 生成可执行的处理流程。
输入：用户粘贴的客服 SOP 文本。
输出：一个包含处理步骤和待补工具说明的工作流草稿。
步骤：
1. 提取客户问题和上下文。
2. 检索知识库中的相关答复。
3. 生成客服回复草稿。
"""

    preview_resp = client.post(
        "/agentos/spec-to-graph/preview",
        json={
            "source_text": source_text,
            "input_type": "sop",
            "conversation": _bound_execution_conversation(),
            "model_config": {
                "runtime_config_id": str(runtime_config.id),
                "parameters": {"temperature": 0.2, "max_tokens": 512},
            },
        },
    )
    assert preview_resp.status_code == 200
    assert preview_resp.json["code"] == HttpCode.SUCCESS
    preview = preview_resp.json["data"]
    assert preview["can_generate"] is True
    assert "flowchart TD" in preview["mermaid"]
    assert "步骤1：" in preview["mermaid"]
    assert "1. 提取客户问题" not in preview["mermaid"]
    assert len(preview["node_summaries"]) >= 4
    assert any(
        item["workflow_node_type"] == "dataset_retrieval"
        for item in preview["node_summaries"]
    )
    assert preview["status"] == "completed"
    assert preview["validation_report"]["passed"] is True
    assert [item["subagent"] for item in preview["orchestration"]["trace"]] == [
        "RequirementSubAgent",
        "CapabilitySubAgent",
        "ExecutionDetailSubAgent",
        "GraphCompilerSubAgent",
        "GraphValidatorSubAgent",
    ]

    tampered_preview = deepcopy(preview)
    tampered_preview["node_summaries"] = [
        item
        for item in tampered_preview["node_summaries"]
        if item["workflow_node_type"] != "start"
    ]
    tampered_preview["validation_report"] = {
        "passed": True,
        "blocking": False,
        "rules": [],
    }
    rejected_confirm = client.post(
        "/agentos/spec-to-graph/confirm",
        json={
            "source_text": source_text,
            "input_type": "sop",
            "name": f"篡改预览 {uuid4().hex[:8]}",
            "model_config": {"runtime_config_id": str(runtime_config.id)},
            "preview": tampered_preview,
            "graph_confirmed": True,
        },
    )
    assert rejected_confirm.status_code == 200
    assert rejected_confirm.json["code"] != HttpCode.SUCCESS

    confirm_resp = client.post(
        "/agentos/spec-to-graph/confirm",
        json={
            "source_text": source_text,
            "input_type": "sop",
            "name": f"客服 SOP 处理流程 {uuid4().hex[:8]}",
            "model_config": {
                "runtime_config_id": str(runtime_config.id),
                "parameters": {
                    "temperature": 0.2,
                    "max_tokens": 512,
                },
            },
            "preview": preview,
            "graph_confirmed": True,
        },
    )
    assert confirm_resp.status_code == 200
    assert confirm_resp.json["code"] == HttpCode.SUCCESS
    data = confirm_resp.json["data"]

    workflow = db.session.get(Workflow, data["workflow_id"])
    assert workflow is not None
    assert workflow.name.startswith("客服 SOP 处理流程")
    assert len(workflow.draft_graph["nodes"]) >= 4
    llm_node = next(
        node for node in workflow.draft_graph["nodes"] if node["node_type"] == "llm"
    )
    assert llm_node["model_config"]["runtime_config_id"] == str(runtime_config.id)
    assert llm_node["model_config"]["display_name"] == "Gemma 4"
    assert llm_node["model_config"]["model"] == "gemma-4"
    assert llm_node["model_config"]["parameters"]["temperature"] == 0.2
    assert llm_node["model_config"]["parameters"]["max_tokens"] == 512

    asset = db.session.get(SolutionAsset, data["asset_id"])
    assert asset is not None
    assert str(asset.workflow_id) == data["workflow_id"]
    assert str(asset.current_version_id) == data["version_id"]

    version = db.session.get(SolutionAssetVersion, data["version_id"])
    assert version is not None
    assert version.version_number == 1
    assert version.mermaid == preview["mermaid"]
    assert version.spec["goal"]
    assert version.snapshot["validation_report"]["passed"] is True
    assert len(version.snapshot["subagent_trace"]) == 5

    asset_by_id_resp = client.get(f"/agentos/solution-assets/{data['asset_id']}")
    assert asset_by_id_resp.status_code == 200
    assert asset_by_id_resp.json["code"] == HttpCode.SUCCESS
    assert asset_by_id_resp.json["data"]["id"] == data["asset_id"]
    assert asset_by_id_resp.json["data"]["version"]["id"] == data["version_id"]
    assert "步骤1：" in asset_by_id_resp.json["data"]["version"]["mermaid"]
    assert "1. 提取客户问题" not in asset_by_id_resp.json["data"]["version"]["mermaid"]

    assets_resp = client.get(
        "/agentos/solution-assets",
        query_string={
            "current_page": 1,
            "page_size": 20,
            "search_word": "客服 SOP",
        },
    )
    assert assets_resp.status_code == 200
    assert assets_resp.json["code"] == HttpCode.SUCCESS
    asset_ids = [item["id"] for item in assets_resp.json["data"]["list"]]
    assert data["asset_id"] in asset_ids
    listed_asset = next(
        item
        for item in assets_resp.json["data"]["list"]
        if item["id"] == data["asset_id"]
    )
    assert listed_asset["workflow_id"] == data["workflow_id"]
    assert listed_asset["version"]["id"] == data["version_id"]
    assert listed_asset["updated_at"] > 0

    asset_resp = client.get(f"/workflows/{data['workflow_id']}/solution-asset")
    assert asset_resp.status_code == 200
    assert asset_resp.json["code"] == HttpCode.SUCCESS
    assert asset_resp.json["data"]["id"] == data["asset_id"]

    graph_version = (
        db.session.query(WorkflowGraphVersion)
        .filter(
            WorkflowGraphVersion.workflow_id == workflow.id,
            WorkflowGraphVersion.account_id == test_account.id,
        )
        .one_or_none()
    )
    assert graph_version is not None
    assert graph_version.version_number == 1
    assert graph_version.source == "spec_to_graph"
    assert graph_version.graph["nodes"]


def test_spec_to_graph_control_variable_cases_from_doc(db, test_account, client):
    runtime_config = UserRuntimeConfig(
        account_id=test_account.id,
        config_type="chat_model",
        display_name="Gemma 4",
        url="https://api.example.com/v1",
        api_key="sk-pytest-secret-key",
        model_name="gemma-4",
        extra={"provider_style": "openai"},
    )
    db.session.add(runtime_config)
    db.session.flush()

    full_sop = """
目标：把用户提交的客户工单生成客服可确认的回复草稿。
输入：用户粘贴的一段客户工单文本，可能包含订单号、问题描述、图片说明和客户诉求。
输出：结构化工单处理结果，包括问题分类、紧急程度、需要核对的信息、客服回复草稿和是否需要人工确认。
要求：不要直接承诺退款；涉及补发、退款、升级投诉时必须人工确认。
步骤：
1. 提取客户问题、订单号、紧急程度和客户诉求。
2. 检索知识库中的售后政策和标准话术。
3. 调用订单查询工具核对订单状态。
4. 判断是否需要人工确认。
5. 生成客服回复草稿。
"""
    preview_resp = client.post(
        "/agentos/spec-to-graph/preview",
        json={
            "source_text": full_sop,
            "input_type": "sop",
            "conversation": _bound_execution_conversation(),
        },
    )
    assert preview_resp.status_code == 200
    stg01 = preview_resp.json["data"]
    assert stg01["can_generate"] is True
    assert stg01["preflight"]["recognized"]["goal"]
    assert stg01["preflight"]["recognized"]["input_source"]
    assert stg01["preflight"]["recognized"]["expected_output"]
    assert len(stg01["preflight"]["recognized"]["key_steps"]) >= 5
    assert stg01["mermaid"].startswith("flowchart TD")
    assert "步骤1：" in stg01["mermaid"]
    assert "1. 提取客户问题" not in stg01["mermaid"]
    node_types = [item["workflow_node_type"] for item in stg01["node_summaries"]]
    assert "start" in node_types
    assert "llm" in node_types
    assert "dataset_retrieval" in node_types
    assert "tool" in node_types
    assert "end" in node_types
    tool_nodes = [
        item for item in stg01["node_summaries"] if item["workflow_node_type"] == "tool"
    ]
    assert tool_nodes
    assert all(item["status"] == "generated" for item in tool_nodes)
    assert all(not item["todo"] for item in tool_nodes)
    assert all(item["implementation"]["provider_id"] for item in tool_nodes)
    assert any("不要直接承诺退款" in item for item in stg01["spec"]["constraints"])

    missing_output = """
目标：把用户提交的客户工单生成客服处理流程。
输入：用户粘贴的一段客户工单文本。
步骤：
1. 提取客户问题和订单号。
2. 检索知识库中的售后政策。
3. 生成客服回复。
"""
    stg02 = client.post(
        "/agentos/spec-to-graph/preview",
        json={
            "source_text": missing_output,
            "input_type": "sop",
        },
    ).json["data"]
    assert stg02["can_generate"] is False
    assert "expected_output" in stg02["preflight"]["missing_fields"]
    assert any(
        item["field"] == "expected_output" for item in stg02["preflight"]["questions"]
    )
    assert stg02["node_summaries"] == []

    missing_steps = """
目标：把客户工单整理成客服可处理的信息。
输入：用户粘贴的一段客户工单文本。
输出：问题分类、处理建议和回复草稿。
"""
    stg03 = client.post(
        "/agentos/spec-to-graph/preflight",
        json={
            "source_text": missing_steps,
            "input_type": "text",
        },
    ).json["data"]
    assert stg03["can_generate"] is False
    assert "key_steps" in stg03["missing_fields"]
    assert any(item["field"] == "key_steps" for item in stg03["questions"])

    supplement_source = """
目标：把客户工单整理成客服可处理的信息。
输入：用户粘贴的一段客户工单文本。
输出：问题分类、处理建议和回复草稿。
"""
    supplement_text = """
步骤：
1. 提取客户问题和订单号。
2. 检索知识库中的售后政策。
3. 调用订单查询工具核对订单状态。
4. 生成客服回复草稿。
"""
    stg04 = client.post(
        "/agentos/spec-to-graph/preview",
        json={
            "source_text": supplement_source,
            "supplement_text": supplement_text,
            "input_type": "text",
            "conversation": _bound_execution_conversation(),
        },
    ).json["data"]
    assert stg04["can_generate"] is True
    assert len(stg04["preflight"]["recognized"]["key_steps"]) == 4
    assert any(
        item["workflow_node_type"] == "dataset_retrieval"
        for item in stg04["node_summaries"]
    )
    assert any(item["workflow_node_type"] == "tool" for item in stg04["node_summaries"])

    chaotic_doc = """
我想做一个，把我的Word文件改成MD文件。同时，因为Word文件有些页眉页脚，
我需要把这些页眉页脚处理掉。MD文件只需要输出我的正式的内容。
如果遇到图片的话，要把这些图片保留下来。
"""
    stg04_chaotic = client.post(
        "/agentos/spec-to-graph/preview",
        json={
            "source_text": chaotic_doc,
            "input_type": "text",
            "conversation": _word_execution_conversation(),
        },
    ).json["data"]
    assert stg04_chaotic["can_generate"] is True
    assert "Word文件" in stg04_chaotic["preflight"]["recognized"]["input_source"]
    assert "MD文件" in stg04_chaotic["preflight"]["recognized"]["expected_output"]
    assert len(stg04_chaotic["preflight"]["recognized"]["key_steps"]) >= 3
    assert any(
        "页眉页脚" in item
        for item in stg04_chaotic["preflight"]["recognized"]["key_steps"]
    )
    assert any(
        "图片" in item for item in stg04_chaotic["preflight"]["recognized"]["key_steps"]
    )

    tool_sop = """
目标：把客户工单转成客服回复草稿。
输入：用户提交的工单文本和订单号。
输出：含订单状态、处理建议和回复草稿的结构化结果。
步骤：
1. 提取订单号和问题类型。
2. 调用订单查询 API 获取订单状态。
3. 调用短信发送工具给客户发送处理进度。
4. 生成客服回复草稿。
"""
    stg05 = client.post(
        "/agentos/spec-to-graph/preview",
        json={
            "source_text": tool_sop,
            "input_type": "sop",
            "conversation": _execution_conversation(
                external_tool_binding=(
                    '{"type":"api_tool","provider_id":"11111111-1111-1111-1111-111111111111",'
                    '"tool_id":"order_query","params":{}}'
                ),
            ),
        },
    ).json["data"]
    stg05_tool_nodes = [
        item for item in stg05["node_summaries"] if item["workflow_node_type"] == "tool"
    ]
    assert stg05["can_generate"] is True
    assert len(stg05_tool_nodes) >= 2
    assert all(item["status"] == "generated" for item in stg05_tool_nodes)
    assert all(item["implementation"]["tool_id"] for item in stg05_tool_nodes)

    document_sop = """
目标：把客户上传的售后说明文档转成客服处理流程。
输入：用户上传的 PDF 或 Word 售后说明文件。
输出：售后政策摘要、适用条件和客服回复建议。
步骤：
1. 提取上传文档中的正文内容。
2. 解析政策条款和适用条件。
3. 检索知识库中的历史处理案例。
4. 生成客服回复建议。
"""
    stg06 = client.post(
        "/agentos/spec-to-graph/preview",
        json={
            "source_text": document_sop,
            "input_type": "markdown",
            "conversation": _execution_conversation(
                dataset_binding="dataset_id: 22222222-2222-2222-2222-222222222222",
            ),
        },
    ).json["data"]
    assert stg06["can_generate"] is True
    document_nodes = [
        item
        for item in stg06["node_summaries"]
        if "unstructured" in item.get("annotation", "")
    ]
    assert document_nodes
    assert all(item["workflow_node_type"] == "code" for item in document_nodes)
    assert all(not item["todo"] for item in document_nodes)
    assert any(
        item["workflow_node_type"] == "dataset_retrieval"
        for item in stg06["node_summaries"]
    )

    code_sop = """
目标：把客户工单批量整理成统一格式。
输入：一批从表单导出的工单文本。
输出：统一字段的结构化 JSON，包括 order_id、category、priority、summary、reply_draft。
步骤：
1. 提取每条工单的订单号、问题类型和原始描述。
2. 清洗空字段并转换成统一 JSON 格式。
3. 根据问题类型生成回复草稿。
4. 输出结构化 JSON 数组。
"""
    stg07 = client.post(
        "/agentos/spec-to-graph/preview",
        json={
            "source_text": code_sop,
            "input_type": "sop",
        },
    ).json["data"]
    assert stg07["can_generate"] is True
    assert any(item["workflow_node_type"] == "code" for item in stg07["node_summaries"])
    code_nodes = [
        item for item in stg07["node_summaries"] if item["workflow_node_type"] == "code"
    ]
    assert all(item["status"] == "generated" for item in code_nodes)
    assert all(not item["todo"] for item in code_nodes)
    assert all("TODO" not in item["implementation"]["code"] for item in code_nodes)

    confirm_resp = client.post(
        "/agentos/spec-to-graph/confirm",
        json={
            "source_text": full_sop,
            "input_type": "sop",
            "name": f"客户工单分流与回复测试 {uuid4().hex[:8]}",
            "model_config": {"runtime_config_id": str(runtime_config.id)},
            "preview": stg01,
            "graph_confirmed": True,
        },
    )
    assert confirm_resp.status_code == 200
    stg08 = confirm_resp.json["data"]
    assert stg08["workflow_id"]
    assert stg08["asset_id"]
    assert stg08["version_id"]
    assert stg08["version_number"] == 1
    assert len(stg08["draft_graph"]["nodes"]) == len(stg01["node_summaries"])
    assert len(stg08["draft_graph"]["edges"]) == len(stg01["node_summaries"]) - 1
    assert all(
        node.get("provider_id")
        for node in stg08["draft_graph"]["nodes"]
        if node["node_type"] == "tool"
    )
    assert all(
        "TODO" not in node.get("code", "")
        for node in client.post(
            "/agentos/spec-to-graph/confirm",
            json={
                "source_text": code_sop,
                "input_type": "sop",
                "name": f"客户工单 JSON 测试 {uuid4().hex[:8]}",
                "model_config": {"runtime_config_id": str(runtime_config.id)},
                "preview": stg07,
                "graph_confirmed": True,
            },
        ).json["data"]["draft_graph"]["nodes"]
    )

    version = db.session.get(SolutionAssetVersion, stg08["version_id"])
    assert version is not None
    assert version.generation_source == "spec_to_graph"
    graph_version = (
        db.session.query(WorkflowGraphVersion)
        .filter(
            WorkflowGraphVersion.workflow_id == stg08["workflow_id"],
            WorkflowGraphVersion.account_id == test_account.id,
        )
        .one_or_none()
    )
    assert graph_version is not None
    assert graph_version.source == "spec_to_graph"


def test_spec_to_graph_interview_answers_are_merged_and_saved(db, test_account, client):
    runtime_config = UserRuntimeConfig(
        account_id=test_account.id,
        config_type="chat_model",
        display_name="Gemma 4",
        url="https://api.example.com/v1",
        api_key="sk-pytest-secret-key",
        model_name="gemma-4",
        extra={"provider_style": "openai"},
    )
    db.session.add(runtime_config)
    db.session.flush()

    source_text = """
目标：把用户提交的客户工单生成客服处理流程。
输入：用户粘贴的一段客户工单文本。
步骤：
1. 提取客户问题和订单号。
2. 检索知识库中的售后政策。
3. 生成客服回复。
"""
    preflight_resp = client.post(
        "/agentos/spec-to-graph/preflight",
        json={
            "source_text": source_text,
            "input_type": "sop",
        },
    )
    assert preflight_resp.status_code == 200
    preflight = preflight_resp.json["data"]
    assert preflight["can_generate"] is False
    question = next(
        item for item in preflight["questions"] if item["field"] == "expected_output"
    )

    conversation = [
        {
            "round": preflight["conversation_turn"]["round"],
            "stage": question["stage"],
            "field": question["field"],
            "label": question["label"],
            "question": question["question"],
            "answer": "输出：结构化工单处理结果，包括问题分类、订单号、客服回复草稿和是否需要人工确认。",
        },
        *_execution_conversation(
            dataset_binding="dataset_id: 22222222-2222-2222-2222-222222222222",
        ),
    ]
    preview_resp = client.post(
        "/agentos/spec-to-graph/preview",
        json={
            "source_text": source_text,
            "input_type": "sop",
            "conversation": conversation,
            "graph_confirmed": True,
        },
    )
    assert preview_resp.status_code == 200
    preview = preview_resp.json["data"]
    assert preview["can_generate"] is True
    assert preview["preflight"]["recognized"]["expected_output"].startswith(
        "结构化工单处理结果"
    )
    assert preview["preflight"]["conversation"][0]["field"] == "expected_output"
    assert "expected_output" in preview["preflight"]["memory"]["confirmed_fields"]
    assert preview["preflight"]["conversation_turn"]["memory_summary"]

    confirm_resp = client.post(
        "/agentos/spec-to-graph/confirm",
        json={
            "source_text": source_text,
            "input_type": "sop",
            "name": f"对话式 Spec-to-Graph {uuid4().hex[:8]}",
            "model_config": {"runtime_config_id": str(runtime_config.id)},
            "preview": preview,
            "conversation": conversation,
            "graph_confirmed": True,
        },
    )
    assert confirm_resp.status_code == 200
    data = confirm_resp.json["data"]
    version = db.session.get(SolutionAssetVersion, data["version_id"])
    assert version is not None
    assert version.snapshot["conversation"][0]["answer"].startswith(
        "输出：结构化工单处理结果"
    )
    assert (
        "expected_output" in version.snapshot["conversation_memory"]["confirmed_fields"]
    )
    assert version.snapshot["conversation_asset_summary"]
    asset = db.session.get(SolutionAsset, data["asset_id"])
    assert asset is not None
    assert asset.asset_metadata["conversation_asset"] is True
    assert asset.asset_metadata["memory"]["enabled"] is True
    assert asset.asset_metadata["memory"]["upgrade_path"] == "dependents"


def test_spec_to_graph_pending_interview_answer_stays_open_question(client):
    source_text = """
目标：把用户提交的客户工单生成客服处理流程。
输入：用户粘贴的一段客户工单文本。
步骤：
1. 提取客户问题和订单号。
2. 检索知识库中的售后政策。
3. 生成客服回复。
"""
    conversation = [
        {
            "stage": "interview_loop",
            "field": "expected_output",
            "label": "期望输出",
            "question": "你希望最终产出什么结果？成功结果应该包含哪些字段或内容？",
            "answer": "这个先待定",
        }
    ]
    resp = client.post(
        "/agentos/spec-to-graph/preflight",
        json={
            "source_text": source_text,
            "input_type": "sop",
            "conversation": conversation,
        },
    )
    assert resp.status_code == 200
    data = resp.json["data"]
    assert data["can_generate"] is False
    assert "expected_output" in data["missing_fields"]
    assert data["conversation"][0]["status"] == "open_question"
    assert data["memory"]["open_question_count"] == 1
    assert data["memory"]["open_questions"][0]["field"] == "expected_output"
    assert data["recognized"]["expected_output"] == ""


def test_spec_to_graph_supervisor_retries_once_then_completes(
    db,
    test_account,
    client,
    monkeypatch,
):
    runtime_config = UserRuntimeConfig(
        account_id=test_account.id,
        config_type="chat_model",
        display_name="Retry Model",
        url="https://api.example.com/v1",
        api_key="sk-pytest-secret-key",
        model_name="retry-model",
        extra={"provider_style": "openai"},
    )
    db.session.add(runtime_config)
    db.session.flush()
    attempts = {"count": 0}

    def fail_once(supervisor, _agent, _prompt):
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise RuntimeError("第一次模型调用失败")
        supervisor._invoke_stages_directly()

    monkeypatch.setattr(SpecToGraphSupervisor, "_invoke_agent", fail_once)
    response = client.post(
        "/agentos/spec-to-graph/preview",
        json={
            "source_text": """
目标：把客服文本整理为回复草稿。
输入：用户提交的客服文本。
输出：包含分类和回复的结构化草稿。
步骤：
1. 提取问题分类。
2. 生成客服回复草稿。
""",
            "model_config": {"runtime_config_id": str(runtime_config.id)},
        },
    )
    assert response.status_code == 200
    preview = response.json["data"]
    assert preview["status"] == "completed"
    assert preview["orchestration"]["retry_count"] == 1
    assert preview["orchestration"]["errors"][0]["message"] == "第一次模型调用失败"
    assert len(preview["orchestration"]["trace"]) == 5


def test_spec_to_graph_supervisor_pauses_after_second_failure(
    db,
    test_account,
    client,
    monkeypatch,
):
    runtime_config = UserRuntimeConfig(
        account_id=test_account.id,
        config_type="chat_model",
        display_name="Paused Model",
        url="https://api.example.com/v1",
        api_key="sk-pytest-secret-key",
        model_name="paused-model",
        extra={"provider_style": "openai"},
    )
    db.session.add(runtime_config)
    db.session.flush()

    def always_fail(_supervisor, _agent, _prompt):
        raise RuntimeError("模型持续失败")

    monkeypatch.setattr(SpecToGraphSupervisor, "_invoke_agent", always_fail)
    response = client.post(
        "/agentos/spec-to-graph/preview",
        json={
            "source_text": """
目标：把客服文本整理为回复草稿。
输入：用户提交的客服文本。
输出：包含分类和回复的结构化草稿。
步骤：
1. 提取问题分类。
2. 生成客服回复草稿。
""",
            "model_config": {"runtime_config_id": str(runtime_config.id)},
        },
    )
    assert response.status_code == 200
    preview = response.json["data"]
    assert preview["can_generate"] is False
    assert preview["status"] == "paused"
    assert preview["orchestration"]["status"] == "paused"
    assert preview["orchestration"]["retry_count"] == 1
    assert len(preview["orchestration"]["errors"]) == 2
    assert (
        preview["orchestration"]["execution_plan"]["blocking_reason"] == "模型持续失败"
    )


def test_workflow_graph_versions_patch_diff_and_rollback(db, test_account, client):
    runtime_config = UserRuntimeConfig(
        account_id=test_account.id,
        config_type="chat_model",
        display_name="Gemma 4",
        url="https://api.example.com/v1",
        api_key="sk-pytest-secret-key",
        model_name="gemma-4",
        extra={"provider_style": "openai"},
    )
    db.session.add(runtime_config)
    db.session.flush()

    source_text = """
目标：把用户提交的客服 SOP 生成可执行的处理流程。
输入：用户粘贴的客服 SOP 文本。
输出：一个包含处理步骤和待补工具说明的工作流草稿。
步骤：
1. 提取客户问题和上下文。
2. 检索知识库中的相关答复。
3. 生成客服回复草稿。
"""
    preview = client.post(
        "/agentos/spec-to-graph/preview",
        json={
            "source_text": source_text,
            "conversation": _execution_conversation(
                dataset_binding="dataset_id: 22222222-2222-2222-2222-222222222222",
            ),
        },
    ).json["data"]
    confirm = client.post(
        "/agentos/spec-to-graph/confirm",
        json={
            "source_text": source_text,
            "name": f"Graph 版本测试 {uuid4().hex[:8]}",
            "model_config": {"runtime_config_id": str(runtime_config.id)},
            "preview": preview,
            "graph_confirmed": True,
        },
    ).json["data"]
    workflow_id = confirm["workflow_id"]
    initial_version_id = (
        db.session.query(WorkflowGraphVersion)
        .filter(
            WorkflowGraphVersion.workflow_id == workflow_id,
        )
        .one()
        .id
    )

    workflow = db.session.get(Workflow, workflow_id)
    llm_node = next(
        node for node in workflow.draft_graph["nodes"] if node["node_type"] == "llm"
    )
    updated_title = f"{llm_node['title']} 优化版"
    patch_payload = {
        "intent": "优化回复节点标题",
        "patch": {
            "summary": "将 LLM 节点标题改得更清晰",
            "operations": [
                {
                    "op": "update_node",
                    "node_id": llm_node["id"],
                    "updates": {"title": updated_title},
                }
            ],
        },
    }

    preview_resp = client.post(
        f"/workflows/{workflow_id}/graph-patches/preview", json=patch_payload
    )
    assert preview_resp.status_code == 200
    assert preview_resp.json["code"] == HttpCode.SUCCESS
    assert len(preview_resp.json["data"]["diff"]["updated_nodes"]) == 1
    assert preview_resp.json["data"]["impact"]["requires_rerun"] is True

    unchanged_workflow = db.session.get(Workflow, workflow_id)
    assert (
        next(
            node
            for node in unchanged_workflow.draft_graph["nodes"]
            if node["id"] == llm_node["id"]
        )["title"]
        == llm_node["title"]
    )

    apply_resp = client.post(
        f"/workflows/{workflow_id}/graph-patches/apply", json=patch_payload
    )
    assert apply_resp.status_code == 200
    assert apply_resp.json["code"] == HttpCode.SUCCESS
    applied_version = apply_resp.json["data"]["version"]
    assert applied_version["version_number"] == 2
    assert applied_version["source"] == "ai_patch"
    assert (
        applied_version["related_context"]["patch"]["operations"][0]["op"]
        == "update_node"
    )

    db.session.expire_all()
    patched_workflow = db.session.get(Workflow, workflow_id)
    assert (
        next(
            node
            for node in patched_workflow.draft_graph["nodes"]
            if node["id"] == llm_node["id"]
        )["title"]
        == updated_title
    )

    versions_resp = client.get(
        f"/workflows/{workflow_id}/graph-versions",
        query_string={
            "current_page": 1,
            "page_size": 10,
        },
    )
    assert versions_resp.status_code == 200
    version_items = versions_resp.json["data"]["list"]
    assert [item["version_number"] for item in version_items] == [2, 1]

    diff_resp = client.get(
        f"/workflows/{workflow_id}/graph-versions/diff",
        query_string={
            "from_version_id": str(initial_version_id),
            "to_version_id": applied_version["id"],
        },
    )
    assert diff_resp.status_code == 200
    assert diff_resp.json["data"]["diff"]["updated_nodes"][0]["id"] == llm_node["id"]

    rollback_resp = client.post(
        f"/workflows/{workflow_id}/graph-versions/{initial_version_id}/rollback",
        json={"commit_message": "回滚测试"},
    )
    assert rollback_resp.status_code == 200
    rollback_version = rollback_resp.json["data"]
    assert rollback_version["version_number"] == 3
    assert rollback_version["source"] == "rollback"

    db.session.expire_all()
    rolled_back_workflow = db.session.get(Workflow, workflow_id)
    assert (
        next(
            node
            for node in rolled_back_workflow.draft_graph["nodes"]
            if node["id"] == llm_node["id"]
        )["title"]
        == llm_node["title"]
    )


def test_update_draft_graph_creates_manual_graph_version(db, test_account, client):
    create_resp = client.post(
        "/workflows",
        json={
            "name": f"手动版本测试 {uuid4().hex[:8]}",
            "tool_call_name": f"manual_version_{uuid4().hex[:8]}",
            "icon": "https://cdn.imooc.com/icon.png",
            "description": "手动图版本测试",
        },
    )
    assert create_resp.status_code == 200
    workflow_id = create_resp.json["data"]["id"]

    workflow = db.session.get(Workflow, workflow_id)
    graph = deepcopy(workflow.draft_graph)
    graph["nodes"] = [
        {
            "id": str(uuid4()),
            "node_type": "start",
            "title": "开始",
            "description": "",
            "position": {"x": 0, "y": 0},
            "inputs": [],
            "outputs": [],
        }
    ]

    update_resp = client.post(f"/workflows/{workflow_id}/draft-graph", json=graph)
    assert update_resp.status_code == 200
    versions = (
        db.session.query(WorkflowGraphVersion)
        .filter(
            WorkflowGraphVersion.workflow_id == workflow_id,
            WorkflowGraphVersion.account_id == test_account.id,
        )
        .order_by(WorkflowGraphVersion.version_number)
        .all()
    )
    assert [version.version_number for version in versions] == [1, 2]
    assert versions[1].source == "manual_edit"
    assert versions[1].diff["added_nodes"][0]["title"] == "开始"

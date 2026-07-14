#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Real Gemma black-box coverage for the Dify storyteller replication path.

This module intentionally does not import the deterministic API-test fixture
that replaces ``SpecToGraphSupervisor._invoke_agent``.  The graph is produced
only by the SOP Import conversation and its formal preview/experience/confirm
routes.
"""

import json
from pathlib import Path
from typing import Any
from uuid import uuid4

from internal.model import UserRuntimeConfig, Workflow
from pkg.response import HttpCode


SOURCE_TEXT = """
目标：复刻 Dify 官方复杂工作流示例，把用户给出的故事主题扩写成完整故事。
输入：用户提供一个故事主题，也可以提供期望的章节数量和风格。
输出：一篇包含标题、章节正文和结尾的完整故事文本，同时保留章节顺序和每章摘要。
步骤：
1. 调用大模型，根据用户主题生成故事大纲；大纲必须包含按顺序排列的章节列表，每章包含 title 和 summary。
2. 使用参数提取节点，把大模型输出解析成结构化 JSON 对象，并提取 chapters 数组。
3. 对 chapters 数组执行迭代；每次迭代把当前章节交给大模型，生成该章节的正文。
4. 汇总所有章节正文，调用大模型进行统一润色和连贯性检查，输出完整故事。
约束：章节必须保持原顺序；如果上游章节数组为空，流程应明确失败，不得伪造故事。
""".strip()


def _answer_for(field: str) -> str:
    answers = {
        "goal": "根据用户主题生成一篇完整、连贯、可阅读的故事。",
        "input_source": "用户提供的故事主题，可选章节数量和风格偏好。",
        "expected_output": "返回包含标题、按顺序排列的章节正文和结尾的完整故事文本，并保留章节摘要。",
        "key_steps": "先生成大纲，再提取 chapters 结构化数组，对每章迭代生成正文，最后汇总润色。",
        "output_delivery": "返回完整故事文本，章节顺序和标题必须可追踪。",
        "external_tool_binding": "不需要外部工具，使用工作流内置大模型节点。",
        "dataset_binding": "不绑定知识库。",
    }
    return answers.get(field, "按原始需求执行；不增加外部工具和知识库依赖。")


def _save_artifact(name: str, payload: Any) -> None:
    artifact_dir = Path(__file__).resolve().parents[2] / "docs" / "tests" / "fixtures"
    artifact_dir.mkdir(parents=True, exist_ok=True)
    (artifact_dir / name).write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, default=str) + "\n",
        encoding="utf-8",
    )


def test_dify_storyteller_is_generated_end_to_end_by_real_spec_to_graph(
    app, db, test_account, client
):
    """Generate, experience, and confirm the replication without graph tampering."""
    previous_provider = app.config.get("BABEL_AGENT_OS_TASK_PROVIDER")
    app.config["BABEL_AGENT_OS_TASK_PROVIDER"] = "local"
    runtime_config = UserRuntimeConfig(
        account_id=test_account.id,
        config_type="chat_model",
        display_name="Gemma 4 Dify Replication Blackbox",
        url="http://127.0.0.1:11434",
        api_key="",
        model_name="gemma4:31b-cloud",
        extra={"provider_style": "ollama"},
    )
    db.session.add(runtime_config)
    db.session.flush()

    model_config = {
        "runtime_config_id": str(runtime_config.id),
        "parameters": {"temperature": 0.1, "max_tokens": 768},
    }
    created = client.post(
        "/agentos/sop-import/sessions",
        json={
            "source_text": SOURCE_TEXT,
            "input_type": "sop",
            "model_config": model_config,
        },
    )
    assert created.status_code == 200, created.get_data(as_text=True)
    assert created.json["code"] == HttpCode.SUCCESS
    session = created.json["data"]
    session_id = session["session_id"]
    _save_artifact("dify-storyteller-session-created.json", session)

    # The only interaction after creation is answering the question currently
    # exposed by the formal Spec-to-Graph conversation route.
    conversation_turns = []
    for _ in range(8):
        question = session.get("next_question")
        if not question:
            break
        message = _answer_for(question.get("field", ""))
        replied = client.post(
            f"/agentos/sop-import/sessions/{session_id}/chat",
            json={"message": message},
        )
        assert replied.status_code == 200, replied.get_data(as_text=True)
        assert replied.json["code"] == HttpCode.SUCCESS
        session = replied.json["data"]
        conversation_turns.append(
            {
                "question": question,
                "message": message,
                "response": session,
            }
        )
    assert session["can_generate_preview"] is True, session
    _save_artifact(
        "dify-storyteller-spec-to-graph-conversation.json",
        {
            "source_text": SOURCE_TEXT,
            "created": created.json["data"],
            "turns": conversation_turns,
            "final_session": session,
        },
    )

    preview_response = client.post(
        f"/agentos/sop-import/sessions/{session_id}/preview"
    )
    assert preview_response.status_code == 200, preview_response.get_data(as_text=True)
    assert preview_response.json["code"] == HttpCode.SUCCESS
    preview_task = preview_response.json["data"]["preview_task"]
    _save_artifact("dify-storyteller-preview-task.json", preview_task)
    assert preview_task["status"] == "completed", preview_task
    preview = preview_task["result"]
    assert preview["validation_report"]["runnable"] is True, preview
    node_types = [item["workflow_node_type"] for item in preview["node_summaries"]]
    assert "start" in node_types
    assert "llm" in node_types
    assert "parameter_extractor" in node_types
    assert "iteration_container" in node_types
    assert "end" in node_types
    iteration_node = next(
        item
        for item in preview["draft_graph"]["nodes"]
        if item["node_type"] == "iteration_container"
    )
    iteration_children = [
        item
        for item in preview["draft_graph"]["nodes"]
        if item.get("parent_id") == iteration_node["id"]
    ]
    assert len(iteration_children) == 1
    assert iteration_children[0]["node_type"] == "llm"
    _save_artifact("dify-storyteller-spec.json", preview["spec"])
    _save_artifact("dify-storyteller-generated-graph.json", preview["draft_graph"])
    _save_artifact("dify-storyteller-preview.json", preview)

    experience_response = client.post(
        f"/agentos/sop-import/sessions/{session_id}/experience",
        json={
            "inputs": {
                "input": "一个关于时间旅行者回到故乡、修复家族误解并重新理解选择意义的故事，六章，温暖克制的科幻风格。"
            }
        },
    )
    assert experience_response.status_code == 200, experience_response.get_data(as_text=True)
    assert experience_response.json["code"] == HttpCode.SUCCESS
    experience = experience_response.json["data"]
    _save_artifact("dify-storyteller-experience.json", experience)
    assert experience["status"] == "succeeded", experience
    assert experience["node_results"], experience

    confirmed_response = client.post(
        f"/agentos/sop-import/sessions/{session_id}/confirm",
        json={
            "name": f"Dify 故事生成复刻 {uuid4().hex[:8]}",
            "model_config": model_config,
        },
    )
    assert confirmed_response.status_code == 200, confirmed_response.get_data(as_text=True)
    assert confirmed_response.json["code"] == HttpCode.SUCCESS
    confirmed = confirmed_response.json["data"]
    workflow = db.session.get(Workflow, confirmed["workflow_id"])
    assert workflow is not None
    assert workflow.draft_graph == preview["draft_graph"]
    assert workflow.draft_graph["nodes"]
    _save_artifact(
        "dify-storyteller-confirmed-workflow.json",
        {
            "session_id": session_id,
            "confirmation": confirmed,
            "workflow_id": str(workflow.id),
            "draft_graph": workflow.draft_graph,
        },
    )
    app.config["BABEL_AGENT_OS_TASK_PROVIDER"] = previous_provider

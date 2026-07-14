#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Representative complex Dify workflow replications through Spec-to-Graph.

These are intentionally representative cases extracted from the community
DSL collection, not a one-to-one import test for every public workflow:

* deep research: plan -> structured list -> iteration -> template -> synthesis
* translation: conditional branches -> branch LLMs -> aggregation -> polish
* work-ticket-system: classifier -> four multi-node paths -> aggregation

The test uses the real Gemma 4 runtime and only interacts with the formal
SOP-import conversation, preview, experience, and confirmation routes.  It
never edits a generated Graph in the test body.
"""

import json
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from internal.model import UserRuntimeConfig, Workflow
from pkg.response import HttpCode


ARTIFACT_DIR = Path(__file__).resolve().parents[2] / "docs" / "tests" / "fixtures"


CASES = {
    "deep-research": {
        "source_text": """
目标：复刻社区 Dify Deep Research 工作流，根据一个研究主题生成有证据链的研究报告。
输入：用户提供一个研究主题、目标读者和期望报告风格。
输出：包含研究问题、逐项资料摘要、关键发现和结论的完整研究报告。
步骤：
1. 调用大模型制定研究计划，并输出按顺序排列的 research_questions 列表。
2. 使用参数提取节点从研究计划中提取 research_questions 数组。
3. 对 research_questions 逐项迭代，用代码节点执行检索结果清洗、去重和摘要整理。
4. 使用模板转换节点把各项摘要拼成统一的研究材料。
5. 调用大模型综合研究材料，输出完整研究报告并保留问题顺序。
约束：研究问题必须保持原顺序；没有可用资料时必须明确标记证据不足，不得伪造引用。
""".strip(),
        "experience_input": {
            "input": "研究主题：本地优先 AI 工作流平台如何保证生成结果可追溯；读者：工程团队；风格：技术研究报告。"
        },
        "expected_types": [
            "start",
            "llm",
            "parameter_extractor",
            "iteration_container",
            "template_transform",
            "end",
        ],
    },
    "translation": {
        "source_text": """
目标：复刻社区 Dify translation_workflow，根据目标语言和国家背景生成更自然的本地化翻译。
输入：用户提供原文、目标语言、国家信息和语气偏好。
输出：经过专家建议和最终润色的本地化翻译文本。
步骤：
1. 调用大模型把原文翻译成目标语言并生成初稿。
2. 使用条件分支判断：如果国家信息为空，走无国家背景的专家建议分支；否则走带国家背景的专家建议分支。
3. 无国家背景分支调用大模型生成通用语言专家建议。
4. 带国家背景分支调用大模型生成本地化语言专家建议。
5. 使用变量聚合器汇总两个分支的非空建议，选择可用的专家建议。
6. 调用大模型根据初稿和专家建议润色最终翻译。
约束：不能丢失原文事实；国家背景为空时不能虚构国家习惯；最终结果只输出翻译文本。
""".strip(),
        "experience_input": {
            "input": "原文：Please review the attached contract before Friday.；目标语言：中文；国家信息：；语气：专业、简洁。"
        },
        "expected_types": [
            "start",
            "llm",
            "ifelse",
            "llm",
            "llm",
            "variable_aggregator",
            "llm",
            "end",
        ],
    },
    "work-ticket-system": {
        "source_text": """
目标：复刻 Dify Marketplace 的 work ticket system，用于自动分流和处理客户工单。
输入：Webhook 提供工单编号、客户信息、主题和正文。
输出：包含分类、处理依据、回复草稿和工单状态的结构化结果。
步骤：
1. 使用代码节点清理 Webhook 字段，规范化工单主题和正文。
2. 使用问题分类器把工单分成退货类、账户类、产品类和其他类四个路径。
3. 退货类分支使用代码节点整理退货政策上下文。
4. 退货类分支调用大模型生成针对退货问题的回复草稿。
5. 账户类分支使用代码节点整理账户支持上下文。
6. 账户类分支调用大模型生成针对账户问题的回复草稿。
7. 产品类分支使用代码节点整理产品使用上下文。
8. 产品类分支调用大模型生成针对产品问题的回复草稿。
9. 其他类分支使用代码节点整理通用支持上下文。
10. 其他类分支调用大模型生成需要人工跟进的回复草稿。
11. 使用变量聚合器汇总四个路径中被选中的回复草稿。
12. 调用大模型生成最终工单摘要、回复和状态。
约束：本次复刻不绑定外部消息工具和真实知识库，搜索、政策整理和通知前的数据处理全部使用工作流代码节点表达；未命中明确分类时走其他类路径。
""".strip(),
        "experience_input": {
            "input": "工单号：T-1001；客户：李明；主题：退款申请；正文：购买的课程不符合预期，希望了解退款流程。"
        },
        "expected_types": [
            "start",
            "code",
            "question_classifier",
            "variable_aggregator",
            "llm",
            "end",
        ],
    },
}


def _save(name: str, payload: Any) -> None:
    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    (ARTIFACT_DIR / name).write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, default=str) + "\n",
        encoding="utf-8",
    )


def _answer(field: str, case_id: str) -> str:
    if field == "key_steps":
        if case_id == "deep-research":
            return "1. 调用大模型制定研究计划，并输出 research_questions 列表。\n2. 使用参数提取节点提取 research_questions 数组。\n3. 对 research_questions 逐项迭代，用代码节点清洗和摘要整理。\n4. 使用模板转换节点拼接研究材料。\n5. 调用大模型综合材料生成研究报告。"
        if case_id == "translation":
            return "1. 调用大模型生成翻译初稿。\n2. 使用条件分支判断国家信息是否为空。\n3. 无国家背景分支调用大模型生成通用专家建议。\n4. 带国家背景分支调用大模型生成本地化专家建议。\n5. 使用变量聚合器汇总两个分支的非空建议。\n6. 调用大模型润色最终翻译。"
        return "1. 使用代码节点清理 Webhook 字段，规范化工单主题和正文。\n2. 使用问题分类器把工单分成退货类、账户类、产品类和其他类四个路径。\n3. 退货类分支使用代码节点整理退货政策上下文。\n4. 退货类分支调用大模型生成针对退货问题的回复草稿。\n5. 账户类分支使用代码节点整理账户支持上下文。\n6. 账户类分支调用大模型生成针对账户问题的回复草稿。\n7. 产品类分支使用代码节点整理产品使用上下文。\n8. 产品类分支调用大模型生成针对产品问题的回复草稿。\n9. 其他类分支使用代码节点整理通用支持上下文。\n10. 其他类分支调用大模型生成需要人工跟进的回复草稿。\n11. 使用变量聚合器汇总四个路径中被选中的回复草稿。\n12. 调用大模型生成最终工单摘要、回复和状态。"
    if field == "external_tool_binding":
        return "不绑定外部工具；涉及搜索、清洗或资料处理的动作使用工作流内代码节点完成。"
    if field == "dataset_binding":
        return "不绑定外部知识库；本次代表性验收使用输入文本和代码节点验证编排能力。"
    if field == "output_delivery":
        return "由工作流 End 节点直接输出结构化结果；本次验收不发送 Webhook、不调用外部通知工具。"
    return "按原始需求执行，不增加未确认的外部依赖。"


@pytest.mark.parametrize("case_id", ["deep-research", "translation", "work-ticket-system"])
def test_representative_complex_dify_workflow_is_generated_by_real_spec_to_graph(
    app, db, test_account, client, case_id
):
    case = CASES[case_id]
    previous_provider = app.config.get("BABEL_AGENT_OS_TASK_PROVIDER")
    app.config["BABEL_AGENT_OS_TASK_PROVIDER"] = "local"
    runtime_config = UserRuntimeConfig(
        account_id=test_account.id,
        config_type="chat_model",
        display_name=f"Gemma 4 representative {case_id}",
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

    try:
        created = client.post(
            "/agentos/sop-import/sessions",
            json={
                "source_text": case["source_text"],
                "input_type": "sop",
                "model_config": model_config,
            },
        )
        assert created.status_code == 200, created.get_data(as_text=True)
        assert created.json["code"] == HttpCode.SUCCESS
        session = created.json["data"]
        session_id = session["session_id"]
        turns = []
        for _ in range(10):
            question = session.get("next_question")
            if not question:
                break
            replied = client.post(
                f"/agentos/sop-import/sessions/{session_id}/chat",
                json={"message": _answer(question.get("field", ""), case_id)},
            )
            assert replied.status_code == 200, replied.get_data(as_text=True)
            assert replied.json["code"] == HttpCode.SUCCESS
            session = replied.json["data"]
            turns.append({"question": question, "response": session})
        assert session["can_generate_preview"] is True, session
        _save(
            f"dify-representative-{case_id}-conversation.json",
            {"case": case_id, "source_text": case["source_text"], "turns": turns, "final_session": session},
        )

        preview_task = None
        for preview_attempt in range(1, 4):
            preview_response = client.post(
                f"/agentos/sop-import/sessions/{session_id}/preview"
            )
            assert preview_response.status_code == 200, preview_response.get_data(as_text=True)
            assert preview_response.json["code"] == HttpCode.SUCCESS
            preview_task = preview_response.json["data"]["preview_task"]
            _save(
                f"dify-representative-{case_id}-preview-task-attempt-{preview_attempt}.json",
                preview_task,
            )
            if preview_task["status"] == "completed":
                break
            questions = (
                preview_task.get("result", {})
                .get("preflight", {})
                .get("agent_questions", [])
            )
            assert questions, preview_task
            for question in questions:
                replied = client.post(
                    f"/agentos/sop-import/sessions/{session_id}/chat",
                    json={"message": _answer(question.get("field", ""), case_id)},
                )
                assert replied.status_code == 200, replied.get_data(as_text=True)
                assert replied.json["code"] == HttpCode.SUCCESS
                session = replied.json["data"]
        assert preview_task is not None
        _save(f"dify-representative-{case_id}-preview-task.json", preview_task)
        assert preview_task["status"] == "completed", preview_task
        preview = preview_task["result"]
        assert preview["validation_report"]["runnable"] is True, preview
        node_types = [item["workflow_node_type"] for item in preview["node_summaries"]]
        for expected_type in case["expected_types"]:
            assert expected_type in node_types, (case_id, node_types)
        if case_id == "translation":
            gate = next(item for item in preview["draft_graph"]["nodes"] if item["node_type"] == "ifelse")
            outgoing = [edge for edge in preview["draft_graph"]["edges"] if edge["source"] == gate["id"]]
            assert len(outgoing) == 2
            assert all(edge["source_handle_id"] for edge in outgoing)
            aggregator = next(
                item for item in preview["draft_graph"]["nodes"] if item["node_type"] == "variable_aggregator"
            )
            assert len([edge for edge in preview["draft_graph"]["edges"] if edge["target"] == aggregator["id"]]) == 2
        if case_id == "work-ticket-system":
            classifier = next(
                item for item in preview["draft_graph"]["nodes"]
                if item["node_type"] == "question_classifier"
            )
            outgoing = [
                edge for edge in preview["draft_graph"]["edges"]
                if edge["source"] == classifier["id"]
            ]
            assert len(outgoing) == 4
            assert all(edge["source_handle_id"] for edge in outgoing)
            assert len(classifier["classes"]) == 4
            aggregator = next(
                item for item in preview["draft_graph"]["nodes"]
                if item["node_type"] == "variable_aggregator"
            )
            merge_edges = [
                edge for edge in preview["draft_graph"]["edges"]
                if edge["target"] == aggregator["id"]
            ]
            assert len(merge_edges) == 4
            node_by_id = {node["id"]: node for node in preview["draft_graph"]["nodes"]}
            edges = preview["draft_graph"]["edges"]
            for branch_edge in outgoing:
                branch_code = node_by_id[branch_edge["target"]]
                assert branch_code["node_type"] == "code"
                branch_llm_edges = [
                    edge for edge in edges if edge["source"] == branch_code["id"]
                ]
                assert len(branch_llm_edges) == 1
                branch_llm = node_by_id[branch_llm_edges[0]["target"]]
                assert branch_llm["node_type"] == "llm"
                assert any(
                    edge["source"] == branch_llm["id"]
                    and edge["target"] == aggregator["id"]
                    for edge in edges
                )
        _save(f"dify-representative-{case_id}-preview.json", preview)
        _save(f"dify-representative-{case_id}-spec.json", preview["spec"])
        _save(f"dify-representative-{case_id}-graph.json", preview["draft_graph"])

        experience_response = client.post(
            f"/agentos/sop-import/sessions/{session_id}/experience",
            json={"inputs": case["experience_input"]},
        )
        assert experience_response.status_code == 200, experience_response.get_data(as_text=True)
        assert experience_response.json["code"] == HttpCode.SUCCESS
        experience = experience_response.json["data"]
        assert experience["status"] == "succeeded", experience
        _save(f"dify-representative-{case_id}-experience.json", experience)

        confirmed_response = client.post(
            f"/agentos/sop-import/sessions/{session_id}/confirm",
            json={"name": f"Dify 代表复杂样本 {case_id} {uuid4().hex[:8]}", "model_config": model_config},
        )
        assert confirmed_response.status_code == 200, confirmed_response.get_data(as_text=True)
        assert confirmed_response.json["code"] == HttpCode.SUCCESS
        confirmed = confirmed_response.json["data"]
        workflow = db.session.get(Workflow, confirmed["workflow_id"])
        assert workflow is not None
        assert workflow.draft_graph == preview["draft_graph"]
        _save(
            f"dify-representative-{case_id}-confirmed.json",
            {"confirmation": confirmed, "workflow_id": str(workflow.id), "draft_graph": workflow.draft_graph},
        )
    finally:
        app.config["BABEL_AGENT_OS_TASK_PROVIDER"] = previous_provider

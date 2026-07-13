#!/usr/bin/env python
# -*- coding: utf-8 -*-
from typing import Any

from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage

from internal.core.agentos.spec_to_graph_supervisor import STAGE_AGENT_NAMES, STAGE_ORDER
from internal.core.agentos.spec_to_graph_supervisor import SpecToGraphSupervisor


class ToolCallingFakeChatModel(FakeMessagesListChatModel):
    """Fake model that preserves scripted tool calls after DeepAgent binds tools."""

    def bind_tools(self, tools, *, tool_choice=None, **kwargs):
        return self


def test_deepagent_invokes_five_compiled_subagents_in_order():
    responses = []
    for index, stage in enumerate(STAGE_ORDER, start=1):
        responses.append(AIMessage(
            content="",
            tool_calls=[{
                "name": "task",
                "args": {
                    "description": f"执行 {stage} 受限阶段并返回结构化结果",
                    "subagent_type": STAGE_AGENT_NAMES[stage],
                },
                "id": f"call-{index}",
                "type": "tool_call",
            }],
        ))
    responses.append(AIMessage(content="五个受限阶段已完成。"))

    callbacks = {
        stage: _callback(stage)
        for stage in STAGE_ORDER
    }
    supervisor = SpecToGraphSupervisor(
        model=ToolCallingFakeChatModel(responses=responses),
        callbacks=callbacks,
        request_state={"input_type": "text"},
    )

    outcome = supervisor.run()

    assert outcome["status"] == "completed"
    assert outcome["retry_count"] == 0
    assert [item["stage"] for item in outcome["orchestration"]["trace"]] == list(STAGE_ORDER)
    assert [item["subagent"] for item in outcome["orchestration"]["trace"]] == [
        STAGE_AGENT_NAMES[stage] for stage in STAGE_ORDER
    ]


def test_supervisor_retry_resumes_from_first_unfinished_stage(monkeypatch):
    callback_counts = {stage: 0 for stage in STAGE_ORDER}

    def counted_callback(stage: str):
        def execute(context: dict[str, Any]) -> dict[str, Any]:
            del context
            callback_counts[stage] += 1
            result: dict[str, Any] = {"summary": f"{stage} completed"}
            if stage == "graph_validator":
                result.update({"passed": True, "blocking": False})
            return result

        return execute

    invocations = {"count": 0}

    def fail_after_two_stages(supervisor, _agent, _prompt):
        invocations["count"] += 1
        if invocations["count"] == 1:
            supervisor._invoke_stage("requirement")
            supervisor._invoke_stage("capability")
            raise RuntimeError("execution_detail 临时失败")
        assert [item["stage"] for item in supervisor.trace] == ["requirement", "capability"]
        supervisor._invoke_stages_directly()

    monkeypatch.setattr(SpecToGraphSupervisor, "_invoke_agent", fail_after_two_stages)
    supervisor = SpecToGraphSupervisor(
        model=ToolCallingFakeChatModel(responses=[AIMessage(content="unused")]),
        callbacks={stage: counted_callback(stage) for stage in STAGE_ORDER},
        request_state={"input_type": "text"},
    )

    outcome = supervisor.run()

    assert outcome["status"] == "completed"
    assert outcome["retry_count"] == 1
    assert callback_counts == {stage: 1 for stage in STAGE_ORDER}


def test_supervisor_emits_durable_stage_checkpoints_and_resumes(monkeypatch):
    events: list[tuple[str, str, list[str]]] = []

    def invoke_remaining(supervisor, _agent, _prompt):
        supervisor._invoke_stages_directly()

    monkeypatch.setattr(SpecToGraphSupervisor, "_invoke_agent", invoke_remaining)
    supervisor = SpecToGraphSupervisor(
        model=ToolCallingFakeChatModel(responses=[AIMessage(content="unused")]),
        callbacks={stage: _callback(stage) for stage in STAGE_ORDER},
        request_state={"input_type": "text"},
        stage_results={"requirement": {"summary": "restored"}},
        trace=[{
            "stage": "requirement",
            "subagent": STAGE_AGENT_NAMES["requirement"],
            "status": "completed",
        }],
        progress_callback=lambda stage, status, checkpoint: events.append((
            stage,
            status,
            [item["stage"] for item in checkpoint["trace"]],
        )),
    )

    outcome = supervisor.run()

    assert outcome["status"] == "completed"
    assert events[0] == ("capability", "running", ["requirement"])
    assert events[-1] == ("graph_validator", "completed", list(STAGE_ORDER))
    assert not any(stage == "requirement" for stage, _, _ in events)


def test_supervisor_returns_needs_repair_without_retrying_completed_graph():
    callbacks = {stage: _callback(stage) for stage in STAGE_ORDER}
    callbacks["graph_validator"] = lambda context: {
        "passed": False,
        "blocking": False,
        "runnable": False,
        "repairable": True,
        "status": "needs_repair",
        "summary": "存在需要重新生成的代码节点",
        "failed_node_ids": ["n_1"],
    }
    supervisor = SpecToGraphSupervisor(
        model=ToolCallingFakeChatModel(responses=[AIMessage(content="unused")]),
        callbacks=callbacks,
        request_state={"input_type": "text"},
    )
    supervisor._invoke_stages_directly()

    outcome = supervisor.run()

    assert outcome["status"] == "needs_repair"
    assert outcome["retry_count"] == 0
    assert outcome["orchestration"]["status"] == "needs_repair"
    assert outcome["orchestration"]["execution_plan"]["current_step"] == "repair_failed_nodes"


def _callback(stage: str):
    def execute(context: dict[str, Any]) -> dict[str, Any]:
        del context
        result: dict[str, Any] = {"summary": f"{stage} completed"}
        if stage == "graph_validator":
            result.update({"passed": True, "blocking": False})
        return result

    return execute

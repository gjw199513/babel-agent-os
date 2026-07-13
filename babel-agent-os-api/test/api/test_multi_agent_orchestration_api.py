#!/usr/bin/env python
# -*- coding: utf-8 -*-

import json
from types import SimpleNamespace

import pytest

from internal.service.chat_service_service import ChatServiceService
from internal.service.workflow_service import WorkflowService
from internal.core.file_extractor.file_extractor import FileExtractor
from internal.core.workflow.monitoring import AgentSeekMultiAgentEventAdapter
from internal.model import ChatService, UploadFile, WorkflowResult
from pkg.response import HttpCode
from scripts.seed_multi_agent_notebook_demo import TEST_CASES, assess_run_quality


def _create_published_chat_service(client, name: str = "pytest agent service") -> str:
    create_resp = client.post("/chat-services", json={
        "name": name,
        "icon": "https://example.com/agent.png",
        "description": "multi-agent reference test",
    })
    assert create_resp.json["code"] == HttpCode.SUCCESS
    chat_service_id = create_resp.json["data"]["id"]
    publish_resp = client.post(f"/chat-services/{chat_service_id}/publish")
    assert publish_resp.json["code"] == HttpCode.SUCCESS
    return chat_service_id


def _create_orchestration(client, mode: str = "workflow") -> tuple[str, dict]:
    create_resp = client.post(
        f"/agentos/multi-agent/templates/{mode}/create-orchestration",
        json={"name": f"pytest multi agent {mode}"},
    )
    assert create_resp.json["code"] == HttpCode.SUCCESS
    orchestration_id = create_resp.json["data"]["id"]
    detail_resp = client.get(f"/agentos/multi-agent/orchestrations/{orchestration_id}")
    assert detail_resp.json["code"] == HttpCode.SUCCESS
    return orchestration_id, detail_resp.json["data"]["draft_graph"]


def _bind_all_agents(graph: dict, chat_service_id: str) -> dict:
    for node in graph["nodes"]:
        if node.get("node_type") != "agent":
            continue
        node["chat_service_id"] = chat_service_id
        node.pop("chat_service_config_id", None)
        node.pop("chat_service_config_fingerprint", None)
    return graph


def _patch_multi_agent_runtime(
        monkeypatch,
        fake_run_agent_once,
        *,
        intent_answer: str = "INTENT_DECISION: ACCEPT\nREASON: 任务符合当前编排范围。",
):
    """非流式编排也会预准备真实 Agent；测试统一替换该运行入口。"""
    def fake_prepare(self, bound_id, account, **kwargs):
        return {"chat_service_id": str(bound_id), "source_app": {"id": str(bound_id)}}

    def fake_run_prepared(runtime, query, **kwargs):
        if "INTENT_DECISION" in query:
            return {
                "status": "normal",
                "answer": intent_answer,
                "error": "",
                "agent_thoughts": [],
                "source_app": runtime["source_app"],
                "metrics": {},
            }
        return fake_run_agent_once(
            None,
            runtime["chat_service_id"],
            None,
            query,
            use_debug_memory=False,
            require_published=True,
        )

    monkeypatch.setattr(ChatServiceService, "prepare_chat_service_agent_runtime", fake_prepare)
    monkeypatch.setattr(
        ChatServiceService,
        "run_prepared_chat_service_agent_once",
        staticmethod(fake_run_prepared),
    )


def test_multi_agent_agentseek_waiting_event_is_stable_for_ui_folding():
    event = AgentSeekMultiAgentEventAdapter.agent_waiting(
        "workflow",
        {"id": "agent-1", "title": "调研 Agent", "node_type": "agent"},
    )

    assert event["event"] == "agent_progress"
    assert event["stage"] == "waiting"
    assert event["raw_event"] == "heartbeat"
    assert event["status"] == "running"
    assert event["summary"] == "仍在执行，尚未收到新的内部事件"


def test_chat_service_list_can_filter_published_bindings(client):
    draft_resp = client.post("/chat-services", json={
        "name": "pytest draft binding service",
        "icon": "https://example.com/draft-agent.png",
        "description": "must not appear in published bindings",
    })
    assert draft_resp.json["code"] == HttpCode.SUCCESS
    draft_chat_service_id = draft_resp.json["data"]["id"]
    published_chat_service_id = _create_published_chat_service(client, "pytest published binding service")

    list_resp = client.get("/chat-services", query_string={
        "current_page": 1,
        "page_size": 50,
        "search_word": "",
        "status": "published",
    })

    assert list_resp.json["code"] == HttpCode.SUCCESS
    listed_ids = {item["id"] for item in list_resp.json["data"]["list"]}
    assert published_chat_service_id in listed_ids
    assert draft_chat_service_id not in listed_ids
    assert all(item["status"] == "published" for item in list_resp.json["data"]["list"])

    invalid_status_resp = client.get("/chat-services", query_string={
        "current_page": 1,
        "page_size": 50,
        "status": "archived",
    })
    assert invalid_status_resp.json["code"] == HttpCode.VALIDATE_ERROR


def test_multi_agent_templates_and_unbound_draft_gate(client):
    templates_resp = client.get("/agentos/multi-agent/templates")
    assert templates_resp.status_code == 200
    assert templates_resp.json["code"] == HttpCode.SUCCESS
    modes = {item["mode"] for item in templates_resp.json["data"]}
    assert modes == {"workflow", "supervisor", "hierarchical", "swarm"}

    for mode in sorted(modes):
        orchestration_id, graph = _create_orchestration(client, mode)
        assert [node for node in graph["nodes"] if node.get("node_type") == "agent"]
        assert graph["schema_version"] == 2
        assert graph["mode"] == mode
        assert graph["mode_config"]
        agent_nodes = [node for node in graph["nodes"] if node.get("node_type") == "agent"]
        agent_roles = {node.get("agent_role") for node in agent_nodes}
        if mode == "workflow":
            assert agent_roles == {"agent"}
        elif mode == "supervisor":
            assert agent_roles == {"supervisor", "subagent"}
            assert sum(node.get("agent_role") == "supervisor" for node in agent_nodes) == 1
        elif mode == "hierarchical":
            assert agent_roles == {"supervisor", "member"}
            assert sum(node.get("agent_role") == "supervisor" for node in agent_nodes) == 1
        else:
            assert agent_roles == {"entry", "peer"}
            assert sum(node.get("agent_role") == "entry" for node in agent_nodes) == 1
        expected_relation = {
            "workflow": "workflow_flow",
            "supervisor": "supervisor_member",
            "hierarchical": "hierarchy_parent",
            "swarm": "handoff",
        }[mode]
        assert {edge["relation_type"] for edge in graph["edges"]} == {expected_relation}
        if mode == "swarm":
            assert len(graph["edges"]) == len(agent_nodes) * (len(agent_nodes) - 1)
            assert graph["mode_config"]["handoff_budget"] == 25

        save_resp = client.post(
            f"/agentos/multi-agent/orchestrations/{orchestration_id}/draft-graph",
            json={"graph": graph},
        )
        assert save_resp.json["code"] == HttpCode.SUCCESS

        run_resp = client.post(
            f"/agentos/multi-agent/orchestrations/{orchestration_id}/run",
            json={"task": f"run {mode}"},
        )
        assert run_resp.json["code"] == HttpCode.VALIDATE_ERROR
        assert run_resp.json["data"]["error_type"] == "multi_agent_unbound_chat_services"


@pytest.mark.parametrize("endpoint", ["run", "run/stream"])
@pytest.mark.parametrize("payload", [{}, {"task": "   "}, {"query": ""}, {"topic": None}])
def test_multi_agent_run_requires_explicit_user_task(client, endpoint, payload):
    """运行入口不能以演示提示词替代用户的真实任务。"""
    orchestration_id, _ = _create_orchestration(client, "workflow")

    run_resp = client.post(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/{endpoint}",
        json=payload,
    )

    assert run_resp.json["code"] == HttpCode.VALIDATE_ERROR
    assert "运行输入不能为空" in run_resp.json["message"]


def test_bound_service_is_locked_copied_versioned_and_unlocked(client, monkeypatch):
    chat_service_id = _create_published_chat_service(client)
    draft_only_resp = client.post(
        f"/chat-services/{chat_service_id}/draft-chat-service-config",
        json={"opening_statement": "draft-only change"},
    )
    assert draft_only_resp.json["code"] == HttpCode.SUCCESS
    orchestration_id, graph = _create_orchestration(client)
    bound_graph = _bind_all_agents(graph, chat_service_id)

    preview_resp = client.post(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/draft-graph/preview",
        json={"graph": bound_graph},
    )
    assert preview_resp.json["code"] == HttpCode.SUCCESS
    assert preview_resp.json["data"]["requires_confirmation"] is False
    assert preview_resp.json["data"]["binding_changes"]

    save_resp = client.post(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/draft-graph",
        json={"graph": bound_graph},
    )
    assert save_resp.json["code"] == HttpCode.SUCCESS
    assert save_resp.json["data"]["version_number"] == 2
    assert save_resp.json["data"]["graph_version_id"]
    versions_resp = client.get(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/versions",
        query_string={"current_page": 1, "page_size": 20},
    )
    assert versions_resp.json["code"] == HttpCode.SUCCESS
    assert [item["version_number"] for item in versions_resp.json["data"]["list"]] == [2, 1]

    service_resp = client.get(f"/chat-services/{chat_service_id}")
    service_data = service_resp.json["data"]
    assert service_data["is_agent_orchestration_locked"] is True
    assert service_data["agent_orchestration_reference_count"] == len([
        node for node in bound_graph["nodes"] if node.get("node_type") == "agent"
    ])
    assert service_data["agent_orchestration_references"][0]["orchestration_id"] == orchestration_id

    update_resp = client.post(
        f"/chat-services/{chat_service_id}",
        json={
            "name": "should be rejected",
            "icon": "https://example.com/agent.png",
            "description": "locked",
        },
    )
    assert update_resp.json["code"] == HttpCode.FAIL
    assert update_resp.json["data"]["error_type"] == "chat_service_referenced_by_agent_orchestration"

    draft_update_resp = client.post(
        f"/chat-services/{chat_service_id}/draft-chat-service-config",
        json={"opening_statement": "should be rejected"},
    )
    assert draft_update_resp.json["code"] == HttpCode.FAIL
    assert draft_update_resp.json["data"]["error_type"] == "chat_service_referenced_by_agent_orchestration"

    cancel_publish_resp = client.post(f"/chat-services/{chat_service_id}/cancel-publish")
    assert cancel_publish_resp.json["code"] == HttpCode.FAIL
    assert cancel_publish_resp.json["data"]["error_type"] == "chat_service_referenced_by_agent_orchestration"

    channel_update_resp = client.post(
        f"/platform/{chat_service_id}/channels/slack/config",
        json={"config": {"bot_token": "x", "signing_secret": "y"}, "enabled": False},
    )
    assert channel_update_resp.json["code"] == HttpCode.FAIL
    assert channel_update_resp.json["data"]["error_type"] == "chat_service_referenced_by_agent_orchestration"

    copy_resp = client.post(f"/chat-services/{chat_service_id}/copy")
    assert copy_resp.json["code"] == HttpCode.SUCCESS
    copied_chat_service_id = copy_resp.json["data"]["id"]
    copied_resp = client.get(f"/chat-services/{copied_chat_service_id}")
    assert copied_resp.json["data"]["status"] == "draft"
    assert copied_resp.json["data"]["is_agent_orchestration_locked"] is False
    copied_draft_resp = client.get(
        f"/chat-services/{copied_chat_service_id}/draft-chat-service-config"
    )
    assert copied_draft_resp.json["data"]["opening_statement"] != "draft-only change"

    def fake_run_agent_once(self, bound_id, account, query, **kwargs):
        assert str(bound_id) == chat_service_id
        assert kwargs["require_published"] is True
        assert kwargs["use_debug_memory"] is False
        return {
            "status": "normal",
            "answer": f"done: {query[:20]}",
            "error": "",
            "agent_thoughts": [],
            "source_app": {"id": chat_service_id, "name": "pytest agent service"},
            "metrics": {"tool_calls": 0, "total_token_count": 1, "total_price": 0},
        }

    _patch_multi_agent_runtime(monkeypatch, fake_run_agent_once)
    run_resp = client.post(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/run",
        json={"task": "verify bound run"},
    )
    assert run_resp.json["code"] == HttpCode.SUCCESS
    assert run_resp.json["data"]["status"] == "succeeded"

    delete_resp = client.post(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/delete"
    )
    assert delete_resp.json["code"] == HttpCode.SUCCESS
    unlocked_resp = client.get(f"/chat-services/{chat_service_id}")
    assert unlocked_resp.json["data"]["is_agent_orchestration_locked"] is False


def test_replacing_bound_service_requires_diff_confirmation(client):
    first_chat_service_id = _create_published_chat_service(client, "pytest agent service one")
    next_chat_service_id = _create_published_chat_service(client, "pytest agent service two")
    orchestration_id, graph = _create_orchestration(client)

    first_graph = _bind_all_agents(graph, first_chat_service_id)
    first_save_resp = client.post(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/draft-graph",
        json={"graph": first_graph},
    )
    assert first_save_resp.json["code"] == HttpCode.SUCCESS

    detail_resp = client.get(f"/agentos/multi-agent/orchestrations/{orchestration_id}")
    replacement_graph = detail_resp.json["data"]["draft_graph"]
    first_agent = next(node for node in replacement_graph["nodes"] if node.get("node_type") == "agent")
    first_agent["chat_service_id"] = next_chat_service_id
    first_agent.pop("chat_service_config_id", None)
    first_agent.pop("chat_service_config_fingerprint", None)

    rejected_resp = client.post(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/draft-graph",
        json={"graph": replacement_graph},
    )
    assert rejected_resp.json["code"] == HttpCode.VALIDATE_ERROR
    assert rejected_resp.json["data"]["error_type"] == "multi_agent_binding_replacement_confirmation_required"

    confirmed_resp = client.post(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/draft-graph",
        json={"graph": replacement_graph, "confirm_binding_replacement": True},
    )
    assert confirmed_resp.json["code"] == HttpCode.SUCCESS
    assert confirmed_resp.json["data"]["version_number"] == 3


@pytest.mark.parametrize("mode", ["workflow", "supervisor", "hierarchical", "swarm"])
def test_four_modes_can_view_and_rollback_graph_versions(client, mode: str):
    chat_service_id = _create_published_chat_service(client, f"pytest {mode} version service")
    orchestration_id, graph = _create_orchestration(client, mode)
    bound_graph = _bind_all_agents(graph, chat_service_id)
    save_resp = client.post(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/draft-graph",
        json={"graph": bound_graph},
    )
    assert save_resp.json["code"] == HttpCode.SUCCESS
    assert save_resp.json["data"]["version_number"] == 2

    versions_resp = client.get(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/versions",
        query_string={"current_page": 1, "page_size": 20},
    )
    versions = versions_resp.json["data"]["list"]
    assert [item["version_number"] for item in versions] == [2, 1]
    assert all(item["created_at"] > 0 for item in versions)

    initial_version_id = versions[-1]["id"]
    detail_resp = client.get(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/versions/{initial_version_id}"
    )
    assert detail_resp.json["code"] == HttpCode.SUCCESS
    assert detail_resp.json["data"]["graph"]["mode"] == mode

    rollback_resp = client.post(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/versions/{initial_version_id}/rollback",
        json={},
    )
    assert rollback_resp.json["code"] == HttpCode.SUCCESS
    rollback_version = rollback_resp.json["data"]
    assert rollback_version["version_number"] == 3
    assert rollback_version["source"] == "rollback"
    assert rollback_version["related_context"]["rollback_from_version_number"] == 1

    orchestration_resp = client.get(f"/agentos/multi-agent/orchestrations/{orchestration_id}")
    restored_graph = orchestration_resp.json["data"]["draft_graph"]
    assert restored_graph["mode"] == mode
    assert all(
        not node.get("chat_service_id")
        for node in restored_graph["nodes"]
        if node.get("node_type") == "agent"
    )


@pytest.mark.parametrize(
    ("mode", "expected_event_types", "minimum_calls"),
    [
        ("workflow", {"dispatch", "final_output"}, 3),
        ("supervisor", {"dispatch", "return", "final_output"}, 3),
        ("hierarchical", {"dispatch", "return", "final_output"}, 7),
        ("swarm", {"final_output"}, 1),
    ],
)
def test_runnable_modes_use_distinct_langgraph_execution_semantics(
        client,
        db,
        monkeypatch,
        mode: str,
        expected_event_types: set[str],
        minimum_calls: int,
):
    chat_service_id = _create_published_chat_service(client, f"pytest {mode} runtime agent")
    orchestration_id, graph = _create_orchestration(client, mode)
    bound_graph = _bind_all_agents(graph, chat_service_id)
    save_resp = client.post(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/draft-graph",
        json={"graph": bound_graph},
    )
    assert save_resp.json["code"] == HttpCode.SUCCESS

    calls: list[str] = []

    def fake_run_agent_once(self, bound_id, account, query, **kwargs):
        calls.append(query)
        return {
            "status": "normal",
            "answer": f"agent output {len(calls)}",
            "error": "",
            "agent_thoughts": [],
            "source_app": {"id": chat_service_id, "name": f"pytest {mode} runtime agent"},
            "metrics": {"tool_calls": 0, "total_token_count": 1, "total_price": 0},
        }

    _patch_multi_agent_runtime(monkeypatch, fake_run_agent_once)
    run_resp = client.post(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/run",
        json={"task": f"verify {mode} semantics"},
    )
    assert run_resp.json["code"] == HttpCode.SUCCESS
    trace = run_resp.json["data"]
    assert trace["status"] == "succeeded"
    assert trace["mode"] == mode
    assert trace["graph_version_number"] == 2
    assert trace["graph_version_id"]
    assert trace["executed_at"] > 0
    assert len(calls) >= minimum_calls
    assert expected_event_types <= {event["event_type"] for event in trace["events"]}
    assert len(trace["agents"]) == len([
        node for node in graph["nodes"] if node.get("node_type") == "agent"
    ])

    workflow_result = db.session.query(WorkflowResult).filter(
        WorkflowResult.id == trace["workflow_result_id"]
    ).one()
    legacy_state = dict(workflow_result.state)
    legacy_state.pop("graph_version_id", None)
    legacy_state.pop("graph_version_number", None)
    workflow_result.state = legacy_state
    db.session.flush()

    persisted_trace_resp = client.get(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/trace"
    )
    assert persisted_trace_resp.json["code"] == HttpCode.SUCCESS
    persisted_trace = persisted_trace_resp.json["data"]
    assert persisted_trace["graph_version_number"] == 2
    assert persisted_trace["graph_version_id"] == trace["graph_version_id"]
    expected_flow_events = expected_event_types & {"dispatch", "handoff", "return", "final_output"}
    assert expected_flow_events <= {
        event["event_type"] for event in persisted_trace["data_flow"]
    }


def test_workflow_streams_agentseek_node_progress(client, monkeypatch):
    chat_service_id = _create_published_chat_service(client, "pytest streaming runtime agent")
    orchestration_id, graph = _create_orchestration(client, "workflow")
    bound_graph = _bind_all_agents(graph, chat_service_id)
    save_resp = client.post(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/draft-graph",
        json={"graph": bound_graph},
    )
    assert save_resp.json["code"] == HttpCode.SUCCESS

    def fake_prepare(self, bound_id, account, **kwargs):
        return {"chat_service_id": str(bound_id), "source_app": {"id": str(bound_id)}}

    def fake_run_prepared(runtime, query, **kwargs):
        if "INTENT_DECISION" in query:
            return {
                "status": "normal",
                "answer": "INTENT_DECISION: ACCEPT\nREASON: 流式测试任务符合当前编排。",
                "error": "",
                "agent_thoughts": [],
                "source_app": runtime["source_app"],
                "metrics": {"tool_calls": 0, "total_token_count": 1, "total_price": 0},
            }
        event_listener = kwargs.get("event_listener")
        if event_listener:
            event_listener({
                "event": "agent_action",
                "tool": "tavily_search",
                "tool_input": {"query": "streaming progress"},
                "latency": 0.1,
            })
            event_listener({
                "event": "ping",
                "latency": 0,
            })
        return {
            "status": "normal",
            "answer": f"streamed output for {runtime['chat_service_id']}",
            "error": "",
            "agent_thoughts": [],
            "source_app": runtime["source_app"],
            "metrics": {"tool_calls": 0, "total_token_count": 1, "total_price": 0},
        }

    monkeypatch.setattr(ChatServiceService, "prepare_chat_service_agent_runtime", fake_prepare)
    monkeypatch.setattr(
        ChatServiceService,
        "run_prepared_chat_service_agent_once",
        staticmethod(fake_run_prepared),
    )

    response = client.post(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/run/stream",
        json={"task": "verify streaming progress"},
    )
    assert response.status_code == 200
    assert response.mimetype == "text/event-stream"
    payloads = [
        json.loads(line.removeprefix("data:"))
        for line in response.get_data(as_text=True).splitlines()
        if line.startswith("data:")
    ]
    assert payloads[0]["event"] == "run_started"
    assert payloads[0]["collector"] == "agentseek"
    assert payloads[-1]["event"] == "run_completed"
    assert payloads[-1]["trace"]["status"] == "succeeded"
    assert len([item for item in payloads if item["event"] == "node_started"]) == 3
    completed = [item for item in payloads if item["event"] == "node_completed"]
    assert len(completed) == 3
    assert all(item["summary"].startswith("streamed output") for item in completed)
    progress_events = [item for item in payloads if item["event"] == "agent_progress"]
    assert len(progress_events) == 6
    assert {item["stage"] for item in progress_events} == {"tool", "waiting"}
    trace_events = payloads[-1]["trace"]["events"]
    assert any(item.get("event") == "agent_progress" for item in trace_events)


def test_swarm_handoff_and_budget_are_traceable(client, monkeypatch):
    chat_service_id = _create_published_chat_service(client, "pytest swarm handoff agent")
    orchestration_id, graph = _create_orchestration(client, "swarm")
    bound_graph = _bind_all_agents(graph, chat_service_id)
    save_resp = client.post(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/draft-graph",
        json={"graph": bound_graph},
    )
    assert save_resp.json["code"] == HttpCode.SUCCESS
    agent_ids = [node["id"] for node in graph["nodes"] if node.get("node_type") == "agent"]
    calls = 0

    def fake_run_agent_once(self, bound_id, account, query, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 1:
            answer = f"HANDOFF: {agent_ids[1]}\n已完成分诊，需要业务专员继续处理。"
        else:
            answer = "已完成业务处理，以下是给用户的最终结论。"
        return {
            "status": "normal",
            "answer": answer,
            "error": "",
            "agent_thoughts": [],
            "source_app": {"id": chat_service_id, "name": "pytest swarm handoff agent"},
            "metrics": {"tool_calls": 0, "total_token_count": 1, "total_price": 0},
        }

    _patch_multi_agent_runtime(monkeypatch, fake_run_agent_once)
    run_resp = client.post(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/run",
        json={"task": "处理一项清晰的售后请求"},
    )
    assert run_resp.json["code"] == HttpCode.SUCCESS
    trace = run_resp.json["data"]
    assert trace["status"] == "succeeded"
    assert trace["termination_reason"] == "active_agent_completed"
    assert trace["final_result"]["summary"] == "已完成业务处理，以下是给用户的最终结论。"
    assert any(event["event_type"] == "handoff" for event in trace["events"])
    assert any(event["event_type"] == "result_recorded" for event in trace["events"])


def test_mode_adaptive_demo_cases_are_unique_and_have_quality_gates():
    assert len(TEST_CASES) == 12
    assert {case["mode"] for case in TEST_CASES} == {"workflow", "supervisor", "hierarchical", "swarm"}
    assert len({case["id"] for case in TEST_CASES}) == len(TEST_CASES)
    assert all(case["fit_reason"] for case in TEST_CASES)
    assert {
        mode: sum(case["mode"] == mode for case in TEST_CASES)
        for mode in {"workflow", "supervisor", "hierarchical", "swarm"}
    } == {"workflow": 3, "supervisor": 3, "hierarchical": 3, "swarm": 3}

    trace = {
        "status": "succeeded",
        "events": [
            {"event_type": "agent_started"},
            {"event_type": "agent_output"},
            {"event_type": "dispatch"},
            {"event_type": "dispatch"},
            {"event_type": "final_output"},
            {"event_type": "terminated"},
        ],
        "agents": [
            {"status": "succeeded", "tool_calls": 1},
            {"status": "succeeded", "tool_calls": 0},
            {"status": "succeeded", "tool_calls": 0},
        ],
    }
    quality = assess_run_quality("workflow", trace, expected_agent_count=3)
    assert quality["execution_semantics_passed"] is True
    assert quality["capability_execution_observed"] is True

    trace["agents"][0]["tool_calls"] = 0
    quality_without_tool_evidence = assess_run_quality("workflow", trace, expected_agent_count=3)
    assert quality_without_tool_evidence["execution_semantics_passed"] is True
    assert quality_without_tool_evidence["capability_execution_observed"] is False


def test_multi_agent_document_input_is_extracted_and_traced(client, db, monkeypatch):
    chat_service_id = _create_published_chat_service(client, "pytest document input service")
    account_id = db.session.query(ChatService).filter(ChatService.id == chat_service_id).one().account_id
    upload_file = UploadFile(
        account_id=account_id,
        name="采购合同.docx",
        key="pytest/multi-agent/procurement-contract.docx",
        size=1024,
        extension="docx",
        mime_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        hash="pytest-contract",
    )
    db.session.add(upload_file)
    db.session.flush()
    orchestration_id, graph = _create_orchestration(client, "workflow")
    graph["input_config"] = {
        "title": "合同文档",
        "description": "上传合同，输出风险审查结论。",
        "instruction": "请审查附件合同并输出风险审查结论。",
        "task_required": False,
        "document_enabled": True,
        "document_required": True,
    }
    save_resp = client.post(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/draft-graph",
        json={"graph": _bind_all_agents(graph, chat_service_id)},
    )
    assert save_resp.json["code"] == HttpCode.SUCCESS

    monkeypatch.setattr(
        FileExtractor,
        "load",
        lambda self, file, **kwargs: "甲方应在 30 日内付款；违约金为合同金额的 20%。",
    )
    calls: list[str] = []

    def fake_run_agent_once(self, bound_id, account, query, **kwargs):
        calls.append(query)
        return {
            "status": "normal",
            "answer": "合同审查已完成：付款期限与违约金条款存在风险。",
            "error": "",
            "agent_thoughts": [],
            "source_app": {"id": chat_service_id, "name": "pytest document input service"},
            "metrics": {},
        }

    _patch_multi_agent_runtime(monkeypatch, fake_run_agent_once)
    run_resp = client.post(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/run",
        json={"attachments": [{"file_key": upload_file.key}]},
    )
    assert run_resp.json["code"] == HttpCode.SUCCESS
    trace = run_resp.json["data"]
    assert trace["run_inputs"]["task"] == ""
    assert trace["run_inputs"]["attachments"][0]["name"] == "采购合同.docx"
    assert "违约金为合同金额的 20%" in calls[0]

    workflow_result = db.session.query(WorkflowResult).filter(
        WorkflowResult.id == trace["workflow_result_id"]
    ).one()
    assert workflow_result.state["run_inputs"]["attachments"][0]["file_key"] == upload_file.key


def test_multi_agent_document_input_rejects_missing_required_attachment(client):
    orchestration_id, graph = _create_orchestration(client, "workflow")
    graph["input_config"] = {
        "instruction": "请审查上传的合同。",
        "task_required": False,
        "document_enabled": True,
        "document_required": True,
    }
    save_resp = client.post(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/draft-graph",
        json={"graph": graph},
    )
    assert save_resp.json["code"] == HttpCode.SUCCESS
    run_resp = client.post(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/run",
        json={},
    )
    assert run_resp.json["code"] == HttpCode.VALIDATE_ERROR
    assert "请上传任务所需的文档附件" in run_resp.json["message"]


def test_multi_agent_intent_gate_rejects_without_starting_business_agents(client, monkeypatch):
    """不匹配的任务应在入口终止，不能耗时派发给后续 Agent。"""
    chat_service_id = _create_published_chat_service(client, "pytest intent gate service")
    orchestration_id, graph = _create_orchestration(client, "workflow")
    graph["input_config"] = {
        **graph["input_config"],
        "intent_enabled": True,
        "intent_description": "仅处理销售数据分析与销售经营报告任务。",
        "intent_rejection_message": "当前编排只用于销售分析。",
    }
    save_resp = client.post(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/draft-graph",
        json={"graph": _bind_all_agents(graph, chat_service_id)},
    )
    assert save_resp.json["code"] == HttpCode.SUCCESS
    business_calls: list[str] = []

    def fake_run_agent_once(self, bound_id, account, query, **kwargs):
        business_calls.append(query)
        return {
            "status": "normal",
            "answer": "不应执行到这里。",
            "error": "",
            "agent_thoughts": [],
            "source_app": {"id": chat_service_id},
            "metrics": {},
        }

    _patch_multi_agent_runtime(
        monkeypatch,
        fake_run_agent_once,
        intent_answer="INTENT_DECISION: REJECT\nREASON: 用户要求写一首诗，不属于销售数据分析。",
    )
    run_resp = client.post(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/run",
        json={"task": "请写一首关于夏天的诗。"},
    )
    assert run_resp.json["code"] == HttpCode.SUCCESS
    trace = run_resp.json["data"]
    assert trace["status"] == "rejected"
    assert trace["termination_reason"] == "intent_rejected"
    assert trace["agents"] == []
    assert trace["run_inputs"]["intent_recognition"]["decision"] == "rejected"
    assert "销售数据分析" in trace["final_result"]["delivery_reason"]
    assert any(event["event_type"] == "intent_checked" for event in trace["events"])
    assert business_calls == []


@pytest.mark.parametrize("mode", ["workflow", "supervisor", "hierarchical", "swarm"])
def test_every_multi_agent_mode_enables_intent_gate_by_default(client, monkeypatch, mode: str):
    """四种模式都必须默认先过意图闸门，不能因历史字段缺失变成通用 Agent。"""
    chat_service_id = _create_published_chat_service(client, f"pytest default intent {mode}")
    orchestration_id, graph = _create_orchestration(client, mode)
    assert graph["input_config"]["intent_enabled"] is True
    assert graph["input_config"]["intent_description"]

    _patch_multi_agent_runtime(
        monkeypatch,
        lambda *args, **kwargs: pytest.fail("意图拒绝时不应执行业务 Agent"),
        intent_answer="INTENT_DECISION: REJECT\nREASON: 用户任务不属于当前模式的处理范围。",
    )
    save_resp = client.post(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/draft-graph",
        json={"graph": _bind_all_agents(graph, chat_service_id)},
    )
    assert save_resp.json["code"] == HttpCode.SUCCESS

    run_resp = client.post(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/run",
        json={"task": "请写一篇小学春游作文。"},
    )
    assert run_resp.json["code"] == HttpCode.SUCCESS
    trace = run_resp.json["data"]
    assert trace["status"] == "rejected"
    assert trace["termination_reason"] == "intent_rejected"
    assert trace["agents"] == []
    assert trace["run_inputs"]["intent_recognition"]["decision"] == "rejected"


@pytest.mark.parametrize("mode", ["workflow", "supervisor", "hierarchical", "swarm"])
def test_every_multi_agent_mode_can_explicitly_disable_intent_gate(client, monkeypatch, mode: str):
    """关闭是显式例外；关闭后不再调用意图判断，直接进入该模式业务图。"""
    chat_service_id = _create_published_chat_service(client, f"pytest disabled intent {mode}")
    orchestration_id, graph = _create_orchestration(client, mode)
    graph["input_config"] = {**graph["input_config"], "intent_enabled": False}
    business_calls: list[str] = []

    def fake_run_agent_once(*args, **kwargs):
        business_calls.append(str(args[3]))
        return {
            "status": "normal",
            "answer": "这是已完成的业务交付结果。",
            "error": "",
            "agent_thoughts": [],
            "source_app": {"id": chat_service_id},
            "metrics": {},
        }

    _patch_multi_agent_runtime(monkeypatch, fake_run_agent_once)
    save_resp = client.post(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/draft-graph",
        json={"graph": _bind_all_agents(graph, chat_service_id)},
    )
    assert save_resp.json["code"] == HttpCode.SUCCESS

    run_resp = client.post(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/run",
        json={"task": "这是用户明确提交的任务。"},
    )
    assert run_resp.json["code"] == HttpCode.SUCCESS
    trace = run_resp.json["data"]
    assert trace["run_inputs"]["intent_recognition"]["decision"] == "skipped"
    assert business_calls


def test_multi_agent_intent_gate_accepts_then_runs_business_graph(client, monkeypatch):
    chat_service_id = _create_published_chat_service(client, "pytest accepted intent service")
    orchestration_id, graph = _create_orchestration(client, "workflow")
    graph["input_config"] = {
        **graph["input_config"],
        "intent_enabled": True,
        "intent_description": "仅处理销售数据分析与销售经营报告任务。",
    }
    save_resp = client.post(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/draft-graph",
        json={"graph": _bind_all_agents(graph, chat_service_id)},
    )
    assert save_resp.json["code"] == HttpCode.SUCCESS
    business_calls: list[str] = []

    def fake_run_agent_once(self, bound_id, account, query, **kwargs):
        business_calls.append(query)
        return {
            "status": "normal",
            "answer": "销售分析结论：华东区收入增长 12%，建议跟进渠道复购。",
            "error": "",
            "agent_thoughts": [],
            "source_app": {"id": chat_service_id},
            "metrics": {},
        }

    _patch_multi_agent_runtime(monkeypatch, fake_run_agent_once)
    run_resp = client.post(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/run",
        json={"task": "分析华东区上半年销售数据，输出增长来源和下季度建议。"},
    )
    assert run_resp.json["code"] == HttpCode.SUCCESS
    trace = run_resp.json["data"]
    assert trace["status"] == "succeeded"
    assert trace["run_inputs"]["intent_recognition"]["decision"] == "accepted"
    assert len(business_calls) == 3
    assert any(event["event_type"] == "intent_checked" for event in trace["events"])


@pytest.mark.parametrize("mode", ["workflow", "supervisor", "hierarchical", "swarm"])
def test_multi_agent_intent_gate_stream_returns_rejection_trace(client, monkeypatch, mode: str):
    chat_service_id = _create_published_chat_service(client, f"pytest streamed intent {mode}")
    orchestration_id, graph = _create_orchestration(client, mode)
    graph["input_config"] = {
        **graph["input_config"],
        "intent_enabled": True,
        "intent_description": "仅处理销售数据分析与销售经营报告任务。",
    }
    save_resp = client.post(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/draft-graph",
        json={"graph": _bind_all_agents(graph, chat_service_id)},
    )
    assert save_resp.json["code"] == HttpCode.SUCCESS

    _patch_multi_agent_runtime(
        monkeypatch,
        lambda *args, **kwargs: pytest.fail("不匹配的任务不应执行业务 Agent"),
        intent_answer="INTENT_DECISION: REJECT\nREASON: 这是诗歌创作任务，不属于销售数据分析。",
    )
    response = client.post(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/run/stream",
        json={"task": "请写一首关于夏天的诗。"},
    )
    assert response.status_code == 200
    payloads = [
        json.loads(line.removeprefix("data:"))
        for line in response.get_data(as_text=True).splitlines()
        if line.startswith("data:")
    ]
    assert [item["event"] for item in payloads] == [
        "run_started", "intent_check_started", "intent_checked", "run_completed",
    ]
    assert payloads[1]["status"] == "running"
    assert payloads[2]["status"] == "rejected"
    assert payloads[-1]["trace"]["status"] == "rejected"
    assert payloads[-1]["trace"]["agents"] == []


def test_multi_agent_intent_gate_requires_scope_description_when_enabled(client):
    orchestration_id, graph = _create_orchestration(client, "workflow")
    graph["input_config"] = {
        **graph["input_config"],
        "intent_enabled": True,
        "intent_description": "",
    }
    save_resp = client.post(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/draft-graph",
        json={"graph": graph},
    )
    assert save_resp.json["code"] == HttpCode.VALIDATE_ERROR
    assert "必须填写该编排可处理任务的描述" in save_resp.json["message"]


def test_multi_agent_final_output_does_not_label_execution_plan_as_delivery():
    assert WorkflowService._classify_multi_agent_delivery(
        "首先，我需要检索知识库获取供应链中断应急相关的信息。"
    ) == ("incomplete", "末节点只返回了执行计划或工具意图，尚未形成可交付结论")
    assert WorkflowService._classify_multi_agent_delivery(
        "建议先锁定替代供应商，并在 24 小时内完成库存调拨。"
    ) == ("delivered", "末节点已返回可展示的结果")
    assert WorkflowService._classify_multi_agent_delivery(
        "我来执行当前任务。第一步：检索知识库，再调用工具。"
    ) == ("incomplete", "末节点只返回了执行计划或工具意图，尚未形成可交付结论")
    assert WorkflowService._classify_multi_agent_delivery(
        "我先检索知识库中与当前任务相关的信息。"
    ) == ("incomplete", "末节点只返回了执行计划或工具意图，尚未形成可交付结论")
    assert WorkflowService._classify_multi_agent_delivery(
        "# 已完成交付\n\n这里是完整报告的综合结论。\n\n"
        "后续章节首先说明恢复路径与升级条件。"
    ) == ("delivered", "末节点已返回可展示的结果")
    assert WorkflowService._classify_multi_agent_delivery("") == ("missing", "末节点没有返回文本结果")


def test_multi_agent_query_uses_short_execution_request_for_single_bound_tool():
    query = WorkflowService._build_multi_agent_agent_query(
        "workflow",
        {
            "title": "Evidence Agent",
            "agent_role": "researcher",
            "agent_goal": "收集可复核事实",
        },
        "查询当前时间并给出结论",
        [],
        [{"name": "current_time", "description": "返回当前服务器时间"}],
    )

    assert query.startswith("不要解释或列计划。请立刻调用")
    assert "`current_time`" in query
    assert "必要参数：查询当前时间并给出结论" in query


def test_multi_agent_single_tool_execution_only_enables_one_bound_tool():
    config = SimpleNamespace(forced_first_tool_name="")
    runtime = {"agent": SimpleNamespace(agent_config=config)}

    WorkflowService._enable_multi_agent_single_tool_execution(
        runtime,
        [{"name": "current_time", "description": ""}],
    )
    assert config.forced_first_tool_name == "current_time"

    WorkflowService._enable_multi_agent_single_tool_execution(
        runtime,
        [
            {"name": "current_time", "description": ""},
            {"name": "dataset_retrieval", "description": ""},
        ],
    )
    assert config.forced_first_tool_name == ""


def test_incomplete_result_is_not_transferred_to_downstream_agent(client, monkeypatch):
    chat_service_id = _create_published_chat_service(client, "pytest incomplete result agent")
    orchestration_id, graph = _create_orchestration(client, "workflow")
    save_resp = client.post(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/draft-graph",
        json={"graph": _bind_all_agents(graph, chat_service_id)},
    )
    assert save_resp.json["code"] == HttpCode.SUCCESS
    calls = 0

    def fake_run_agent_once(self, bound_id, account, query, **kwargs):
        nonlocal calls
        calls += 1
        return {
            "status": "normal",
            "answer": "首先，我需要检索知识库后才能继续。",
            "error": "",
            "agent_thoughts": [],
            "source_app": {"id": chat_service_id, "name": "pytest incomplete result agent"},
            "metrics": {},
        }

    _patch_multi_agent_runtime(monkeypatch, fake_run_agent_once)
    run_resp = client.post(
        f"/agentos/multi-agent/orchestrations/{orchestration_id}/run",
        json={"task": "验证不完整结果不能交接"},
    )
    assert run_resp.json["code"] == HttpCode.SUCCESS
    trace = run_resp.json["data"]
    assert trace["status"] == "failed"
    assert calls == 1
    assert any(event["event_type"] == "result_blocked" for event in trace["events"])
    assert any(agent["status"] == "failed" for agent in trace["agents"])

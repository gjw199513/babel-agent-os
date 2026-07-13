#!/usr/bin/env python
# -*- coding: utf-8 -*-
from uuid import uuid4

from internal.model import UserRuntimeConfig, Workflow, WorkflowGraphVersion, WorkflowModelComparison
from pkg.response import HttpCode


class _FakeChunk:
    def __init__(self, content: str):
        self.content = content


class _FakeLLM:
    def __init__(self, runtime_config_id: str):
        self.runtime_config_id = runtime_config_id

    def stream(self, prompt_value: str):
        yield _FakeChunk(f"{self.runtime_config_id}:{prompt_value}")


def _create_runtime_config(db, account, display_name: str, model_name: str) -> UserRuntimeConfig:
    runtime_config = UserRuntimeConfig(
        account_id=account.id,
        config_type="chat_model",
        display_name=display_name,
        url="https://api.example.com/v1",
        api_key="sk-test",
        model_name=model_name,
        extra={"provider_style": "openai"},
    )
    db.session.add(runtime_config)
    db.session.flush()
    return runtime_config


def _create_llm_workflow(db, account, runtime_config: UserRuntimeConfig) -> tuple[Workflow, str]:
    node_id = str(uuid4())
    graph = {
        "nodes": [{
            "id": node_id,
            "node_type": "llm",
            "title": "回复生成",
            "description": "",
            "position": {"x": 0, "y": 0},
            "prompt": "问题：{{ query }}",
            "prompt_reference": {"enabled": False},
            "output_parser": "none",
            "model_config": {
                "runtime_config_id": str(runtime_config.id),
                "parameters": {"temperature": 0.2, "max_tokens": 256},
            },
            "inputs": [],
            "outputs": [{"name": "output", "type": "string", "value": {"type": "generated", "content": ""}}],
        }],
        "edges": [],
    }
    workflow = Workflow(
        account_id=account.id,
        name=f"多模型对比 {uuid4().hex[:8]}",
        tool_call_name=f"model_compare_{uuid4().hex[:8]}",
        icon="https://cdn.imooc.com/icon.png",
        description="多模型对比测试",
        graph=graph,
        draft_graph=graph,
        is_debug_passed=False,
        status="draft",
    )
    db.session.add(workflow)
    db.session.flush()
    db.session.add(WorkflowGraphVersion(
        account_id=account.id,
        workflow_id=workflow.id,
        version_number=1,
        source="manual_edit",
        commit_message="初始版本",
        change_summary=[],
        diff={},
        graph=graph,
        tags=[],
        related_context={},
        created_by=account.id,
    ))
    db.session.flush()
    return workflow, node_id


def test_workflow_model_comparison_run_pin_and_apply_default(db, test_account, client, monkeypatch):
    runtime_config_a = _create_runtime_config(db, test_account, "模型 A", "model-a")
    runtime_config_b = _create_runtime_config(db, test_account, "模型 B", "model-b")
    workflow, node_id = _create_llm_workflow(db, test_account, runtime_config_a)

    def fake_load_language_model(self, model_config):
        return _FakeLLM(str(model_config["runtime_config_id"]))

    monkeypatch.setattr(
        "internal.service.language_model_service.LanguageModelService.load_language_model",
        fake_load_language_model,
    )

    run_resp = client.post(
        f"/workflows/{workflow.id}/model-comparisons/nodes/{node_id}/run",
        json={
            "input_context": {"query": "如何提升客服响应质量"},
            "runtime_config_ids": [str(runtime_config_a.id), str(runtime_config_b.id)],
            "parameters": {"temperature": 0.1, "max_tokens": 128},
        },
    )
    assert run_resp.status_code == 200
    assert run_resp.json["code"] == HttpCode.SUCCESS
    comparison = run_resp.json["data"]
    assert comparison["node_id"] == node_id
    assert comparison["input_context"] == {"query": "如何提升客服响应质量"}
    assert comparison["prompt"] == "问题：{{ query }}"
    assert comparison["status"] == "succeeded"
    assert [item["runtime_config_id"] for item in comparison["results"]] == [
        str(runtime_config_a.id),
        str(runtime_config_b.id),
    ]
    assert all(item["prompt"] == "问题：如何提升客服响应质量" for item in comparison["results"])
    assert comparison["condition_hash"]

    saved = db.session.get(WorkflowModelComparison, comparison["id"])
    assert saved is not None
    assert saved.is_pinned is False

    pin_resp = client.post(f"/workflows/{workflow.id}/model-comparisons/{comparison['id']}/pin")
    assert pin_resp.status_code == 200
    assert pin_resp.json["data"]["is_pinned"] is True

    apply_resp = client.post(
        f"/workflows/{workflow.id}/model-comparisons/{comparison['id']}/default-model",
        json={"runtime_config_id": str(runtime_config_b.id), "confirm": True},
    )
    assert apply_resp.status_code == 200
    assert apply_resp.json["code"] == HttpCode.SUCCESS
    assert apply_resp.json["data"]["version"]["source"] == "model_comparison_default"

    db.session.expire_all()
    updated_workflow = db.session.get(Workflow, workflow.id)
    llm_node = updated_workflow.draft_graph["nodes"][0]
    assert llm_node["model_config"]["runtime_config_id"] == str(runtime_config_b.id)
    assert llm_node["model_config"]["account_id"] == str(test_account.id)
    versions = db.session.query(WorkflowGraphVersion).filter(
        WorkflowGraphVersion.workflow_id == workflow.id,
    ).order_by(WorkflowGraphVersion.version_number).all()
    assert [version.version_number for version in versions] == [1, 2]


def test_workflow_model_comparison_rejects_non_llm_node(db, test_account, client):
    runtime_config = _create_runtime_config(db, test_account, "模型 A", "model-a")
    node_id = str(uuid4())
    workflow = Workflow(
        account_id=test_account.id,
        name=f"非 LLM 对比 {uuid4().hex[:8]}",
        tool_call_name=f"model_compare_reject_{uuid4().hex[:8]}",
        icon="https://cdn.imooc.com/icon.png",
        description="非 LLM 对比测试",
        graph={"nodes": [], "edges": []},
        draft_graph={
            "nodes": [{
                "id": node_id,
                "node_type": "start",
                "title": "开始",
                "description": "",
                "position": {"x": 0, "y": 0},
                "inputs": [],
                "outputs": [],
            }],
            "edges": [],
        },
        is_debug_passed=False,
        status="draft",
    )
    db.session.add(workflow)
    db.session.flush()

    resp = client.post(
        f"/workflows/{workflow.id}/model-comparisons/nodes/{node_id}/run",
        json={
            "input_context": {},
            "runtime_config_ids": [str(runtime_config.id)],
        },
    )
    assert resp.status_code == 200
    assert resp.json["code"] == HttpCode.VALIDATE_ERROR

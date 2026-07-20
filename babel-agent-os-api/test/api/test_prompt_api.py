#!/usr/bin/env python
# -*- coding: utf-8 -*-
from uuid import uuid4

from internal.model import Prompt, PromptVersion, UserRuntimeConfig
from pkg.response import HttpCode


def test_prompt_management_api_lifecycle(db, client):
    name = f"pytest prompt {uuid4().hex[:8]}"

    create_resp = client.post("/prompts", json={
        "name": name,
        "description": "pytest prompt asset",
        "tags": ["课程", "复用"],
        "draft_content": "# 角色\n你是课程助手",
    })
    assert create_resp.status_code == 200
    assert create_resp.json["code"] == HttpCode.SUCCESS
    prompt = create_resp.json["data"]
    assert prompt["name"] == name
    assert prompt["tags"] == ["课程", "复用"]
    assert prompt["status"] == "draft"

    prompt_id = prompt["id"]
    draft_resp = client.post(f"/prompts/{prompt_id}/draft", json={
        "draft_content": "# 角色\n你是课程助手\n\n## 输出\nMarkdown",
    })
    assert draft_resp.status_code == 200
    assert draft_resp.json["code"] == HttpCode.SUCCESS
    assert draft_resp.json["data"]["draft_content"].startswith("# 角色")
    assert db.session.query(PromptVersion).filter(PromptVersion.prompt_id == prompt_id).count() == 0

    v1_resp = client.post(f"/prompts/{prompt_id}/versions", json={
        "commit_message": "初始版本",
        "set_default": True,
    })
    assert v1_resp.status_code == 200
    assert v1_resp.json["code"] == HttpCode.SUCCESS
    v1 = v1_resp.json["data"]
    assert v1["version_number"] == 1
    assert v1["is_default"] is True

    db.session.expire_all()
    saved_prompt = db.session.get(Prompt, prompt_id)
    assert str(saved_prompt.default_version_id) == v1["id"]
    assert saved_prompt.status == "draft"

    client.post(f"/prompts/{prompt_id}/draft", json={
        "draft_content": "# 角色\n你是高级课程助手\n\n## 约束\n不要编造\n\n## 输出\nMarkdown",
    })
    v2_resp = client.post(f"/prompts/{prompt_id}/versions", json={
        "commit_message": "补充约束",
        "set_default": False,
    })
    assert v2_resp.status_code == 200
    assert v2_resp.json["code"] == HttpCode.SUCCESS
    v2 = v2_resp.json["data"]
    assert v2["version_number"] == 2
    assert v2["is_default"] is False

    versions_resp = client.get(f"/prompts/{prompt_id}/versions")
    assert versions_resp.status_code == 200
    assert [item["version_number"] for item in versions_resp.json["data"]] == [2, 1]

    default_resp = client.post(f"/prompts/{prompt_id}/versions/{v2['id']}/default")
    assert default_resp.status_code == 200
    assert default_resp.json["data"]["default_version_id"] == v2["id"]
    assert default_resp.json["data"]["status"] == "draft"

    diff_resp = client.get(f"/prompts/{prompt_id}/diff", query_string={
        "from_version_id": v1["id"],
        "to_version_id": v2["id"],
    })
    assert diff_resp.status_code == 200
    assert diff_resp.json["code"] == HttpCode.SUCCESS
    assert diff_resp.json["data"]["summary"]["modified"] == 1
    assert diff_resp.json["data"]["summary"]["added"] == 1

    archive_resp = client.post(f"/prompts/{prompt_id}/archive")
    assert archive_resp.status_code == 200
    assert archive_resp.json["code"] == HttpCode.SUCCESS


def test_prompt_reference_from_chat_service_and_workflow(db, test_account, client):
    name = f"pytest reusable prompt {uuid4().hex[:8]}"
    prompt_resp = client.post("/prompts", json={
        "name": name,
        "description": "can be referenced",
        "draft_content": "# 角色\n你是可复用助手",
    })
    assert prompt_resp.status_code == 200
    prompt_id = prompt_resp.json["data"]["id"]

    version_resp = client.post(f"/prompts/{prompt_id}/versions", json={
        "commit_message": "可复用版本",
        "set_default": True,
    })
    assert version_resp.status_code == 200
    version_id = version_resp.json["data"]["id"]

    chat_service_resp = client.post("/chat-services", json={
        "name": f"pytest chat service {uuid4().hex[:6]}",
        "icon": "https://example.com/icon.png",
        "description": "app prompt reference",
    })
    assert chat_service_resp.status_code == 200
    chat_service_id = chat_service_resp.json["data"]["id"]
    update_chat_service_config_resp = client.post(f"/chat-services/{chat_service_id}/draft-chat-service-config", json={
        "prompt_reference": {
            "enabled": True,
            "prompt_id": prompt_id,
        },
    })
    assert update_chat_service_config_resp.status_code == 200

    draft_config_resp = client.get(f"/chat-services/{chat_service_id}/draft-chat-service-config")
    assert draft_config_resp.status_code == 200
    draft_config = draft_config_resp.json["data"]
    assert draft_config["preset_prompt"] == "# 角色\n你是可复用助手"
    assert draft_config["prompt_reference"]["prompt_id"] == prompt_id
    assert draft_config["prompt_reference"]["version_id"] == version_id

    runtime_config = UserRuntimeConfig(
        account_id=test_account.id,
        config_type="chat_model",
        display_name=f"pytest prompt workflow model {uuid4().hex[:8]}",
        url="https://api.example.com/v1",
        api_key="sk-pytest-secret-key",
        model_name="pytest-prompt-workflow-model",
        extra={"provider_style": "openai"},
    )
    db.session.add(runtime_config)
    db.session.flush()
    runtime_config_id = str(runtime_config.id)

    workflow_resp = client.post("/workflows", json={
        "name": f"pytest workflow {uuid4().hex[:6]}",
        "tool_call_name": f"pytest_workflow_{uuid4().hex[:6]}",
        "icon": "https://example.com/icon.png",
        "description": "workflow prompt reference",
    })
    assert workflow_resp.status_code == 200
    workflow_id = workflow_resp.json["data"]["id"]
    llm_node_id = str(uuid4())
    graph = client.get(f"/workflows/{workflow_id}/draft-graph").json["data"]
    graph["nodes"].append({
            "id": llm_node_id,
            "node_type": "llm",
            "title": "复用提示词节点",
            "description": "",
            "position": {"x": 0, "y": 0},
            "prompt": "",
            "prompt_reference": {
                "enabled": True,
                "prompt_id": prompt_id,
            },
            "model_config": {
                "runtime_config_id": runtime_config_id,
                "parameters": {
                    "max_tokens": 1024,
                    "temperature": 0.7,
                },
            },
            "output_parser": "none",
            "inputs": [],
            "outputs": [{"name": "output", "type": "string", "value": {"type": "generated"}}],
        })
    update_graph_resp = client.post(f"/workflows/{workflow_id}/draft-graph", json=graph)
    assert update_graph_resp.status_code == 200
    assert update_graph_resp.json["code"] == HttpCode.SUCCESS

    draft_graph_resp = client.get(f"/workflows/{workflow_id}/draft-graph")
    assert draft_graph_resp.status_code == 200
    llm_node = next(
        node for node in draft_graph_resp.json["data"]["nodes"]
        if node["node_type"] == "llm"
    )
    assert llm_node["prompt"] == "# 角色\n你是可复用助手"
    assert llm_node["prompt_reference"]["version_id"] == version_id

    prompt_detail_resp = client.get(f"/prompts/{prompt_id}")
    assert prompt_detail_resp.status_code == 200
    references = prompt_detail_resp.json["data"]["references"]
    reference_types = {(item["type"], item["scope"]) for item in references}
    assert ("app", "draft") in reference_types
    assert ("workflow", "draft") in reference_types
    assert prompt_detail_resp.json["data"]["reference_count"] >= 2

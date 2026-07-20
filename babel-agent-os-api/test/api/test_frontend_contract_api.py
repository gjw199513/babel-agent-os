#!/usr/bin/env python
# -*- coding: utf-8 -*-
import io
import json
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
import yaml
from langchain_core.messages import AIMessage

import internal.service.chat_service_service as chat_service_service_module
from internal.core.agent.entities.queue_entity import AgentThought, QueueEvent
from internal.core.language_model.entities.model_entity import BaseLanguageModel
from internal.model import (
    ChatService,
    ChatServiceConfigVersion,
    Conversation,
    LocalBootstrapState,
    Message,
    StructuredServiceExecution,
    UserRuntimeConfig,
    Workflow,
)
from internal.service.ai_service import AIService
from internal.service.assistant_agent_service import AssistantAgentService
from internal.service.audio_service import AudioService
from internal.service.conversation_service import ConversationService
from internal.service.language_model_service import LanguageModelService
from internal.service.runtime_service import LOCAL_REGISTRATION_KEY
from internal.service.web_chat_service_service import WebChatServiceService
from pkg.response import HttpCode


ICON_URL = "https://cdn.example.com/icon.png"


FRONTEND_ROUTE_PATTERNS = [
    ("GET", "/account"),
    ("POST", "/account/password"),
    ("POST", "/account/name"),
    ("POST", "/account/avatar"),
    ("POST", "/ai/optimize-prompt"),
    ("POST", "/ai/suggested-questions"),
    ("GET", "/analysis/<uuid:chat_service_id>"),
    ("POST", "/audio/audio-to-text"),
    ("POST", "/audio/message-to-audio"),
    ("GET", "/openapi/api-keys"),
    ("POST", "/openapi/api-keys"),
    ("POST", "/openapi/api-keys/<uuid:api_key_id>"),
    ("POST", "/openapi/api-keys/<uuid:api_key_id>/is-active"),
    ("POST", "/openapi/api-keys/<uuid:api_key_id>/delete"),
    ("GET", "/api-tools"),
    ("POST", "/api-tools/validate-openapi-schema"),
    ("POST", "/api-tools"),
    ("GET", "/api-tools/<uuid:provider_id>"),
    ("POST", "/api-tools/<uuid:provider_id>"),
    ("POST", "/api-tools/<uuid:provider_id>/delete"),
    ("GET", "/api-tools/<uuid:provider_id>/tools/<string:tool_name>"),
    ("GET", "/assistant-agent/messages"),
    ("POST", "/assistant-agent/chat"),
    ("POST", "/assistant-agent/chat/<uuid:task_id>/stop"),
    ("POST", "/assistant-agent/delete-conversation"),
    ("POST", "/auth/register"),
    ("POST", "/auth/password-login"),
    ("POST", "/auth/logout"),
    ("GET", "/builtin-chat-services/categories"),
    ("GET", "/builtin-chat-services"),
    ("POST", "/builtin-chat-services/add-builtin-chat-service-to-space"),
    ("GET", "/builtin-tools/categories"),
    ("GET", "/builtin-tools"),
    ("GET", "/builtin-tools/<string:provider_name>/tools/<string:tool_name>"),
    ("GET", "/builtin-workflow"),
    ("GET", "/builtin-workflows/categories"),
    ("POST", "/builtin-workflows/add-to-space"),
    ("GET", "/chat-services"),
    ("POST", "/chat-services"),
    ("GET", "/chat-services/<uuid:chat_service_id>"),
    ("POST", "/chat-services/<uuid:chat_service_id>"),
    ("POST", "/chat-services/<uuid:chat_service_id>/delete"),
    ("POST", "/chat-services/<uuid:chat_service_id>/copy"),
    ("GET", "/chat-services/<uuid:chat_service_id>/draft-chat-service-config"),
    ("POST", "/chat-services/<uuid:chat_service_id>/draft-chat-service-config"),
    ("GET", "/chat-services/<uuid:chat_service_id>/summary"),
    ("POST", "/chat-services/<uuid:chat_service_id>/summary"),
    ("POST", "/chat-services/<uuid:chat_service_id>/conversations"),
    ("POST", "/chat-services/<uuid:chat_service_id>/conversations/tasks/<uuid:task_id>/stop"),
    ("GET", "/chat-services/<uuid:chat_service_id>/conversations/messages"),
    ("POST", "/chat-services/<uuid:chat_service_id>/conversations/delete-debug-conversation"),
    ("POST", "/chat-services/<uuid:chat_service_id>/publish"),
    ("POST", "/chat-services/<uuid:chat_service_id>/cancel-publish"),
    ("GET", "/chat-services/<uuid:chat_service_id>/publish-histories"),
    ("POST", "/chat-services/<uuid:chat_service_id>/fallback-history"),
    ("GET", "/chat-services/<uuid:chat_service_id>/published-config"),
    ("POST", "/chat-services/<uuid:chat_service_id>/published-config/regenerate-web-chat-service-token"),
    ("GET", "/chat-services/<uuid:chat_service_id>/export-yaml"),
    ("POST", "/chat-services/import-yaml"),
    ("GET", "/conversations/<uuid:conversation_id>/messages"),
    ("POST", "/conversations/<uuid:conversation_id>/delete"),
    ("POST", "/conversations/<uuid:conversation_id>/messages/<uuid:message_id>"),
    ("GET", "/conversations/<uuid:conversation_id>/name"),
    ("POST", "/conversations/<uuid:conversation_id>/name"),
    ("POST", "/conversations/<uuid:conversation_id>/is-pinned"),
    ("GET", "/datasets"),
    ("POST", "/datasets"),
    ("GET", "/datasets/<uuid:dataset_id>"),
    ("POST", "/datasets/<uuid:dataset_id>"),
    ("POST", "/datasets/<uuid:dataset_id>/delete"),
    ("GET", "/datasets/<uuid:dataset_id>/documents"),
    ("POST", "/datasets/<uuid:dataset_id>/documents"),
    ("GET", "/datasets/<uuid:dataset_id>/documents/<uuid:document_id>"),
    ("POST", "/datasets/<uuid:dataset_id>/documents/<uuid:document_id>/enabled"),
    ("POST", "/datasets/<uuid:dataset_id>/documents/<uuid:document_id>/delete"),
    ("POST", "/datasets/<uuid:dataset_id>/documents/<uuid:document_id>/name"),
    ("POST", "/datasets/<uuid:dataset_id>/hit"),
    ("GET", "/datasets/<uuid:dataset_id>/queries"),
    ("GET", "/datasets/<uuid:dataset_id>/documents/batch/<string:batch>"),
    ("GET", "/datasets/<uuid:dataset_id>/documents/<uuid:document_id>/segments"),
    ("POST", "/datasets/<uuid:dataset_id>/documents/<uuid:document_id>/segments"),
    ("POST", "/datasets/<uuid:dataset_id>/documents/<uuid:document_id>/segments/<uuid:segment_id>/delete"),
    ("POST", "/datasets/<uuid:dataset_id>/documents/<uuid:document_id>/segments/<uuid:segment_id>"),
    ("POST", "/datasets/<uuid:dataset_id>/documents/<uuid:document_id>/segments/<uuid:segment_id>/enabled"),
    ("GET", "/datasets/<uuid:dataset_id>/documents/<uuid:document_id>/segments/<uuid:segment_id>"),
    ("GET", "/language-models"),
    ("GET", "/language-models/<string:provider_name>/<string:model_name>"),
    ("GET", "/mcp-tools"),
    ("POST", "/mcp-tools/validate-mcp-schema"),
    ("POST", "/mcp-tools"),
    ("GET", "/mcp-tools/<uuid:provider_id>"),
    ("POST", "/mcp-tools/<uuid:provider_id>"),
    ("POST", "/mcp-tools/<uuid:provider_id>/delete"),
    ("GET", "/mcp-tools/<uuid:provider_id>/tools/<string:tool_name>"),
    ("GET", "/oauth/<string:provider_name>"),
    ("POST", "/oauth/authorize/<string:provider_name>"),
    ("GET", "/platform/<uuid:chat_service_id>/wechat-config"),
    ("POST", "/platform/<uuid:chat_service_id>/wechat-config"),
    ("GET", "/platform/<uuid:chat_service_id>/channels"),
    ("GET", "/platform/<uuid:chat_service_id>/channels/<channel_key>/config"),
    ("POST", "/platform/<uuid:chat_service_id>/channels/<channel_key>/config"),
    ("POST", "/platform/<uuid:chat_service_id>/channels/<channel_key>/enable"),
    ("POST", "/platform/<uuid:chat_service_id>/channels/<channel_key>/disable"),
    ("POST", "/platform/<uuid:chat_service_id>/channels/<channel_key>/test"),
    ("GET", "/prompts"),
    ("POST", "/prompts"),
    ("POST", "/prompts/<uuid:prompt_id>"),
    ("GET", "/prompts/<uuid:prompt_id>"),
    ("POST", "/prompts/<uuid:prompt_id>/archive"),
    ("POST", "/prompts/<uuid:prompt_id>/draft"),
    ("POST", "/prompts/<uuid:prompt_id>/versions"),
    ("GET", "/prompts/<uuid:prompt_id>/versions"),
    ("POST", "/prompts/<uuid:prompt_id>/versions/<uuid:version_id>/default"),
    ("GET", "/prompts/<uuid:prompt_id>/diff"),
    ("GET", "/runtime/bootstrap-status"),
    ("GET", "/runtime/configs"),
    ("POST", "/runtime/configs"),
    ("POST", "/runtime/configs/<uuid:config_id>"),
    ("POST", "/runtime/configs/<uuid:config_id>/delete"),
    ("POST", "/agentos/spec-to-graph/preflight"),
    ("POST", "/agentos/spec-to-graph/preview"),
    ("POST", "/agentos/spec-to-graph/preview-tasks"),
    ("GET", "/agentos/spec-to-graph/preview-tasks/<uuid:task_id>"),
    ("POST", "/agentos/spec-to-graph/preview-tasks/<uuid:task_id>/resume"),
    ("POST", "/agentos/spec-to-graph/preview-tasks/<uuid:task_id>/revise"),
    ("POST", "/agentos/spec-to-graph/confirm"),
    ("GET", "/agentos/solution-assets/<uuid:asset_id>"),
    ("GET", "/agentos/solution-assets"),
    ("GET", "/workflows/<uuid:workflow_id>/solution-asset"),
    ("GET", "/structured-services"),
    ("POST", "/structured-services"),
    ("GET", "/structured-services/<uuid:structured_service_id>"),
    ("POST", "/structured-services/<uuid:structured_service_id>"),
    ("POST", "/structured-services/<uuid:structured_service_id>/delete"),
    ("POST", "/structured-services/<uuid:structured_service_id>/draft-config"),
    ("POST", "/structured-services/<uuid:structured_service_id>/publish"),
    ("POST", "/structured-services/<uuid:structured_service_id>/cancel-publish"),
    ("POST", "/structured-services/<uuid:structured_service_id>/execute"),
    ("GET", "/structured-services/<uuid:structured_service_id>/executions"),
    ("GET", "/structured-services/<uuid:structured_service_id>/executions/<uuid:execution_id>"),
    ("GET", "/structured-services/<uuid:structured_service_id>/statistics"),
    ("POST", "/upload-files/image"),
    ("POST", "/upload-files/file"),
    ("GET", "/upload-files/check-image-text"),
    ("GET", "/upload-files/recognize-image-text"),
    ("GET", "/upload-files/extract-document-text"),
    ("GET", "/web-chat-services/<string:token>"),
    ("POST", "/web-chat-services/<string:token>/chat"),
    ("POST", "/web-chat-services/<string:token>/chat/<uuid:task_id>/stop"),
    ("GET", "/web-chat-services/<string:token>/conversations"),
    ("GET", "/workflows"),
    ("POST", "/workflows"),
    ("GET", "/workflows/<uuid:workflow_id>"),
    ("POST", "/workflows/<uuid:workflow_id>"),
    ("POST", "/workflows/<uuid:workflow_id>/delete"),
    ("GET", "/workflows/<uuid:workflow_id>/draft-graph"),
    ("GET", "/workflows/<uuid:workflow_id>/graph"),
    ("POST", "/workflows/<uuid:workflow_id>/draft-graph"),
    ("POST", "/workflows/<uuid:workflow_id>/publish"),
    ("POST", "/workflows/<uuid:workflow_id>/cancel-publish"),
    ("GET", "/workflows/<uuid:workflow_id>/export-yaml"),
    ("POST", "/workflows/import-yaml"),
    ("POST", "/workflows/<uuid:workflow_id>/debug"),
    ("POST", "/workflows/<uuid:workflow_id>/run-traces/<uuid:trace_id>/cancel"),
    ("POST", "/workflows/<uuid:workflow_id>/debug-nodes/<string:node_id>/run"),
    ("GET", "/workflows/<uuid:workflow_id>/debug-nodes/<string:node_id>/histories"),
    ("GET", "/workflows/<uuid:workflow_id>/debug-nodes/pins"),
    ("GET", "/workflows/<uuid:workflow_id>/run-traces"),
    ("GET", "/workflows/<uuid:workflow_id>/run-traces/<uuid:trace_id>"),
    ("POST", "/workflows/<uuid:workflow_id>/debug-nodes/<string:node_id>/pin"),
    ("POST", "/workflows/<uuid:workflow_id>/debug-nodes/<string:node_id>/unpin"),
    ("POST", "/workflows/<uuid:workflow_id>/model-comparisons/nodes/<string:node_id>/run"),
    ("GET", "/workflows/<uuid:workflow_id>/model-comparisons"),
    ("POST", "/workflows/<uuid:workflow_id>/model-comparisons/<uuid:comparison_id>/pin"),
    ("POST", "/workflows/<uuid:workflow_id>/model-comparisons/<uuid:comparison_id>/default-model"),
    ("GET", "/agentos/multi-agent/templates"),
    ("POST", "/agentos/multi-agent/templates/<string:mode>/create-orchestration"),
    ("GET", "/agentos/multi-agent/orchestrations"),
    ("GET", "/agentos/multi-agent/orchestrations/<uuid:orchestration_id>"),
    ("POST", "/agentos/multi-agent/orchestrations/<uuid:orchestration_id>/draft-graph"),
    ("POST", "/agentos/multi-agent/orchestrations/<uuid:orchestration_id>/draft-graph/preview"),
    ("POST", "/agentos/multi-agent/orchestrations/<uuid:orchestration_id>/run"),
    ("POST", "/agentos/multi-agent/orchestrations/<uuid:orchestration_id>/run/stream"),
    ("GET", "/agentos/multi-agent/orchestrations/<uuid:workflow_id>/trace"),
    ("POST", "/agentos/multi-agent/orchestrations/<uuid:orchestration_id>/delete"),
    ("GET", "/agentos/multi-agent/orchestrations/<uuid:orchestration_id>/versions"),
    ("GET", "/agentos/multi-agent/orchestrations/<uuid:orchestration_id>/versions/<uuid:version_id>"),
]


@pytest.fixture(autouse=True)
def _restore_local_account_lock(app, db, test_account):
    lock_path = Path(app.config["BABEL_AGENT_OS_LOCAL_ACCOUNT_FILE"])
    original_exists = lock_path.exists()
    original_content = lock_path.read_bytes() if original_exists else b""

    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path.write_text(json.dumps({"account_id": str(test_account.id)}), encoding="utf-8")

    state = db.session.query(LocalBootstrapState).filter(
        LocalBootstrapState.key == LOCAL_REGISTRATION_KEY,
    ).one_or_none()
    if state is None:
        db.session.add(LocalBootstrapState(key=LOCAL_REGISTRATION_KEY, value=str(test_account.id)))
    else:
        state.value = str(test_account.id)
    db.session.flush()

    yield

    if original_exists:
        lock_path.write_bytes(original_content)
    elif lock_path.exists():
        lock_path.unlink()


def _assert_success(resp):
    assert resp.status_code == 200
    payload = resp.get_json()
    assert payload["code"] == HttpCode.SUCCESS
    return payload["data"]


def _assert_not_unauthorized(resp):
    assert resp.status_code == 200
    payload = resp.get_json()
    assert payload["code"] != HttpCode.UNAUTHORIZED
    return payload


def _unique(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:8]}"


def _create_chat_service(client) -> str:
    data = _assert_success(client.post("/chat-services", json={
        "name": _unique("contract_chat"),
        "icon": ICON_URL,
        "description": "frontend contract chat service",
    }))
    return data["id"]


def _create_workflow(client) -> str:
    data = _assert_success(client.post("/workflows", json={
        "name": _unique("contract_workflow"),
        "tool_call_name": _unique("contract_workflow"),
        "icon": ICON_URL,
        "description": "frontend contract workflow",
    }))
    return data["id"]


def _create_dataset(client) -> str:
    name = _unique("contract_dataset")
    _assert_success(client.post("/datasets", json={
        "name": name,
        "icon": ICON_URL,
        "description": "frontend contract dataset",
    }))
    data = _assert_success(client.get("/datasets", query_string={
        "current_page": 1,
        "page_size": 20,
        "search_word": name,
    }))
    return data["list"][0]["id"]


def _sse_event(event: str):
    yield f"event: {event}\ndata:{json.dumps({'ok': True})}\n\n"


class _ContractDebugLLM(BaseLanguageModel):
    def invoke(self, input: Any, config: Any = None, **kwargs: Any) -> AIMessage:
        return AIMessage(content="contract answer")

    def generate_prompt(self, *args: Any, **kwargs: Any) -> Any:
        raise NotImplementedError

    async def agenerate_prompt(self, *args: Any, **kwargs: Any) -> Any:
        raise NotImplementedError

    def get_num_tokens_from_messages(self, messages: list[Any], *args: Any, **kwargs: Any) -> int:
        return len(messages)


class _ContractDebugAgent:
    def __init__(self, llm: _ContractDebugLLM, agent_config: Any):
        self.llm = llm
        self.agent_config = agent_config

    def stream(self, input: dict[str, Any], config: Any = None, **kwargs: Any):
        task_id = uuid4()
        yield AgentThought(
            id=uuid4(),
            task_id=task_id,
            event=QueueEvent.AGENT_MESSAGE,
            thought="contract answer",
            answer="contract answer",
            message=[{"role": "assistant", "content": "contract answer"}],
            answer_token_count=1,
            total_token_count=1,
            latency=0.01,
        )
        yield AgentThought(
            id=uuid4(),
            task_id=task_id,
            event=QueueEvent.AGENT_END,
        )


def test_frontend_route_patterns_are_registered(app):
    registered = {
        (method, rule.rule)
        for rule in app.url_map.iter_rules()
        for method in rule.methods
        if method not in {"HEAD", "OPTIONS"}
    }

    missing = [
        f"{method} {path}"
        for method, path in FRONTEND_ROUTE_PATTERNS
        if (method, path) not in registered
    ]

    assert missing == []


def test_login_and_runtime_config_flow_matches_frontend(anonymous_client, test_account):
    login_resp = anonymous_client.post("/auth/password-login", json={
        "email": test_account.email,
        "password": "Test1234",
    })
    credential = _assert_success(login_resp)
    headers = {"Authorization": f"Bearer {credential['access_token']}"}

    _assert_success(anonymous_client.get("/account", headers=headers))
    _assert_success(anonymous_client.get("/runtime/bootstrap-status"))

    created = _assert_success(anonymous_client.post("/runtime/configs", headers=headers, json={
        "config_type": "chat_model",
        "display_name": _unique("contract_model"),
        "url": "https://api.example.com/v1",
        "api_key": "sk-contract-secret",
        "model_name": "contract-model",
        "extra": {"provider_style": "openai"},
    }))
    config_id = created["id"]

    listed = _assert_success(anonymous_client.get(
        "/runtime/configs",
        headers=headers,
        query_string={"config_type": "chat_model"},
    ))
    assert any(item["id"] == config_id for item in listed)

    updated = _assert_success(anonymous_client.post(f"/runtime/configs/{config_id}", headers=headers, json={
        "config_type": "chat_model",
        "display_name": created["display_name"],
        "url": "https://api.example.com/v1",
        "api_key": created["api_key"],
        "model_name": "contract-model-v2",
        "extra": {"provider_style": "openai"},
    }))
    assert updated["model_name"] == "contract-model-v2"

    _assert_success(anonymous_client.post(f"/runtime/configs/{config_id}/delete", headers=headers))


def test_chat_service_yaml_import_binds_legacy_ollama_runtime_config(client, db, test_account):
    """Portable YAML import must accept the old ``llama`` Ollama alias."""
    db.session.add(UserRuntimeConfig(
        account_id=test_account.id,
        config_type="chat_model",
        display_name="legacy Ollama",
        url="http://localhost:11434/v1",
        model_name="qwen2.5:7b",
        extra={"provider_style": "llama"},
    ))
    db.session.flush()

    yaml_content = """\
name: 论文大纲
category: assistant
description: test import
model_config:
  parameters:
    max_tokens: 4000
tools: []
"""
    response = client.post(
        "/chat-services/import-yaml",
        data={"file": (io.BytesIO(yaml_content.encode("utf-8")), "论文大纲.yaml")},
        content_type="multipart/form-data",
    )

    assert response.status_code == 200
    assert response.json["code"] == HttpCode.SUCCESS
    imported = db.session.query(ChatService).filter(
        ChatService.account_id == test_account.id,
        ChatService.name == "论文大纲",
    ).one()
    assert imported.draft_chat_service_config.model_config["provider_style"] == "ollama"


def test_chat_service_yaml_import_returns_full_validation_error(client, db, test_account):
    db.session.add(UserRuntimeConfig(
        account_id=test_account.id,
        config_type="chat_model",
        display_name="unsupported provider",
        url="https://openrouter.ai/api/v1",
        model_name="unsupported/model",
        extra={"provider_style": "openrouter"},
    ))
    db.session.flush()

    yaml_content = """\
name: 论文大纲
category: assistant
description: test import
model_config:
  parameters: {}
tools: []
"""
    response = client.post(
        "/chat-services/import-yaml",
        data={"file": (io.BytesIO(yaml_content.encode("utf-8")), "论文大纲.yaml")},
        content_type="multipart/form-data",
    )

    assert response.status_code == 200
    assert response.json["code"] == HttpCode.VALIDATE_ERROR
    assert "仅支持 OpenAI、Anthropic、Gemini 和 Ollama" in response.json["message"]


def test_chat_service_yaml_export_is_portable(client, db, test_account):
    chat_service_id = _create_chat_service(client)
    config = db.session.query(ChatServiceConfigVersion).filter(
        ChatServiceConfigVersion.chat_service_id == chat_service_id,
    ).one()
    config.model_config = {
        "runtime_config_id": str(uuid4()),
        "account_id": str(test_account.id),
        "provider_style": "openai",
        "provider": "openai",
        "model": "local-only-model",
        "display_name": "local-only-config",
        "parameters": {"temperature": 0.2},
    }
    db.session.flush()

    response = client.get(f"/chat-services/{chat_service_id}/export-yaml")

    assert response.status_code == 200
    exported = yaml.safe_load(response.data.decode("utf-8"))
    assert exported["model_config"] == {"parameters": {"temperature": 0.2}}


def test_workflow_yaml_export_is_portable(client, db, test_account):
    workflow_id = _create_workflow(client)
    workflow = db.session.get(Workflow, workflow_id)
    workflow.draft_graph = {
        "nodes": [{
            "id": "llm-1",
            "node_type": "llm",
            "model_config": {
                "runtime_config_id": str(uuid4()),
                "provider_style": "anthropic",
                "provider": "anthropic",
                "model": "local-only-model",
                "parameters": {"max_tokens": 512},
            },
        }],
        "edges": [],
    }
    db.session.flush()

    response = client.get(f"/workflows/{workflow_id}/export-yaml")

    assert response.status_code == 200
    exported = yaml.safe_load(response.data.decode("utf-8"))
    assert exported["nodes"][0]["model_config"] == {"parameters": {"max_tokens": 512}}


def test_workspace_crud_flows_match_frontend_payloads(client):
    chat_service_id = _create_chat_service(client)
    _assert_success(client.get("/chat-services", query_string={
        "current_page": 1,
        "page_size": 20,
        "search_word": "",
    }))
    _assert_success(client.get(f"/chat-services/{chat_service_id}"))
    _assert_success(client.post(f"/chat-services/{chat_service_id}", json={
        "name": _unique("contract_chat_updated"),
        "icon": ICON_URL,
        "description": "updated",
    }))
    _assert_success(client.get(f"/chat-services/{chat_service_id}/draft-chat-service-config"))
    _assert_success(client.post(f"/chat-services/{chat_service_id}/draft-chat-service-config", json={
        "long_term_memory": {"enable": True},
    }))
    _assert_success(client.post(f"/chat-services/{chat_service_id}/summary", json={"summary": "contract"}))
    _assert_success(client.get(f"/chat-services/{chat_service_id}/summary"))
    _assert_success(client.get(f"/chat-services/{chat_service_id}/conversations/messages", query_string={
        "current_page": 1,
        "page_size": 5,
        "created_at": 0,
    }))
    _assert_success(client.post(f"/chat-services/{chat_service_id}/conversations/delete-debug-conversation"))

    workflow_id = _create_workflow(client)
    _assert_success(client.get("/workflows", query_string={
        "current_page": 1,
        "page_size": 20,
        "search_word": "",
    }))
    _assert_success(client.get(f"/workflows/{workflow_id}"))
    _assert_success(client.get(f"/workflows/{workflow_id}/draft-graph"))
    _assert_success(client.post(f"/workflows/{workflow_id}", json={
        "name": _unique("contract_workflow_updated"),
        "tool_call_name": _unique("contract_workflow_updated"),
        "icon": ICON_URL,
        "description": "updated workflow",
    }))
    _assert_success(client.get(f"/workflows/{workflow_id}/debug-nodes/pins"))
    _assert_success(client.get(f"/workflows/{workflow_id}/run-traces", query_string={"limit": 20}))
    _assert_success(client.get(f"/workflows/{workflow_id}/model-comparisons", query_string={"limit": 20}))
    _assert_success(client.get("/agentos/multi-agent/templates"))

    dataset_id = _create_dataset(client)
    _assert_success(client.get("/datasets", query_string={
        "current_page": 1,
        "page_size": 20,
        "search_word": "",
    }))
    _assert_success(client.get(f"/datasets/{dataset_id}"))
    _assert_success(client.post(f"/datasets/{dataset_id}", json={
        "name": _unique("contract_dataset_updated"),
        "icon": ICON_URL,
        "description": "updated dataset",
    }))
    _assert_success(client.get(f"/datasets/{dataset_id}/documents", query_string={
        "current_page": 1,
        "page_size": 20,
        "search_word": "",
    }))
    _assert_success(client.get(f"/datasets/{dataset_id}/queries"))

    prompt = _assert_success(client.post("/prompts", json={
        "name": _unique("contract_prompt"),
        "description": "contract prompt",
        "tags": ["contract"],
        "draft_content": "hello {{name}}",
    }))
    prompt_id = prompt["id"]
    _assert_success(client.get("/prompts", query_string={
        "current_page": 1,
        "page_size": 20,
        "search_word": "",
        "status": "",
    }))
    _assert_success(client.get(f"/prompts/{prompt_id}"))
    version = _assert_success(client.post(f"/prompts/{prompt_id}/versions", json={
        "content": "hello {{name}}",
        "commit_message": "contract",
        "set_default": True,
    }))
    version_id = version["id"]
    _assert_success(client.get(f"/prompts/{prompt_id}/versions"))
    _assert_success(client.post(f"/prompts/{prompt_id}/versions/{version_id}/default"))


def test_debug_chat_stream_consumes_frontend_file_urls_without_error(
        client,
        db,
        test_account,
        monkeypatch,
):
    db.session.add(UserRuntimeConfig(
        account_id=test_account.id,
        config_type="chat_model",
        display_name="contract model",
        url="https://api.example.com/v1",
        api_key="sk-contract",
        model_name="contract-model",
        extra={"provider_style": "openai"},
    ))
    db.session.flush()

    llm = _ContractDebugLLM(features=[])
    monkeypatch.setattr(LanguageModelService, "load_language_model", lambda self, model_config: llm)
    monkeypatch.setattr(chat_service_service_module, "AgentRuntime", _ContractDebugAgent)
    monkeypatch.setattr(
        ConversationService,
        "_generate_conversation_name_and_update",
        lambda *args, **kwargs: None,
    )

    chat_service_id = _create_chat_service(client)

    first_resp = client.post(f"/chat-services/{chat_service_id}/conversations", json={
        "query": "first frontend debug question",
        "image_urls": [],
        "file_urls": ["https://example.com/contracts/first.txt"],
    })
    first_body = first_resp.get_data(as_text=True)
    assert first_resp.status_code == 200
    assert "event: error" not in first_body
    assert "event: agent_message" in first_body

    second_resp = client.post(f"/chat-services/{chat_service_id}/conversations", json={
        "query": "second frontend debug question",
        "image_urls": [],
        "file_urls": ["https://example.com/contracts/second.txt"],
    })
    second_body = second_resp.get_data(as_text=True)
    assert second_resp.status_code == 200
    assert "event: error" not in second_body
    assert "event: agent_message" in second_body


def test_frontend_sse_service_routes_are_consumed_without_error(client, db, test_account, monkeypatch):
    monkeypatch.setattr(AssistantAgentService, "chat", lambda self, req, account: _sse_event("agent_message"))
    monkeypatch.setattr(
        WebChatServiceService,
        "web_chat_service_chat",
        lambda self, token, req, account: _sse_event("agent_message"),
    )
    monkeypatch.setattr(AIService, "optimize_prompt", lambda self, prompt: _sse_event("optimize_prompt"))
    monkeypatch.setattr(AudioService, "audio_to_text", lambda self, audio: "contract audio text")
    monkeypatch.setattr(AudioService, "message_to_audio", lambda self, req, account: _sse_event("tts_end"))
    monkeypatch.setattr(ConversationService, "generate_suggested_questions", lambda self, histories: ["next?"])

    assistant_body = client.post("/assistant-agent/chat", json={
        "query": "contract assistant question",
        "image_urls": [],
    }).get_data(as_text=True)
    assert "event: error" not in assistant_body
    assert "event: agent_message" in assistant_body

    web_chat_body = client.post("/web-chat-services/contract-token/chat", json={
        "query": "contract web chat question",
        "image_urls": [],
        "conversation_id": "",
    }).get_data(as_text=True)
    assert "event: error" not in web_chat_body
    assert "event: agent_message" in web_chat_body

    optimize_body = client.post("/ai/optimize-prompt", json={
        "prompt": "contract prompt",
    }).get_data(as_text=True)
    assert "event: error" not in optimize_body
    assert "event: optimize_prompt" in optimize_body

    audio_text = _assert_success(client.post(
        "/audio/audio-to-text",
        data={"file": (io.BytesIO(b"contract audio"), "contract.wav")},
        content_type="multipart/form-data",
    ))
    assert audio_text["text"] == "contract audio text"

    conversation = Conversation(
        chat_service_id=uuid4(),
        name="contract ai conversation",
        invoke_from="debugger",
        created_by=test_account.id,
    )
    db.session.add(conversation)
    db.session.flush()
    message = Message(
        chat_service_id=conversation.chat_service_id,
        conversation_id=conversation.id,
        invoke_from="debugger",
        created_by=test_account.id,
        query="hello",
        answer="world",
        status="normal",
    )
    db.session.add(message)
    db.session.flush()

    suggestions = _assert_success(client.post("/ai/suggested-questions", json={
        "message_id": str(message.id),
    }))
    assert suggestions == ["next?"]

    tts_body = client.post("/audio/message-to-audio", json={
        "message_id": str(message.id),
    }).get_data(as_text=True)
    assert "event: error" not in tts_body
    assert "event: tts_end" in tts_body


def test_tools_uploads_and_catalog_routes_match_frontend(client):
    _assert_success(client.get("/language-models"))
    _assert_success(client.get("/builtin-tools/categories"))
    _assert_success(client.get("/builtin-tools"))
    _assert_success(client.get("/builtin-chat-services/categories"))
    _assert_success(client.get("/builtin-chat-services"))
    _assert_success(client.get("/builtin-workflows/categories"))
    _assert_success(client.get("/builtin-workflow"))

    api_key_list = _assert_success(client.get("/openapi/api-keys", query_string={
        "current_page": 1,
        "page_size": 20,
    }))
    assert "list" in api_key_list
    _assert_success(client.post("/openapi/api-keys", json={
        "is_active": True,
        "remark": "contract",
    }))

    openapi_schema = json.dumps({
        "server": "https://api.example.com",
        "description": "contract",
        "paths": {
            "/ping": {
                "get": {
                    "operationId": "contract_ping",
                    "description": "Ping",
                    "parameters": [],
                    "responses": {"200": {"description": "ok"}},
                }
            }
        },
    })
    _assert_success(client.post("/api-tools/validate-openapi-schema", json={"openapi_schema": openapi_schema}))
    _assert_success(client.post("/api-tools", json={
        "name": _unique("contract_api"),
        "icon": ICON_URL,
        "openapi_schema": openapi_schema,
        "headers": [{"key": "X-Test", "value": "1"}],
    }))
    providers = _assert_success(client.get("/api-tools", query_string={
        "current_page": 1,
        "page_size": 20,
        "search_word": "contract_api",
    }))
    provider = providers["list"][0]
    provider_id = provider["id"]
    tool_name = provider["tools"][0]["name"]
    _assert_success(client.get(f"/api-tools/{provider_id}"))
    _assert_success(client.get(f"/api-tools/{provider_id}/tools/{tool_name}"))

    _assert_not_unauthorized(client.post("/mcp-tools/validate-mcp-schema", json={"mcp_schema": ""}))
    _assert_success(client.get("/mcp-tools", query_string={
        "current_page": 1,
        "page_size": 20,
        "search_word": "",
    }))

    file_resp = _assert_success(client.post(
        "/upload-files/file",
        data={"file": (io.BytesIO(b"contract file"), "contract.txt")},
        content_type="multipart/form-data",
    ))
    file_key = file_resp["key"]
    _assert_success(client.get("/upload-files/extract-document-text", query_string={"file_key": file_key}))


def test_structured_service_frontend_pagination_and_statistics(client, db, test_account):
    workflow_id = _create_workflow(client)
    for index in range(3):
        _assert_success(client.post("/structured-services", json={
            "name": _unique(f"contract_structured_{index}"),
            "description": "structured contract",
            "icon": ICON_URL,
            "workflow_id": workflow_id,
            "config": {},
        }))

    page_data = _assert_success(client.get("/structured-services", query_string={
        "page": 2,
        "size": 1,
        "search_word": "contract_structured",
    }))
    assert page_data["paginator"]["current_page"] == 2
    assert page_data["paginator"]["page_size"] == 1

    structured_id = page_data["list"][0]["id"]
    _assert_success(client.get(f"/structured-services/{structured_id}"))
    _assert_success(client.post(f"/structured-services/{structured_id}/draft-config", json={
        "draft_config": {"fields": []},
    }))
    record = StructuredServiceExecution()
    setattr(record, "structured_service_id", structured_id)
    setattr(record, "account_id", test_account.id)
    setattr(record, "user_ip", "127.0.0.1")
    setattr(record, "input_data", {"name": "contract"})
    setattr(record, "output_data", {"name": "contract"})
    setattr(record, "status", "completed")
    setattr(record, "execution_time", 1.5)
    db.session.add(record)
    db.session.flush()
    execution_id = record.id

    history = _assert_success(client.get(f"/structured-services/{structured_id}/executions", query_string={
        "page": 1,
        "size": 1,
    }))
    assert history["paginator"]["page_size"] == 1
    _assert_success(client.get(f"/structured-services/{structured_id}/executions/{execution_id}"))

    stats = _assert_success(client.get(f"/structured-services/{structured_id}/statistics"))
    assert stats == {
        "total_executions": 1,
        "success_rate": 100.0,
        "avg_execution_time": 1.5,
    }


def test_conversation_delete_message_uses_frontend_route(client, db, test_account):
    chat_service_id = uuid4()
    conversation = Conversation(
        chat_service_id=chat_service_id,
        name="contract conversation",
        invoke_from="web_app",
        created_by=test_account.id,
    )
    db.session.add(conversation)
    db.session.flush()

    message = Message(
        chat_service_id=chat_service_id,
        conversation_id=conversation.id,
        invoke_from="web_app",
        created_by=test_account.id,
        query="hello",
        answer="world",
        status="normal",
    )
    db.session.add(message)
    db.session.flush()

    _assert_success(client.get(f"/conversations/{conversation.id}/messages", query_string={
        "current_page": 1,
        "page_size": 5,
        "created_at": 0,
    }))
    _assert_success(client.post(f"/conversations/{conversation.id}/messages/{message.id}"))

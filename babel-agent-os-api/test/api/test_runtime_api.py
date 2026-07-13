#!/usr/bin/env python
# -*- coding: utf-8 -*-
from pathlib import Path
from typing import cast
from uuid import uuid4

import pytest
from flask import current_app
from pydantic import SecretStr

from internal.core.language_model.entities.model_entity import ModelFeature
from internal.core.language_model.providers.anthropic.chat import Chat as AnthropicChatModel
from internal.core.language_model.providers.gemini.chat import Chat as GeminiChatModel
from internal.core.language_model.providers.ollama.chat import Chat as OllamaChatModel
from internal.core.language_model.providers.openai.chat import Chat as OpenAIChatModel
from internal.model import Account, LocalBootstrapState, UserRuntimeConfig
from internal.service.runtime_service import LOCAL_REGISTRATION_KEY
from pkg.response import HttpCode


@pytest.fixture(autouse=True)
def _restore_local_account_lock(app):
    lock_path = Path(app.config["BABEL_AGENT_OS_LOCAL_ACCOUNT_FILE"])
    original_exists = lock_path.exists()
    original_content = lock_path.read_bytes() if original_exists else b""

    yield

    if original_exists:
        lock_path.write_bytes(original_content)
    elif lock_path.exists():
        lock_path.unlink()


def _clear_local_registration_data(db):
    db.session.query(UserRuntimeConfig).delete()
    db.session.query(LocalBootstrapState).delete()
    db.session.query(Account).delete()
    lock_path = current_app.config.get("BABEL_AGENT_OS_LOCAL_ACCOUNT_FILE")
    if lock_path:
        from pathlib import Path
        path = Path(lock_path)
        if path.exists():
            path.unlink()
    db.session.flush()


def _lock_local_account(db, account: Account):
    from pathlib import Path
    import json

    lock_path = Path(current_app.config.get("BABEL_AGENT_OS_LOCAL_ACCOUNT_FILE"))
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path.write_text(json.dumps({"account_id": str(account.id)}), encoding="utf-8")
    state = db.session.query(LocalBootstrapState).filter(
        LocalBootstrapState.key == LOCAL_REGISTRATION_KEY,
    ).one_or_none()
    if state is None:
        db.session.add(LocalBootstrapState(
            key=LOCAL_REGISTRATION_KEY,
            value=str(account.id),
        ))
    else:
        state.value = str(account.id)
    db.session.flush()


def test_local_registration_is_available_once(db, anonymous_client):
    _clear_local_registration_data(db)

    status_resp = anonymous_client.get("/runtime/bootstrap-status")
    assert status_resp.status_code == 200
    assert status_resp.json["code"] == HttpCode.SUCCESS
    assert status_resp.json["data"]["registration_available"] is True

    email = f"pytest_{uuid4().hex[:8]}@example.com"
    register_resp = anonymous_client.post("/auth/register", json={
        "email": email,
        "password": "pytest123",
    })
    assert register_resp.status_code == 200
    assert register_resp.json["code"] == HttpCode.SUCCESS

    locked_status_resp = anonymous_client.get("/runtime/bootstrap-status")
    assert locked_status_resp.json["data"]["registration_available"] is False
    assert locked_status_resp.json["data"]["registration_locked"] is True

    second_resp = anonymous_client.post("/auth/register", json={
        "email": f"pytest_{uuid4().hex[:8]}@example.com",
        "password": "pytest123",
    })
    assert second_resp.status_code == 200
    assert second_resp.json["code"] == HttpCode.FAIL


def test_local_bootstrap_fails_when_account_exists_without_owner(db, anonymous_client):
    _clear_local_registration_data(db)
    account = Account(email="broken_owner@example.com", name="broken_owner", avatar="")
    db.session.add(account)
    db.session.flush()

    status_resp = anonymous_client.get("/runtime/bootstrap-status")

    assert status_resp.status_code == 200
    assert status_resp.json["code"] == HttpCode.FAIL
    assert "本地账号状态异常" in status_resp.json["message"]


def test_user_runtime_config_crud_masks_api_key(db, test_account, client):
    _lock_local_account(db, test_account)

    create_resp = client.post("/runtime/configs", json={
        "config_type": "chat_model",
        "display_name": f"pytest model {uuid4().hex[:8]}",
        "url": "https://api.example.com/v1",
        "api_key": "sk-pytest-secret-key",
        "model_name": "pytest-model",
        "extra": {"temperature": 0.2},
    })
    assert create_resp.status_code == 200
    assert create_resp.json["code"] == HttpCode.SUCCESS
    config = create_resp.json["data"]
    assert config["api_key"] == "sk-p********-key"
    assert config["api_key_masked"] is True

    update_resp = client.post(f"/runtime/configs/{config['id']}", json={
        "config_type": "embedding",
        "display_name": config["display_name"],
        "url": "https://api.example.com/v1",
        "model_name": "embedding-model",
        "extra": {"dimension": 1024},
    })
    assert update_resp.status_code == 200
    assert update_resp.json["code"] == HttpCode.SUCCESS
    assert update_resp.json["data"]["config_type"] == "embedding"
    assert update_resp.json["data"]["api_key"] == "sk-p********-key"

    masked_update_resp = client.post(f"/runtime/configs/{config['id']}", json={
        "config_type": "embedding",
        "display_name": config["display_name"],
        "url": "https://api.example.com/v1",
        "api_key": "sk-p********-key",
        "model_name": "embedding-model",
        "extra": {"dimension": 1024},
    })
    assert masked_update_resp.status_code == 200
    assert masked_update_resp.json["code"] == HttpCode.SUCCESS
    db.session.expire_all()
    saved_config = db.session.get(UserRuntimeConfig, config["id"])
    assert saved_config.api_key == "sk-pytest-secret-key"

    replace_key_resp = client.post(f"/runtime/configs/{config['id']}", json={
        "config_type": "embedding",
        "display_name": config["display_name"],
        "url": "https://api.example.com/v1",
        "api_key": "sk-pytest-new-secret",
        "model_name": "embedding-model",
        "extra": {"dimension": 1024},
    })
    assert replace_key_resp.status_code == 200
    assert replace_key_resp.json["code"] == HttpCode.SUCCESS
    assert replace_key_resp.json["data"]["api_key"] == "sk-p********cret"

    list_resp = client.get("/runtime/configs", query_string={"config_type": "embedding"})
    assert list_resp.status_code == 200
    assert list_resp.json["code"] == HttpCode.SUCCESS
    assert any(item["id"] == config["id"] for item in list_resp.json["data"])

    delete_resp = client.post(f"/runtime/configs/{config['id']}/delete")
    assert delete_resp.status_code == 200
    assert delete_resp.json["code"] == HttpCode.SUCCESS


def _create_runtime_chat_config(client, provider_style: str, **overrides):
    payload = {
        "config_type": "chat_model",
        "display_name": f"pytest {provider_style} model {uuid4().hex[:8]}",
        "url": "https://api.example.com/v1",
        "api_key": f"sk-{provider_style}-pytest-key",
        "model_name": "pytest-chat-model",
        "extra": {"provider_style": provider_style},
    }
    payload.update(overrides)
    runtime_resp = client.post("/runtime/configs", json=payload)
    assert runtime_resp.status_code == 200
    assert runtime_resp.json["code"] == HttpCode.SUCCESS
    return runtime_resp.json["data"]


def test_builtin_chat_model_providers_are_langchain_backed(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-openai-pytest-key")
    monkeypatch.setenv("MOONSHOT_API_KEY", "sk-moonshot-pytest-key")
    monkeypatch.setenv("DASHSCOPE_API_KEY", "sk-dashscope-pytest-key")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-deepseek-pytest-key")
    monkeypatch.setenv("DEEPSEEK_API_BASE", "https://api.deepseek.com")
    monkeypatch.setenv("QIANFAN_API_KEY", "sk-qianfan-pytest-key")
    monkeypatch.setenv("ZHIPUAI_API_KEY", "sk-zhipu-pytest-key")
    monkeypatch.setenv("ZHIPUAI_API_BASE", "https://open.bigmodel.cn/api/paas/v4")

    from app.http.module import injector
    from internal.core.language_model import LanguageModelManager
    from langchain_community.chat_models.moonshot import MoonshotChat
    from langchain_community.chat_models.tongyi import ChatTongyi
    from langchain_deepseek import ChatDeepSeek
    from langchain_ollama import ChatOllama
    from langchain_openai import ChatOpenAI
    from langchain_openai.chat_models.base import BaseChatOpenAI

    expected_langchain_base_by_provider = {
        "openai": ChatOpenAI,
        "moonshot": MoonshotChat,
        "tongyi": ChatTongyi,
        "ollama": ChatOllama,
        "deepseek": ChatDeepSeek,
        "wenxin_v2": BaseChatOpenAI,
        "zhipu": BaseChatOpenAI,
    }
    language_model_manager = injector.get(LanguageModelManager)

    for provider in language_model_manager.get_providers():
        expected_base = expected_langchain_base_by_provider[provider.name]
        for model_entity in provider.get_model_entities():
            model_class = provider.get_model_class(model_entity.model_type)
            assert model_class is not None
            llm = model_class(
                **model_entity.attributes,
                features=model_entity.features,
                metadata=model_entity.metadata,
            )

            assert isinstance(llm, expected_base), f"{provider.name}/{model_entity.model_name}"
            assert llm.features == model_entity.features
            assert llm.metadata == model_entity.metadata


def test_runtime_openai_compatible_chat_model_uses_langchain_openai(db, test_account, client):
    _lock_local_account(db, test_account)
    runtime_config = _create_runtime_chat_config(
        client,
        "openai",
        url="https://api.openai.example/v1",
        api_key="sk-openai-pytest-key",
        model_name="gpt-4o-mini",
        extra={
            "provider_style": "openai",
            "default_headers": {"X-Provider": "pytest"},
        },
    )

    from app.http.module import injector
    from internal.service import LanguageModelService

    language_model_service = injector.get(LanguageModelService)
    llm = language_model_service.load_language_model({
        "runtime_config_id": runtime_config["id"],
        "account_id": str(test_account.id),
        "parameters": {
            "temperature": 0.25,
            "max_tokens": 1234,
        },
    })

    assert isinstance(llm, OpenAIChatModel)
    assert llm.model_name == "gpt-4o-mini"
    assert str(llm.openai_api_base) == "https://api.openai.example/v1"
    openai_api_key = cast(SecretStr, llm.openai_api_key)
    assert openai_api_key.get_secret_value() == "sk-openai-pytest-key"
    assert llm.default_headers == {"X-Provider": "pytest"}
    assert llm.temperature == 0.25
    assert llm.max_tokens == 1234
    assert llm.metadata["provider_style"] == "openai"


def test_runtime_openrouter_chat_model_uses_langchain_openai_headers(db, test_account, client):
    _lock_local_account(db, test_account)
    runtime_config = _create_runtime_chat_config(
        client,
        "openrouter",
        url="https://openrouter.ai/api/v1",
        api_key="sk-openrouter-pytest-key",
        model_name="anthropic/claude-3.5-sonnet",
        extra={
            "provider_style": "openrouter",
            "default_headers": {"X-Title": "pytest-title"},
        },
    )

    from app.http.module import injector
    from internal.service import LanguageModelService

    language_model_service = injector.get(LanguageModelService)
    llm = language_model_service.load_language_model({
        "runtime_config_id": runtime_config["id"],
        "account_id": str(test_account.id),
        "parameters": {},
    })

    assert isinstance(llm, OpenAIChatModel)
    assert llm.model_name == "anthropic/claude-3.5-sonnet"
    assert str(llm.openai_api_base) == "https://openrouter.ai/api/v1"
    assert llm.default_headers == {
        "HTTP-Referer": "https://babel-agent-os.local/",
        "X-Title": "pytest-title",
    }
    assert llm.metadata["provider_style"] == "openrouter"


def test_runtime_anthropic_chat_model_uses_langchain_anthropic(db, test_account, client):
    _lock_local_account(db, test_account)
    runtime_config = _create_runtime_chat_config(
        client,
        "anthropic",
        url="https://api.anthropic.com",
        api_key="sk-ant-pytest-key",
        model_name="claude-3-5-sonnet-latest",
        extra={"provider_style": "anthropic", "tool_call": False},
    )

    from app.http.module import injector
    from internal.service import LanguageModelService

    language_model_service = injector.get(LanguageModelService)
    llm = language_model_service.load_language_model({
        "runtime_config_id": runtime_config["id"],
        "account_id": str(test_account.id),
        "parameters": {
            "temperature": 0.1,
            "max_tokens": 2048,
        },
    })

    assert isinstance(llm, AnthropicChatModel)
    assert llm.model == "claude-3-5-sonnet-latest"
    assert str(llm.anthropic_api_url) == "https://api.anthropic.com"
    assert llm.anthropic_api_key is not None
    assert llm.anthropic_api_key.get_secret_value() == "sk-ant-pytest-key"
    assert llm.temperature == 0.1
    assert llm.max_tokens == 2048
    assert llm.features == [ModelFeature.AGENT_THOUGHT, ModelFeature.IMAGE_INPUT]
    assert llm.metadata["provider_style"] == "anthropic"


def test_runtime_gemini_chat_model_uses_langchain_google_genai(db, test_account, client):
    _lock_local_account(db, test_account)
    runtime_config = _create_runtime_chat_config(
        client,
        "gemini",
        url="https://generativelanguage.googleapis.com",
        api_key="AIzaSyDUMMYDUMMYDUMMYDUMMYDUMMYDUMMY",
        model_name="gemini-2.0-flash",
        extra={"provider_style": "gemini"},
    )

    from app.http.module import injector
    from internal.service import LanguageModelService

    language_model_service = injector.get(LanguageModelService)
    llm = language_model_service.load_language_model({
        "runtime_config_id": runtime_config["id"],
        "account_id": str(test_account.id),
        "parameters": {
            "temperature": 0.35,
            "max_tokens": 4096,
        },
    })

    assert isinstance(llm, GeminiChatModel)
    assert llm.model == "gemini-2.0-flash"
    assert llm.base_url == {"api_endpoint": "https://generativelanguage.googleapis.com"}
    assert llm.google_api_key is not None
    assert llm.google_api_key.get_secret_value() == "AIzaSyDUMMYDUMMYDUMMYDUMMYDUMMYDUMMY"
    assert llm.temperature == 0.35
    assert llm.max_output_tokens == 4096
    assert llm.metadata["provider_style"] == "gemini"


def test_runtime_ollama_chat_model_uses_langchain_ollama(db, test_account, client):
    _lock_local_account(db, test_account)

    runtime_config = _create_runtime_chat_config(
        client,
        "llama",
        url="http://localhost:11434/v1",
        api_key="",
        model_name="qwen2.5:7b",
        extra={"provider_style": "llama"},
    )

    from app.http.module import injector
    from internal.service import LanguageModelService

    language_model_service = injector.get(LanguageModelService)
    llm = language_model_service.load_language_model({
        "runtime_config_id": runtime_config["id"],
        "account_id": str(test_account.id),
        "parameters": {
            "temperature": 0.2,
            "max_tokens": 2048,
        },
    })

    assert isinstance(llm, OllamaChatModel)
    assert llm.model == "qwen2.5:7b"
    assert llm.base_url == "http://localhost:11434"
    assert llm.temperature == 0.2
    assert llm.num_predict == 2048
    assert llm.metadata["provider_style"] == "ollama"


def test_runtime_ollama_cloud_api_uses_auth_header(db, test_account, client):
    _lock_local_account(db, test_account)

    runtime_config = _create_runtime_chat_config(
        client,
        "ollama",
        url="https://ollama.com/api",
        api_key="ollama-pytest-key",
        model_name="gpt-oss:120b",
        extra={"provider_style": "ollama"},
    )

    from app.http.module import injector
    from internal.service import LanguageModelService

    language_model_service = injector.get(LanguageModelService)
    llm = language_model_service.load_language_model({
        "runtime_config_id": runtime_config["id"],
        "account_id": str(test_account.id),
        "parameters": {},
    })

    assert isinstance(llm, OllamaChatModel)
    assert llm.base_url == "https://ollama.com"
    assert llm.client_kwargs is not None
    assert llm.client_kwargs["headers"]["Authorization"] == "Bearer ollama-pytest-key"


def test_chat_service_draft_config_accepts_user_runtime_chat_model(db, test_account, client):
    _lock_local_account(db, test_account)

    runtime_resp = client.post("/runtime/configs", json={
        "config_type": "chat_model",
        "display_name": f"pytest app model {uuid4().hex[:8]}",
        "url": "https://api.example.com/v1",
        "api_key": "sk-pytest-secret-key",
        "model_name": "pytest-chat-model",
        "extra": {"provider_style": "openai"},
    })
    assert runtime_resp.status_code == 200
    assert runtime_resp.json["code"] == HttpCode.SUCCESS
    runtime_config = runtime_resp.json["data"]

    create_chat_service_resp = client.post("/chat-services", json={
        "name": f"pytest_runtime_chat_service_{uuid4().hex[:8]}",
        "icon": "https://cdn.imooc.com/icon.png",
        "description": "pytest runtime model app",
    })
    assert create_chat_service_resp.status_code == 200
    assert create_chat_service_resp.json["code"] == HttpCode.SUCCESS
    chat_service_id = create_chat_service_resp.json["data"]["id"]

    update_resp = client.post(f"/chat-services/{chat_service_id}/draft-chat-service-config", json={
        "model_config": {
            "runtime_config_id": runtime_config["id"],
            "parameters": {
                "temperature": 0.3,
                "max_tokens": 2048,
            },
        },
    })
    assert update_resp.status_code == 200
    assert update_resp.json["code"] == HttpCode.SUCCESS

    get_resp = client.get(f"/chat-services/{chat_service_id}/draft-chat-service-config")
    assert get_resp.status_code == 200
    assert get_resp.json["code"] == HttpCode.SUCCESS
    model_config = get_resp.json["data"]["model_config"]
    assert model_config["runtime_config_id"] == runtime_config["id"]
    assert model_config["account_id"] == str(test_account.id)
    assert model_config["display_name"] == runtime_config["display_name"]
    assert model_config["model"] == "pytest-chat-model"
    assert model_config["provider_style"] == "openai"
    assert model_config["parameters"]["temperature"] == 0.3
    assert model_config["parameters"]["max_tokens"] == 2048


def test_workflow_llm_node_accepts_user_runtime_chat_model(db, test_account, client):
    _lock_local_account(db, test_account)

    runtime_resp = client.post("/runtime/configs", json={
        "config_type": "chat_model",
        "display_name": f"pytest workflow model {uuid4().hex[:8]}",
        "url": "https://api.example.com/v1",
        "api_key": "sk-pytest-secret-key",
        "model_name": "pytest-workflow-model",
        "extra": {"provider_style": "openai"},
    })
    assert runtime_resp.status_code == 200
    assert runtime_resp.json["code"] == HttpCode.SUCCESS
    runtime_config = runtime_resp.json["data"]

    create_workflow_resp = client.post("/workflows", json={
        "name": f"pytest runtime workflow {uuid4().hex[:8]}",
        "tool_call_name": f"pytest_runtime_workflow_{uuid4().hex[:8]}",
        "icon": "https://cdn.imooc.com/icon.png",
        "description": "pytest runtime model workflow",
    })
    assert create_workflow_resp.status_code == 200
    assert create_workflow_resp.json["code"] == HttpCode.SUCCESS
    workflow_id = create_workflow_resp.json["data"]["id"]

    start_node_id = str(uuid4())
    llm_node_id = str(uuid4())
    end_node_id = str(uuid4())
    graph = {
        "nodes": [
            {
                "id": start_node_id,
                "node_type": "start",
                "title": "Start",
                "description": "",
                "position": {"x": 0, "y": 0},
                "inputs": [],
            },
            {
                "id": llm_node_id,
                "node_type": "llm",
                "title": "LLM",
                "description": "",
                "position": {"x": 280, "y": 0},
                "prompt": "Say hello.",
                "model_config": {
                    "runtime_config_id": runtime_config["id"],
                    "parameters": {
                        "temperature": 0.4,
                        "max_tokens": 1024,
                    },
                },
                "inputs": [],
                "outputs": [],
            },
            {
                "id": end_node_id,
                "node_type": "end",
                "title": "End",
                "description": "",
                "position": {"x": 560, "y": 0},
                "outputs": [],
            },
        ],
        "edges": [
            {
                "id": str(uuid4()),
                "source": start_node_id,
                "source_type": "start",
                "source_handle_id": None,
                "target": llm_node_id,
                "target_type": "llm",
            },
            {
                "id": str(uuid4()),
                "source": llm_node_id,
                "source_type": "llm",
                "source_handle_id": None,
                "target": end_node_id,
                "target_type": "end",
            },
        ],
    }

    update_graph_resp = client.post(f"/workflows/{workflow_id}/draft-graph", json=graph)
    assert update_graph_resp.status_code == 200
    assert update_graph_resp.json["code"] == HttpCode.SUCCESS

    get_graph_resp = client.get(f"/workflows/{workflow_id}/draft-graph")
    assert get_graph_resp.status_code == 200
    assert get_graph_resp.json["code"] == HttpCode.SUCCESS
    llm_node = next(
        node for node in get_graph_resp.json["data"]["nodes"]
        if node["node_type"] == "llm"
    )
    model_config = llm_node["model_config"]
    assert model_config["runtime_config_id"] == runtime_config["id"]
    assert model_config["account_id"] == str(test_account.id)
    assert model_config["parameters"]["temperature"] == 0.4
    assert model_config["parameters"]["max_tokens"] == 1024

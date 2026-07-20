#!/usr/bin/env python
# pyright: reportCallIssue=false
# -*- coding: utf-8 -*-
"""Minimum real-request coverage for every HTTP Handler."""

import json
from pathlib import Path
from uuid import uuid4

import pytest

from internal.model import LocalBootstrapState
from internal.service.runtime_service import LOCAL_REGISTRATION_KEY
from pkg.response import HttpCode


EXPECTED_HANDLERS = {
    "AccountHandler",
    "AIHandler",
    "AnalysisHandler",
    "ApiKeyHandler",
    "ApiToolHandler",
    "AssistantAgentHandler",
    "AudioHandler",
    "AuthHandler",
    "BuiltinChatServiceHandler",
    "BuiltinToolHandler",
    "BuiltinWorkflowHandler",
    "ChatServiceHandler",
    "ChatServiceSkillHandler",
    "CodeFirstProjectHandler",
    "ConversationHandler",
    "DatasetHandler",
    "DataAssetHandler",
    "DocumentHandler",
    "FileArtifactHandler",
    "LanguageModelHandler",
    "McpToolHandler",
    "OAuthHandler",
    "OpenAPIHandler",
    "PlatformHandler",
    "PromptHandler",
    "RuntimeHandler",
    "SegmentHandler",
    "SkillHandler",
    "SpecToGraphHandler",
    "StructuredServiceHandler",
    "UploadFileHandler",
    "UserConfigurationHandler",
    "WebChatServiceHandler",
    "WechatHandler",
    "WorkflowHandler",
}


def _handler_names(app):
    names = set()
    for view in app.view_functions.values():
        owner = getattr(view, "__self__", None)
        if owner is not None and owner.__class__.__name__.endswith("Handler"):
            names.add(owner.__class__.__name__)
    return names


def _assert_json_response(response, *, expected_code=None):
    assert response.status_code < 500, response.get_data(as_text=True)
    assert response.is_json, response.get_data(as_text=True)
    payload = response.get_json()
    assert payload.get("code") in {
        HttpCode.SUCCESS,
        HttpCode.FAIL,
        HttpCode.VALIDATE_ERROR,
        HttpCode.UNAUTHORIZED,
        HttpCode.FORBIDDEN,
        HttpCode.NOT_FOUND,
    }, payload
    if expected_code is not None:
        assert payload["code"] == expected_code, payload
    return payload


@pytest.fixture
def local_account_lock(app, db, test_account):
    lock_path = Path(app.config["BABEL_AGENT_OS_LOCAL_ACCOUNT_FILE"])
    original_exists = lock_path.exists()
    original_content = lock_path.read_bytes() if original_exists else b""
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path.write_text(json.dumps({"account_id": str(test_account.id)}), encoding="utf-8")

    state = db.session.query(LocalBootstrapState).filter(
        LocalBootstrapState.key == LOCAL_REGISTRATION_KEY,
    ).one_or_none()
    if state is None:
        db.session.add(LocalBootstrapState(
            key=LOCAL_REGISTRATION_KEY,
            value=str(test_account.id),
        ))
    else:
        state.value = str(test_account.id)
    db.session.flush()

    yield

    if original_exists:
        lock_path.write_bytes(original_content)
    elif lock_path.exists():
        lock_path.unlink()


def test_every_handler_has_a_real_interface_request(app, client, test_account, local_account_lock):
    """Exercise one safe endpoint per Handler and inspect its response body."""
    assert _handler_names(app) == EXPECTED_HANDLERS
    bootstrap = _assert_json_response(
        client.get("/runtime/bootstrap-status"),
        expected_code=HttpCode.SUCCESS,
    )
    assert bootstrap["data"]["registered_account"]["id"] == str(test_account.id)

    requests = [
        ("RuntimeHandler", client.get("/runtime/configs")),
        ("AIHandler", client.post("/ai/optimize-prompt", json={})),
        ("AccountHandler", client.get("/account")),
        ("AnalysisHandler", client.get(f"/analysis/{uuid4()}")),
        ("ApiKeyHandler", client.get("/openapi/api-keys")),
        ("ApiToolHandler", client.get("/api-tools")),
        ("AssistantAgentHandler", client.get("/assistant-agent/messages")),
        ("AudioHandler", client.post("/audio/audio-to-text", data={})),
        ("AuthHandler", client.post("/auth/password-login", json={})),
        ("BuiltinChatServiceHandler", client.get("/builtin-chat-services/categories")),
        ("BuiltinToolHandler", client.get("/builtin-tools/categories")),
        ("BuiltinWorkflowHandler", client.get("/builtin-workflows/categories")),
        ("ChatServiceHandler", client.get("/chat-services")),
        ("ChatServiceSkillHandler", client.get(f"/chat-services/{uuid4()}/skills")),
        ("CodeFirstProjectHandler", client.get(f"/agentos/code-projects/{uuid4()}")),
        (
            "ConversationHandler",
            client.get(
                f"/conversations/{uuid4()}/messages",
                query_string={"current_page": 1, "page_size": 20},
            ),
        ),
        ("DatasetHandler", client.get("/datasets")),
        ("DataAssetHandler", client.get("/data-assets")),
        (
            "DocumentHandler",
            client.get(
                f"/datasets/{uuid4()}/documents",
                query_string={"current_page": 1, "page_size": 20},
            ),
        ),
        ("FileArtifactHandler", client.get(f"/artifacts/{uuid4()}/download")),
        ("LanguageModelHandler", client.get("/language-models")),
        ("McpToolHandler", client.get("/mcp-tools")),
        ("OAuthHandler", client.post("/oauth/authorize/github", json={})),
        ("OpenAPIHandler", client.post("/openapi/chat", json={})),
        ("PlatformHandler", client.get(f"/platform/{uuid4()}/channels")),
        ("PromptHandler", client.get("/prompts")),
        (
            "SegmentHandler",
            client.get(
                f"/datasets/{uuid4()}/documents/{uuid4()}/segments",
                query_string={"current_page": 1, "page_size": 20},
            ),
        ),
        ("SkillHandler", client.get("/skills")),
        ("SpecToGraphHandler", client.get("/agentos/solution-assets")),
        ("StructuredServiceHandler", client.get("/structured-services")),
        ("UploadFileHandler", client.get("/upload-files/check-image-text")),
        ("UserConfigurationHandler", client.get("/configurations/templates")),
        ("WebChatServiceHandler", client.get("/web-chat-services/handler-coverage")),
        ("WechatHandler", client.get(f"/wechat/{uuid4()}")),
        ("WorkflowHandler", client.get("/workflows")),
    ]

    assert {name for name, _ in requests} == EXPECTED_HANDLERS
    for handler, response in requests:
        try:
            _assert_json_response(response)
        except AssertionError as error:
            raise AssertionError(f"{handler}: {error}") from error


def test_user_configuration_api_keeps_system_paths_hidden(client):
    templates = _assert_json_response(client.get("/configurations/templates"), expected_code=HttpCode.SUCCESS)
    assert all(
        field["visibility"] != "hidden" and field["editable_scope"] == "account"
        for template in templates["data"]
        for field in template["fields"]
    )
    _assert_json_response(client.get("/configurations/profiles"), expected_code=HttpCode.SUCCESS)

    create_response = client.post("/configurations/profiles", json={
        "namespace": "local_files",
        "display_name": "should-not-write-system-path",
        "values": {"base_directory": "/tmp/should-not-write"},
        "enabled": True,
    })
    _assert_json_response(create_response, expected_code=HttpCode.FORBIDDEN)

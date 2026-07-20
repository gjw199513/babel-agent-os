from __future__ import annotations

from internal.model import ChatService, ToolProvider


def _manifest():
    return {
        "version": 1,
        "executable": "python",
        "operations": [{
            "name": "version",
            "description": "显示 Python 版本",
            "argv": ["--version"],
            "effect": "read",
            "path_args": [],
            "args_schema": {},
        }],
    }


def test_cli_provider_crud_and_validation(client, db):
    response = client.post("/tools/validate", json={"source_type": "cli", "cli_manifest": _manifest()})
    assert response.status_code == 200
    assert response.get_json()["data"][0]["tool_key"] == "version"

    response = client.post("/tools", json={"source_type": "cli", "name": "Python CLI", "description": "test", "cli_manifest": _manifest()})
    assert response.status_code == 200
    provider = response.get_json()["data"][0]
    assert provider["source_type"] == "cli"
    assert provider["tools"][0]["tool_key"] == "version"

    listed = client.get("/tools", query_string={"source_type": "cli", "current_page": 1, "page_size": 20})
    assert listed.status_code == 200
    assert any(item["id"] == provider["id"] for item in listed.get_json()["data"]["list"])


def test_cli_policy_and_run_endpoint(client, db, test_account, monkeypatch):
    service = ChatService(account_id=test_account.id, name="CLI test service", status="draft")
    db.session.add(service)
    db.session.flush()
    provider = ToolProvider(
        account_id=test_account.id,
        source_type="cli",
        name="Python CLI",
        description="test",
        transport="process",
        url="python",
        config={"executable": "python", "manifest": _manifest()},
    )
    db.session.add(provider)
    db.session.flush()
    from internal.model import Tool
    db.session.add(Tool(
        account_id=test_account.id,
        provider_id=provider.id,
        source_type="cli",
        tool_key="version",
        name="version",
        tool_metadata={"effect": "read", "path_args": [], "argv": ["--version"]},
    ))
    db.session.flush()

    policy = client.get(f"/chat-services/{service.id}/cli-policy")
    assert policy.status_code == 200
    assert policy.get_json()["data"]["mode"] == "workspace_only"

    monkeypatch.setattr(
        "internal.handler.cli_handler.choose_local_directories",
        lambda: ["/Users/example/Documents", "/Users/example/Projects"],
    )
    picker = client.post(f"/chat-services/{service.id}/cli-policy/select-folders")
    assert picker.status_code == 200
    assert picker.get_json()["data"]["selected_roots"] == [
        "/Users/example/Documents",
        "/Users/example/Projects",
    ]

    result = client.post(f"/cli-tools/{provider.id}/run", json={"chat_service_id": str(service.id), "tool_key": "version"})
    assert result.status_code == 200
    assert result.get_json()["data"]["returncode"] == 0

from __future__ import annotations

import json
import os
from pathlib import Path
from uuid import uuid4

import pytest
from flask import Flask

from internal.cli.cli_runtime import (
    CLIAuthorizationRequired,
    CLIRuntime,
    CLIValidationError,
    CLIPolicyStore,
    choose_local_directories,
    discover_clis,
    normalize_manifest,
    scan_manifest,
)


@pytest.fixture
def cli_app(tmp_path, monkeypatch):
    app = Flask("cli-test")
    app.config["BABEL_AGENT_OS_LOCAL_FILES_DIR"] = str(tmp_path)
    monkeypatch.setenv("JWT_SECRET_KEY", "cli-test-secret")
    return app


def manifest(executable="python"):
    return {
        "version": 1,
        "executable": executable,
        "operations": [
            {
                "name": "echo",
                "description": "print one value",
                "argv": ["-c", "print(__import__('sys').argv[2])", "--", "{value}"],
                "args_schema": {"value": {"type": "string"}},
                "effect": "read",
                "path_args": [],
            },
            {
                "name": "write",
                "description": "write a file",
                "argv": ["-c", "import pathlib,sys; pathlib.Path(sys.argv[2]).write_text('ok')", "--", "{path}"],
                "args_schema": {"path": {"type": "string"}},
                "effect": "write",
                "path_args": ["path"],
            },
        ],
    }


def test_manifest_validation_and_risk_scan():
    normalized = normalize_manifest(manifest())
    assert normalized["operations"][0]["name"] == "echo"
    assert scan_manifest({"executable": "x", "operations": [{"argv": ["rm -rf /"]}]})[0]["code"] == "recursive_delete"
    with pytest.raises(CLIValidationError):
        normalize_manifest({"executable": "python", "operations": [{"name": "bad", "argv": ["{path}"], "path_args": ["other"]}]})


def test_policy_is_encrypted_and_account_scoped(cli_app):
    account_id = uuid4()
    service_id = uuid4()
    with cli_app.app_context():
        store = CLIPolicyStore(account_id, service_id)
        saved = store.save({"mode": "selected_roots", "selected_roots": ["/tmp"]})
        assert saved["mode"] == "selected_roots"
        assert store.path.exists()
        assert b"selected_roots" not in store.path.read_bytes()
        assert store.public()["selected_roots"]
        with pytest.raises(CLIValidationError):
            CLIPolicyStore(uuid4(), service_id).load()


def test_runtime_defaults_to_workspace_and_supports_persistent_grants(cli_app, tmp_path):
    account_id = uuid4()
    service_id = uuid4()
    runtime = CLIRuntime()
    with cli_app.app_context():
        workspace = Path(cli_app.config["BABEL_AGENT_OS_LOCAL_FILES_DIR"]) / "chat-services" / str(service_id)
        workspace.mkdir(parents=True)
        result = runtime.run(
            account_id=account_id,
            chat_service_id=service_id,
            provider_id="provider",
            provider_config={"executable": "python", "manifest": manifest()},
            operation={"name": "echo"},
            args={"value": "ok"},
        )
        assert result["returncode"] == 0
        assert result["stdout"].strip() == "ok"

        outside = tmp_path / "outside.txt"
        with pytest.raises(CLIAuthorizationRequired):
            runtime.run(
                account_id=account_id,
                chat_service_id=service_id,
                provider_id="provider",
                provider_config={"executable": "python", "manifest": manifest()},
                operation={"name": "write"},
                args={"path": str(outside)},
            )
        result = runtime.run(
            account_id=account_id,
            chat_service_id=service_id,
            provider_id="provider",
            provider_config={"executable": "python", "manifest": manifest()},
            operation={"name": "write"},
            args={"path": str(workspace / "out.txt")},
            authorization="operation",
        )
        assert result["returncode"] == 0
        assert (workspace / "out.txt").read_text() == "ok"
        result = runtime.run(
            account_id=account_id,
            chat_service_id=service_id,
            provider_id="provider",
            provider_config={"executable": "python", "manifest": manifest()},
            operation={"name": "write"},
            args={"path": str(workspace / "out-2.txt")},
        )
        assert result["returncode"] == 0
        audit = workspace / "cli-audit.log"
        assert audit.exists()
        assert "out.txt" not in audit.read_text()


def test_discovery_is_path_based():
    found = discover_clis(["python", "definitely-not-a-real-cli"])
    assert found and found[0]["path"]


def test_choose_local_directories_returns_unique_resolved_paths(cli_app, tmp_path, monkeypatch):
    first = tmp_path / "first"
    second = tmp_path / "second"
    first.mkdir()
    second.mkdir()

    class Completed:
        returncode = 0
        stdout = f"{first}\n{second}\n{first}\n"
        stderr = ""

    def fake_run(command, **kwargs):
        assert command[0] == "osascript"
        assert "multiple selections allowed" in command[2]
        return Completed()

    monkeypatch.setattr("internal.cli.cli_runtime.sys.platform", "darwin")
    monkeypatch.setattr("internal.cli.cli_runtime.subprocess.run", fake_run)
    with cli_app.app_context():
        assert choose_local_directories() == [str(first.resolve()), str(second.resolve())]

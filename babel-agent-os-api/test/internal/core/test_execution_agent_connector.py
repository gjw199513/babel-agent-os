from pathlib import Path

import pytest

from internal.core.agentos.execution_agent_connector import ExecutionAgentConnector, ExecutionConnectorError


def test_connector_isolates_workspace_and_allowlists_checks(tmp_path: Path):
    source = tmp_path / "source"
    source.mkdir()
    (source / "app.py").write_text("print('ok')\n", encoding="utf-8")
    connector = ExecutionAgentConnector(tmp_path / "runs", max_seconds=5)
    workspace = connector.create_workspace(source, "run-001")
    assert (workspace / "app.py").exists()
    changed = connector.write_file(workspace, "app.py", "print('changed')\n")
    assert changed["changed"] is True
    assert "changed" in connector.read_file(workspace, "app.py")
    assert connector.run_check(workspace, "compile")["status"] == "passed"
    assert connector.export_trace()["network_enabled"] is False
    with pytest.raises(ExecutionConnectorError):
        connector.run_check(workspace, "shell", extra_args=["rm", "-rf", "/"])
    with pytest.raises(ExecutionConnectorError):
        connector.read_file(workspace, "../source/app.py")

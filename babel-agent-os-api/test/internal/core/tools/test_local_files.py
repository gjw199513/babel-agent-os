# pyright: reportArgumentType=false, reportGeneralTypeIssues=false
import json
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from langchain_core.tools import ToolException

from internal.core.tools.builtin_tools.providers.local_files.local_files import (
    CopyToWorkspaceTool,
    DeleteLocalFileTool,
    ListLocalDirectoryTool,
    ReadLocalPathTool,
    ReadUploadedFileTool,
    ReadUploadedFolderTool,
    read_uploaded_file,
    read_uploaded_folder,
)
from internal.service.builtin_tool_service import BuiltinToolService
from internal.model import SystemConfigurationValue
from internal.service.file_artifact_service import FileArtifactService
from internal.service.user_configuration_service import UserConfigurationService


@pytest.fixture
def workspace_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "babel-agent-os-files"
    root.mkdir()
    monkeypatch.setenv("BABEL_AGENT_OS_LOCAL_FILES_DIR", str(root))
    return root


def test_read_uploaded_file_and_folder(workspace_dir: Path):
    (workspace_dir / "imports").mkdir()
    first = workspace_dir / "imports" / "first.txt"
    second = workspace_dir / "imports" / "second.md"
    first.write_text("第一份内容", encoding="utf-8")
    second.write_text("# 第二份内容", encoding="utf-8")

    single = json.loads(ReadUploadedFileTool().invoke({"file": {"key": "imports/first.txt"}}))
    folder = json.loads(
        ReadUploadedFolderTool().invoke(
            {
                "files": [
                    {"key": "imports/first.txt", "relative_path": "资料/first.txt"},
                    {"key": "imports/second.md", "relative_path": "资料/second.md"},
                ],
            }
        )
    )

    assert single["content"] == "第一份内容"
    assert single["file_url"].endswith("/upload-files/local/imports/first.txt")
    assert [item["relative_path"] for item in folder["files"]] == ["资料/first.txt", "资料/second.md"]
    assert [item["content"] for item in folder["files"]] == ["第一份内容", "# 第二份内容"]


def test_uploaded_file_schema_is_exposed_as_workflow_file_types():
    single_inputs = BuiltinToolService.get_tool_inputs(read_uploaded_file)
    folder_inputs = BuiltinToolService.get_tool_inputs(read_uploaded_folder)

    assert single_inputs[0]["type"] == "file"
    assert folder_inputs[0]["type"] == "list[file]"


def test_external_path_requires_explicit_authorisation(workspace_dir: Path, tmp_path: Path):
    external_file = tmp_path / "external.txt"
    external_file.write_text("外部路径内容", encoding="utf-8")
    tool = ReadLocalPathTool()

    with pytest.raises(ToolException, match="allow_external_path"):
        tool._run(str(external_file))

    result = json.loads(tool.invoke({"path": str(external_file), "allow_external_path": True}))
    assert result["content"] == "外部路径内容"
    assert "file_url" not in result


def test_directory_copy_and_recoverable_delete(workspace_dir: Path, tmp_path: Path):
    external_dir = tmp_path / "materials"
    external_dir.mkdir()
    external_file = external_dir / "source.txt"
    external_file.write_text("需要复制的文件", encoding="utf-8")

    listing = json.loads(
        ListLocalDirectoryTool().invoke(
            {"path": str(external_dir), "allow_external_path": True}
        )
    )
    copied = json.loads(
        CopyToWorkspaceTool().invoke(
            {
                "source_path": str(external_file),
                "destination_key": "workflow-outputs/copied.txt",
                "allow_external_path": True,
            }
        )
    )
    deleted = json.loads(
        DeleteLocalFileTool().invoke(
            {
                "path": "workflow-outputs/copied.txt",
                "confirm_delete": True,
            }
        )
    )

    assert listing["entries"] == [{"name": "source.txt", "kind": "file", "size": len("需要复制的文件".encode())}]
    assert copied["key"] == "workflow-outputs/copied.txt"
    assert copied["file_url"].endswith("/upload-files/local/workflow-outputs/copied.txt")
    assert not (workspace_dir / "workflow-outputs" / "copied.txt").exists()
    assert deleted["deleted"] is True
    assert deleted["permanently_deleted"] is False
    assert (workspace_dir / deleted["trash_key"]).exists()


def test_account_workspace_prefix_blocks_other_users(workspace_dir: Path, tmp_path: Path):
    account_id = uuid4()
    other_account_id = uuid4()
    external_file = tmp_path / "source.txt"
    external_file.write_text("用户自己的文件", encoding="utf-8")
    prefix = f"accounts/{account_id}"

    copied = json.loads(
        CopyToWorkspaceTool(
            account_id=str(account_id),
            storage_root=str(workspace_dir),
            storage_key_prefix=prefix,
        ).invoke({
            "source_path": str(external_file),
            "destination_key": "outputs/result.txt",
            "allow_external_path": True,
        })
    )

    assert copied["key"] == f"{prefix}/outputs/result.txt"
    assert (workspace_dir / copied["key"]).read_text(encoding="utf-8") == "用户自己的文件"
    with pytest.raises(ToolException, match="不属于当前用户工作区"):
        ReadUploadedFileTool(
            account_id=str(other_account_id),
            storage_root=str(workspace_dir),
            storage_key_prefix=f"accounts/{other_account_id}",
        ).invoke({"file": {"key": copied["key"]}})


def test_local_files_root_is_hidden_system_configuration(app, db, test_account, tmp_path: Path):
    service = UserConfigurationService(db)

    base_directory = service.get_local_files_base_directory()
    root = service.resolve_local_files_workspace(test_account.id)
    template = service.ensure_local_files_template()
    fields = service.list_fields(template.id)

    # The initialization value is database-owned after its first seed. Tests
    # must validate that stable runtime contract instead of overwriting it with
    # a transient application setting on every run.
    assert root == (base_directory / "accounts" / str(test_account.id)).resolve()
    assert fields[0].field_key == "base_directory"
    assert fields[0].validation["visibility"] == "hidden"
    assert fields[0].validation["editable_scope"] == "system"
    assert db.session.query(SystemConfigurationValue).filter(
        SystemConfigurationValue.namespace == "local_files",
        SystemConfigurationValue.config_key == "base_directory",
    ).one().value["value"] == str(base_directory)
    assert service.list_profiles(test_account, "local_files") == []


def test_workspace_copy_returns_an_owned_artifact_url(db, test_account, tmp_path: Path):
    source = tmp_path / "input.txt"
    source.write_text("可下载文件", encoding="utf-8")
    storage_root = tmp_path / "storage"
    tool = CopyToWorkspaceTool(
        account_id=str(test_account.id),
        storage_root=str(storage_root),
        storage_key_prefix=f"accounts/{test_account.id}",
    )
    tool._file_artifact_service = FileArtifactService(db)

    copied = json.loads(tool.invoke({
        "source_path": str(source),
        "destination_key": "outputs/download.txt",
        "allow_external_path": True,
    }))

    artifact = FileArtifactService(db).get_artifact(UUID(copied["artifact_id"]), test_account)
    assert copied["file_url"] == f"/artifacts/{artifact.id}/download"
    assert str(artifact.storage_key).endswith("/outputs/download.txt")


def test_artifact_download_checks_the_current_user(app, client, db, test_account, tmp_path: Path):
    app.config["BABEL_AGENT_OS_LOCAL_FILES_DIR"] = str(tmp_path / "artifact-root")
    root = UserConfigurationService(db).resolve_local_files_workspace(test_account.id)
    key = f"accounts/{test_account.id}/outputs/export.txt"
    path = root / "outputs" / "export.txt"
    path.parent.mkdir(parents=True)
    path.write_text("下载内容", encoding="utf-8")
    artifact = FileArtifactService(db).create_or_update(
        test_account.id,
        key,
        name="export.txt",
        mime_type="text/plain",
        size=path.stat().st_size,
        source_type="test",
    )

    response = client.get(f"/artifacts/{artifact.id}/download")

    assert response.status_code == 200
    assert response.data == "下载内容".encode("utf-8")

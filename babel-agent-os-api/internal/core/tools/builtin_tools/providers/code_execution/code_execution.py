from pathlib import Path
from typing import Any, Type

from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field
from internal.lib.helper import add_attribute
from internal.core.agentos.execution_agent_connector import ExecutionAgentConnector


def _connector(root: str, max_seconds: int = 30) -> ExecutionAgentConnector:
    return ExecutionAgentConnector(Path(root).resolve(), max_seconds=max_seconds, network_enabled=False)


def _create_workspace(workspace_root: str, run_id: str, source_dir: str = "", max_seconds: int = 30, **_: Any) -> dict[str, Any]:
    path = _connector(workspace_root, max_seconds).create_workspace(Path(source_dir) if source_dir else None, run_id)
    return {"status": "created", "workspace": str(path), "network_enabled": False, "publish_allowed": False}


def _read_workspace_file(workspace_root: str, workspace: str, relative: str, **_: Any) -> dict[str, Any]:
    connector = _connector(workspace_root)
    path = Path(workspace).resolve()
    return {"path": relative, "content": connector.read_file(path, relative)}


def _write_workspace_file(workspace_root: str, workspace: str, relative: str, content: str, **_: Any) -> dict[str, Any]:
    connector = _connector(workspace_root)
    return connector.write_file(Path(workspace).resolve(), relative, content)


def _run_workspace_check(workspace_root: str, workspace: str, check: str, extra_args: list[str] | None = None, max_seconds: int = 30, **_: Any) -> dict[str, Any]:
    connector = _connector(workspace_root, max_seconds)
    return connector.run_check(Path(workspace).resolve(), check, extra_args=extra_args)


class WorkspaceArgs(BaseModel):
    workspace_root: str = Field(description="受控 Worker 根目录")
    run_id: str = Field(description="本次任务 ID")
    source_dir: str = Field(default="", description="待复制源目录")
    max_seconds: int = Field(default=30)


class FileArgs(BaseModel):
    workspace_root: str
    workspace: str
    relative: str


class WriteFileArgs(FileArgs):
    content: str


class CheckArgs(BaseModel):
    workspace_root: str
    workspace: str
    check: str
    extra_args: list[str] = Field(default_factory=list)
    max_seconds: int = 30


class CreateWorkspaceTool(BaseTool):
    name: str = "create_workspace"
    description: str = "创建无网络隔离代码工作区"
    args_schema: Type[BaseModel] = WorkspaceArgs
    def _run(self, workspace_root: str, run_id: str, source_dir: str = "", max_seconds: int = 30) -> dict[str, Any]:
        return _create_workspace(workspace_root, run_id, source_dir, max_seconds)


class ReadWorkspaceFileTool(BaseTool):
    name: str = "read_workspace_file"
    description: str = "读取工作区相对路径"
    args_schema: Type[BaseModel] = FileArgs
    def _run(self, workspace_root: str, workspace: str, relative: str) -> dict[str, Any]:
        return _read_workspace_file(workspace_root, workspace, relative)


class WriteWorkspaceFileTool(BaseTool):
    name: str = "write_workspace_file"
    description: str = "写入工作区并返回 diff"
    args_schema: Type[BaseModel] = WriteFileArgs
    def _run(self, workspace_root: str, workspace: str, relative: str, content: str) -> dict[str, Any]:
        return _write_workspace_file(workspace_root, workspace, relative, content)


class RunWorkspaceCheckTool(BaseTool):
    name: str = "run_workspace_check"
    description: str = "运行 compile/pytest/unittest/diff_check 白名单"
    args_schema: Type[BaseModel] = CheckArgs
    def _run(self, workspace_root: str, workspace: str, check: str, extra_args: list[str] | None = None, max_seconds: int = 30) -> dict[str, Any]:
        return _run_workspace_check(workspace_root, workspace, check, extra_args or [], max_seconds)


@add_attribute("args_schema", WorkspaceArgs)
def create_workspace(**kwargs: Any) -> BaseTool:
    return CreateWorkspaceTool()


@add_attribute("args_schema", FileArgs)
def read_workspace_file(**kwargs: Any) -> BaseTool:
    return ReadWorkspaceFileTool()


@add_attribute("args_schema", WriteFileArgs)
def write_workspace_file(**kwargs: Any) -> BaseTool:
    return WriteWorkspaceFileTool()


@add_attribute("args_schema", CheckArgs)
def run_workspace_check(**kwargs: Any) -> BaseTool:
    return RunWorkspaceCheckTool()

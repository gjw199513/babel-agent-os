#!/usr/bin/env python
"""Restricted execution connector for lesson 16/17 code-agent scenarios.

This is intentionally a small Worker-facing API.  It never accepts a shell
string from an Agent; commands are selected from an allow-list and every task
gets a fresh workspace copy.  Publishing remains outside this connector.
"""

from __future__ import annotations

import difflib
import json
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class ExecutionConnectorError(RuntimeError):
    """A requested workspace action is outside the sandbox contract."""


ALLOWED_CHECKS: dict[str, tuple[str, ...]] = {
    "compile": (sys.executable, "-m", "compileall", "-q", "."),
    "pytest": (sys.executable, "-m", "pytest", "-q"),
    "unittest": (sys.executable, "-m", "unittest", "discover", "-q"),
    "diff_check": ("git", "diff", "--check"),
}
MAX_FILE_BYTES = 200_000
MAX_OUTPUT_BYTES = 100_000


@dataclass
class ExecutionAgentConnector:
    root: Path
    max_seconds: int = 30
    network_enabled: bool = False
    command_log: list[dict[str, Any]] = field(default_factory=list)

    def create_workspace(self, source: Path | None, run_id: str) -> Path:
        """Create a run-isolated workspace, copying source if supplied."""
        if not run_id or "/" in run_id or ".." in run_id:
            raise ExecutionConnectorError("run_id 非法")
        workspace = (self.root / run_id).resolve()
        if self.root.resolve() not in workspace.parents:
            raise ExecutionConnectorError("工作区越界")
        if workspace.exists():
            raise ExecutionConnectorError("run workspace already exists")
        workspace.mkdir(parents=True)
        if source:
            source = Path(source).resolve()
            if not source.is_dir():
                raise ExecutionConnectorError("source 必须是目录")
            shutil.copytree(source, workspace, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".venv", "__pycache__", ".git"))
        return workspace

    def _path(self, workspace: Path, relative: str) -> Path:
        if not relative or Path(relative).is_absolute() or ".." in Path(relative).parts:
            raise ExecutionConnectorError("只能访问工作区内的相对路径")
        target = (workspace / relative).resolve()
        if workspace.resolve() not in target.parents and target != workspace.resolve():
            raise ExecutionConnectorError("文件路径越界")
        return target

    def read_file(self, workspace: Path, relative: str) -> str:
        target = self._path(workspace, relative)
        if not target.is_file():
            raise ExecutionConnectorError("文件不存在")
        if target.stat().st_size > MAX_FILE_BYTES:
            raise ExecutionConnectorError("文件超过读取上限")
        return target.read_text(encoding="utf-8")

    def write_file(self, workspace: Path, relative: str, content: str) -> dict[str, Any]:
        if not isinstance(content, str) or len(content.encode("utf-8")) > MAX_FILE_BYTES:
            raise ExecutionConnectorError("写入内容超过上限")
        target = self._path(workspace, relative)
        before = target.read_text(encoding="utf-8") if target.is_file() else ""
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return {"path": relative, "bytes": len(content.encode("utf-8")), "changed": before != content, "diff": "".join(difflib.unified_diff(before.splitlines(True), content.splitlines(True), fromfile=relative, tofile=relative))}

    def run_check(self, workspace: Path, check: str, *, extra_args: list[str] | None = None) -> dict[str, Any]:
        command = ALLOWED_CHECKS.get(check)
        if not command:
            raise ExecutionConnectorError(f"不允许的检查命令：{check}")
        args = list(command)
        if extra_args:
            if check not in {"pytest", "unittest"}:
                raise ExecutionConnectorError("该检查不接受额外参数")
            args.extend(str(item) for item in extra_args)
        started = time.monotonic()
        try:
            result = subprocess.run(args, cwd=workspace, capture_output=True, text=True, timeout=self.max_seconds, check=False, env={"PATH": "/usr/bin:/bin:/usr/local/bin", "PYTHONNOUSERSITE": "1"})
            stdout = (result.stdout or "")[-MAX_OUTPUT_BYTES:]
            stderr = (result.stderr or "")[-MAX_OUTPUT_BYTES:]
            status = "passed" if result.returncode == 0 else "failed"
        except subprocess.TimeoutExpired as exc:
            stdout = str(exc.stdout or "")[-MAX_OUTPUT_BYTES:]
            stderr = "执行超时"
            result = None
            status = "timed_out"
        record = {"check": check, "command": list(args), "status": status, "returncode": getattr(result, "returncode", None), "stdout": stdout, "stderr": stderr, "duration_ms": round((time.monotonic() - started) * 1000)}
        self.command_log.append(record)
        return record

    def inspect(self, workspace: Path) -> dict[str, Any]:
        """Return traceable files, checks and git diff; no publish operation."""
        files = sorted(str(path.relative_to(workspace)) for path in workspace.rglob("*") if path.is_file() and ".git" not in path.parts)
        diff = self.run_check(workspace, "diff_check")
        return {"workspace": str(workspace), "files": files, "checks": list(self.command_log), "git_diff_check": diff, "publish": {"allowed": False, "reason": "提交/推送必须由独立审批步骤执行"}}

    def export_trace(self) -> dict[str, Any]:
        return {"connector": "execution_agent_connector.v1", "network_enabled": self.network_enabled, "checks": list(self.command_log)}

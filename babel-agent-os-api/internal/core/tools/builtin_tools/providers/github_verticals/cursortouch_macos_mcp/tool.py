from __future__ import annotations

import shlex
from typing import Any

from langchain_core.tools import BaseTool, ToolException
from pydantic import BaseModel, Field

from .._common import as_json


class MacOSActionInput(BaseModel):
    action: str = Field(description="动作，例如 list_apps、list_files、open_url")
    target: str = Field(default="", description="动作目标")
    dry_run: bool = Field(default=True, description="是否只生成执行计划")


class MacOSActionTool(BaseTool):
    name: str = "github_macos_action_plan"
    description: str = "生成受限 macOS 动作计划，默认不执行系统操作。"
    args_schema: Any = MacOSActionInput

    def _run(self, action: str, target: str = "", dry_run: bool = True) -> str:
        allowed = {"list_apps", "list_files", "open_url"}
        if action not in allowed:
            raise ToolException(f"不允许的 macOS 动作：{action}")
        safe_target = shlex.quote(target or ".")
        command = {"list_apps": "lsappinfo list", "list_files": f"find {safe_target} -maxdepth 1 -type f", "open_url": f"open {safe_target}"}
        return as_json({"action": action, "target": target, "dry_run": dry_run, "command": command[action], "executed": False, "reason": "AgentOS 服务端默认只返回可审计计划"})


def github_macos_action_plan(**_: object) -> BaseTool:
    return MacOSActionTool()

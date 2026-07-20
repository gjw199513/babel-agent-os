from __future__ import annotations

import re
from typing import Any

from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field

from .._common import ToolException, as_json


class MqInput(BaseModel):
    markdown: str = Field(description="Markdown 文档")
    operation: str = Field(default="headings", description="headings、links、tasks 或 code_blocks")


class MqTool(BaseTool):
    name: str = "github_mq_transform"
    description: str = "查询 Markdown 的标题、链接、任务项或代码块。"
    args_schema: Any = MqInput

    def _run(self, markdown: str, operation: str = "headings") -> str:
        lines = markdown.splitlines()
        if operation == "headings":
            result = [{"level": len(m.group(1)), "text": m.group(2).strip(), "line": i + 1} for i, line in enumerate(lines) if (m := re.match(r"^(#{1,6})\s+(.+)$", line))]
        elif operation == "links":
            result = [{"text": m.group(1), "url": m.group(2), "line": i + 1} for i, line in enumerate(lines) for m in re.finditer(r"\[([^]]+)\]\(([^)]+)\)", line)]
        elif operation == "tasks":
            result = [{"done": m.group(1).lower() == "x", "text": m.group(2).strip(), "line": i + 1} for i, line in enumerate(lines) if (m := re.match(r"^\s*[-*]\s+\[([ xX])\]\s+(.+)$", line))]
        elif operation == "code_blocks":
            result = [{"language": m.group(1) or "", "code": m.group(2)} for m in re.finditer(r"\x60{3}(\w*)\n(.*?)\x60{3}", markdown, re.DOTALL)]
        else:
            raise ToolException("operation 仅支持 headings、links、tasks、code_blocks")
        return as_json(result)


def github_mq_transform(**_: object) -> BaseTool:
    return MqTool()

"""Small Markdown selector adapter inspired by yshavit/mdq."""

from __future__ import annotations

import json
import re
from typing import Any

from langchain_core.tools import BaseTool, ToolException
from pydantic import BaseModel, Field


class MarkdownQueryInput(BaseModel):
    markdown: str = Field(description="Markdown 文档内容")
    selector: str = Field(description="查询表达式，例如 '# Usage'、'- TODO' 或 '/正则/'")


def _matches(line: str, selector: str) -> tuple[str, str] | None:
    selector = selector.strip()
    heading = re.match(r"^(#{1,6})\s+(.+)$", line)
    if selector.startswith("# ") and heading and selector[2:].lower() in heading[2].lower():
        return "heading", heading[2]
    if selector.startswith("- ") and re.match(r"^\s*[-*+]\s+", line):
        expected = selector[2:].strip().lower()
        text = re.sub(r"^\s*[-*+]\s+", "", line)
        if expected in text.lower():
            return "list_item", text
    if selector == "[]($url)" and re.search(r"\[[^]]*\]\([^)]*\)", line):
        return "link", line.strip()
    if selector.startswith("/") and selector.endswith("/"):
        try:
            if re.search(selector[1:-1], line):
                return "line", line.strip()
        except re.error as exc:
            raise ToolException(f"无效正则：{exc}") from exc
    return None


class MarkdownQueryTool(BaseTool):
    name: str = "github_markdown_query"
    description: str = "按结构选择器从 Markdown 中提取标题、列表、链接或正则命中行。"
    args_schema: Any = MarkdownQueryInput

    def _run(self, markdown: str, selector: str) -> str:
        if not markdown.strip():
            raise ToolException("Markdown 内容不能为空")
        rows = []
        for line_number, line in enumerate(markdown.splitlines(), start=1):
            match = _matches(line, selector)
            if match:
                element_type, text = match
                rows.append({"type": element_type, "line": line_number, "text": text})
        return json.dumps(rows, ensure_ascii=False, indent=2)


def github_markdown_query(**_: object) -> BaseTool:
    return MarkdownQueryTool()

from __future__ import annotations

import html
import re
from typing import Any

from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field


class QuarkdownInput(BaseModel):
    markdown: str = Field(description="受限 Markdown")


class QuarkdownTool(BaseTool):
    name: str = "github_quarkdown_render"
    description: str = "把受限 Markdown 渲染成单一 HTML 文档。"
    args_schema: Any = QuarkdownInput

    def _run(self, markdown: str) -> str:
        rendered = html.escape(markdown)
        rendered = re.sub(r"^######\s+(.+)$", r"<h6>\1</h6>", rendered, flags=re.MULTILINE)
        for level in range(5, 0, -1):
            rendered = re.sub(rf"^({'#' * level})\s+(.+)$", rf"<h{level}>\2</h{level}>", rendered, flags=re.MULTILINE)
        rendered = re.sub(r"^[-*]\s+(.+)$", r"<li>\1</li>", rendered, flags=re.MULTILINE)
        rendered = rendered.replace("\n\n", "</p><p>").replace("\n", "<br>\n")
        return "<article><p>" + rendered + "</p></article>"


def github_quarkdown_render(**_: object) -> BaseTool:
    return QuarkdownTool()

from __future__ import annotations

from typing import Any

from langchain_core.tools import BaseTool, ToolException
from pydantic import BaseModel, Field

from .._common import as_json


class ScraplingInput(BaseModel):
    html_source: str = Field(description="HTML 文本")
    selector: str = Field(description="CSS 选择器")
    attribute: str = Field(default="", description="可选属性名，留空返回文本")


class ScraplingTool(BaseTool):
    name: str = "github_scrapling_extract"
    description: str = "从 HTML 中按 CSS 选择器提取文本或属性。"
    args_schema: Any = ScraplingInput

    def _run(self, html_source: str, selector: str, attribute: str = "") -> str:
        try:
            from bs4 import BeautifulSoup  # pyright: ignore[reportMissingImports]
        except ImportError as exc:
            raise ToolException("HTML 选择器提取需要安装 beautifulsoup4") from exc
        soup = BeautifulSoup(html_source, "html.parser")
        result = [node.get(attribute, "") if attribute else node.get_text(" ", strip=True) for node in soup.select(selector)]
        return as_json(result)


def github_scrapling_extract(**_: object) -> BaseTool:
    return ScraplingTool()

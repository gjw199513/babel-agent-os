"""Narrow AntV Infographic adapter: render a list-row syntax to SVG."""

import html
import re
from typing import Any

from langchain_core.tools import BaseTool, ToolException
from pydantic import BaseModel, Field


class InfographicRenderInput(BaseModel):
    syntax: str = Field(description="信息图语法，包含 infographic 标识和 data/lists 列表")
    width: int = Field(default=960, description="SVG 宽度")


def _extract_items(syntax: str) -> tuple[str, list[tuple[str, str]]]:
    title = "Infographic"
    title_match = re.search(r"^infographic\s+[^\n]+", syntax, re.MULTILINE)
    if title_match:
        title = title_match.group(0).split(maxsplit=2)[-1].replace("-", " ").strip()
    items = [(label, desc) for label, desc in re.findall(r"^\s*-\s+label\s+(.+?)(?:\s+desc\s+(.+))?$", syntax, re.MULTILINE)]
    return title, items


class InfographicRenderTool(BaseTool):
    name: str = "github_infographic_render"
    description: str = "把单一信息图列表语法渲染成可嵌入工作流结果的 SVG。"
    args_schema: Any = InfographicRenderInput

    def _run(self, syntax: str, width: int = 960) -> str:
        if not syntax.strip():
            raise ToolException("信息图语法不能为空")
        if width < 320 or width > 2400:
            raise ToolException("SVG 宽度必须在 320 到 2400 之间")
        title, items = _extract_items(syntax)
        if not items:
            raise ToolException("当前窄化适配器只接受带 label/desc 的列表信息图")
        height = 150 + len(items) * 92
        parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">', '<rect width="100%" height="100%" rx="24" fill="#101828"/>', f'<text x="48" y="72" fill="#F8FAFC" font-size="32" font-family="Arial, sans-serif" font-weight="700">{html.escape(title)}</text>']
        for index, (label, desc) in enumerate(items):
            y = 112 + index * 92
            parts.append(f'<rect x="48" y="{y}" width="{width - 96}" height="68" rx="16" fill="#1D2939"/>')
            parts.append(f'<circle cx="82" cy="{y + 34}" r="14" fill="#7F56D9"/>')
            parts.append(f'<text x="116" y="{y + 31}" fill="#F8FAFC" font-size="20" font-family="Arial, sans-serif" font-weight="700">{html.escape(label.strip())}</text>')
            if desc:
                parts.append(f'<text x="116" y="{y + 53}" fill="#98A2B3" font-size="14" font-family="Arial, sans-serif">{html.escape(desc.strip())}</text>')
        parts.append("</svg>")
        return "".join(parts)


def github_infographic_render(**_: object) -> BaseTool:
    return InfographicRenderTool()

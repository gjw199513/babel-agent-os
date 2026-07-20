from __future__ import annotations

import base64
from typing import Any

from langchain_core.tools import BaseTool, ToolException
from pydantic import BaseModel, Field


class HtmlToImageInput(BaseModel):
    html_source: str = Field(description="可渲染的 HTML 片段")
    width: int = Field(default=1024, description="视口宽度")
    height: int = Field(default=768, description="视口高度")


class HtmlToImageTool(BaseTool):
    name: str = "github_html_to_image"
    description: str = "在可用的浏览器运行时中把 HTML 渲染为 PNG data URL。"
    args_schema: Any = HtmlToImageInput

    def _run(self, html_source: str, width: int = 1024, height: int = 768) -> str:
        if not html_source.strip():
            raise ToolException("html_source 不能为空")
        if width < 320 or width > 4096 or height < 200 or height > 4096:
            raise ToolException("截图尺寸超出安全范围")
        try:
            from playwright.sync_api import sync_playwright  # pyright: ignore[reportMissingImports]
        except ImportError as exc:
            raise ToolException("HTML 截图需要安装 playwright 及浏览器运行时") from exc
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(headless=True)
                try:
                    page = browser.new_page(viewport={"width": width, "height": height})
                    page.set_content(html_source, wait_until="networkidle")
                    image = page.screenshot(type="png")
                finally:
                    browser.close()
        except Exception as exc:
            raise ToolException(f"HTML 渲染失败：{exc}") from exc
        return "data:image/png;base64," + base64.b64encode(image).decode()


def github_html_to_image(**_: object) -> BaseTool:
    return HtmlToImageTool()

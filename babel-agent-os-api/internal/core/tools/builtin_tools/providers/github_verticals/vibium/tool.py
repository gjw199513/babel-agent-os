from __future__ import annotations

import re
import urllib.error
import urllib.request
from typing import Any
from urllib.parse import urlparse

from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field

from .._common import ToolException, as_json


class VibiumInput(BaseModel):
    url: str = Field(description="要验证的网页 URL")
    text_pattern: str = Field(default="", description="可选的页面文本正则")


class VibiumTool(BaseTool):
    name: str = "github_vibium_browser_check"
    description: str = "检查一个网页的 HTTP 状态、标题和可选文本正则。"
    args_schema: Any = VibiumInput

    def _run(self, url: str, text_pattern: str = "") -> str:
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ToolException("只允许 http 或 https URL")
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "AgentOS-Vibium/1.0"}), timeout=20) as response:
                body = response.read(5 * 1024 * 1024).decode("utf-8", errors="replace")
                status = response.status
        except (urllib.error.URLError, TimeoutError) as exc:
            raise ToolException(f"网页验证失败：{exc}") from exc
        title_match = re.search(r"<title[^>]*>(.*?)</title>", body, re.I | re.S)
        try:
            matched = True if not text_pattern else bool(re.search(text_pattern, body, re.I))
        except re.error as exc:
            raise ToolException(f"无效文本正则：{exc}") from exc
        return as_json({"url": url, "status": status, "title": re.sub(r"\s+", " ", title_match.group(1)).strip() if title_match else "", "text_pattern_matched": matched})


def github_vibium_browser_check(**_: object) -> BaseTool:
    return VibiumTool()

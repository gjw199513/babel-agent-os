from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from urllib.parse import urlparse
from typing import Any

from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field

from .._common import ToolException, as_json


class FirecrawlInput(BaseModel):
    url: str = Field(description="要抓取的网页 URL")
    api_key: str = Field(default="", description="Firecrawl API Key，可选")


class FirecrawlTool(BaseTool):
    name: str = "github_firecrawl_extract"
    description: str = "把一个网页 URL 提取为 Markdown 内容。"
    args_schema: Any = FirecrawlInput

    def _run(self, url: str, api_key: str = "") -> str:
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ToolException("只允许 http 或 https URL")
        if api_key:
            request = urllib.request.Request("https://api.firecrawl.dev/v1/scrape", data=json.dumps({"url": url, "formats": ["markdown"]}).encode(), headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}, method="POST")
        else:
            request = urllib.request.Request(url, headers={"User-Agent": "AgentOS-vertical-tool/1.0"})
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                body = response.read(10 * 1024 * 1024).decode("utf-8", errors="replace")
        except (urllib.error.URLError, TimeoutError) as exc:
            raise ToolException(f"网页抓取失败：{exc}") from exc
        if api_key:
            try:
                payload = json.loads(body)
            except json.JSONDecodeError as exc:
                raise ToolException("Firecrawl 返回了无效 JSON") from exc
            return as_json(payload.get("data", payload))
        try:
            from bs4 import BeautifulSoup  # pyright: ignore[reportMissingImports]
            soup = BeautifulSoup(body, "html.parser")
            for tag in soup(["script", "style", "noscript"]):
                tag.decompose()
            return soup.get_text("\n", strip=True)
        except ImportError:
            return re.sub(r"<[^>]+>", " ", body).strip()


def github_firecrawl_extract(**_: object) -> BaseTool:
    return FirecrawlTool()

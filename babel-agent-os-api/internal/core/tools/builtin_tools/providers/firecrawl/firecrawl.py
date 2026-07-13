#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 10:30
@Author  : Open Source Contributors
@File    : firecrawl.py
"""
import json
from typing import Type, Any, Dict, List, Optional

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class FirecrawlScrapeArgsSchema(BaseModel):
    url: str = Field(description="要抓取的网页URL")
    onlyMainContent: bool = Field(default=True, description="是否只包含主要内容")
    formats: List[str] = Field(default=["markdown"], description="返回格式，可选markdown和html")


class FirecrawlScrapeTool(BaseTool):
    """Firecrawl网页抓取工具"""
    name: str = "firecrawl_scrape"
    description: str = "从指定的URL抓取网页内容，可以提取网页中的文本、链接、图片等信息"
    args_schema: Type[BaseModel] = FirecrawlScrapeArgsSchema

    def _run(self, *args: Any, **kwargs: Any) -> str:
        """从指定URL抓取网页内容"""
        try:
            # 获取API密钥
            firecrawl_api_key = self.credentials.get("firecrawl_api_key")
            if not firecrawl_api_key:
                return "Firecrawl API密钥未配置"

            # 获取API基础URL
            base_url = self.credentials.get("base_url", "https://api.firecrawl.dev")

            # 准备请求
            url = f"{base_url}/scrape"
            headers = {
                "Authorization": f"Bearer {firecrawl_api_key}",
                "Content-Type": "application/json"
            }

            # 构建请求体
            payload = {
                "url": kwargs.get("url"),
                "onlyMainContent": kwargs.get("onlyMainContent", True),
                "formats": kwargs.get("formats", ["markdown"])
            }

            # 发送请求
            response = requests.post(url, json=payload, headers=headers)
            response.raise_for_status()

            # 处理响应
            result = response.json()
            markdown_content = result.get("data", {}).get("markdown", "")

            # 添加原始URL和标题信息
            title = result.get("data", {}).get("title", "")
            if title:
                markdown_content = f"# {title}\n\n{markdown_content}"

            markdown_content = f"源网页: {kwargs.get('url')}\n\n{markdown_content}"

            return markdown_content
        except Exception as e:
            return f"抓取网页内容失败: {str(e)}"


@add_attribute("args_schema", FirecrawlScrapeArgsSchema)
def firecrawl_scrape(**kwargs) -> BaseTool:
    """返回Firecrawl网页抓取工具"""
    return FirecrawlScrapeTool()

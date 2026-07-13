#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/3/31 09:10
@Author  : Open Source Contributors
@File    : web_search.py
"""
from typing import Optional, List, Dict, Any

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class WebSearchInput(BaseModel):
    """网络搜索工具的输入参数"""
    query: str = Field(description="需要搜索的查询语句")
    max_results: int = Field(default=5, description="最大返回结果数量")
    require_summary: bool = Field(default=False, description="是否需要总结搜索结果")
    query_prefix: str = Field(default="", description="查询前缀，添加到查询语句前")


class WebSearchTool(BaseTool):
    """通用网络搜索工具"""
    name: str = "web_search"
    description: str = "这是一个网络搜索工具，可以返回指定查询的搜索结果"
    args_schema: type[BaseModel] = WebSearchInput

    def __init__(self, search_provider="duckduckgo"):
        super().__init__()
        self.search_provider = search_provider

    def _run(
        self,
        query: str,
        max_results: int = 5,
        require_summary: bool = False,
        query_prefix: str = ""
    ) -> str:
        """运行搜索工具"""
        from duckduckgo_search import DDGS

        # 处理查询前缀
        final_query = f"{query_prefix} {query}".strip()

        # 使用DuckDuckGo搜索
        response = DDGS().text(final_query, max_results=max_results)

        # 格式化结果
        if not response:
            return "没有找到相关结果。"

        results = "\n\n".join([
            f"- {res.get('title', '无标题')}\n  {res.get('body', '无内容')}\n  来源: {res.get('href', '无链接')}"
            for res in response
        ])

        # 如果需要总结，将在未来版本实现
        if require_summary:
            # 这里未来可以添加总结功能
            pass

        return results


@add_attribute("args_schema", WebSearchInput)
def web_search(**kwargs) -> BaseTool:
    """返回网络搜索工具"""
    return WebSearchTool()

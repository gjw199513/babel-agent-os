#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/3/31 12:20
@Author  : Open Source Contributors
@File    : brave.py
"""
import json
from typing import Any, ClassVar, Dict, List, Optional, Union

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class BraveSearchInput(BaseModel):
    """Brave搜索工具输入参数"""
    query: str = Field(description="搜索查询词")
    count: int = Field(default=3, description="返回结果数量")
    ensure_ascii: bool = Field(default=True, description="确保JSON输出是ASCII编码")


class BraveSearchTool(BaseTool):
    """Brave搜索工具"""
    name: str = "brave_search"
    description: str = "一个使用Brave搜索引擎的网络搜索工具，可以搜索最新的互联网信息"
    args_schema: type[BaseModel] = BraveSearchInput

    # Brave搜索API URL
    BASE_URL: ClassVar[str] = "https://api.search.brave.com/res/v1/web/search"

    def _run(self, query: str, count: int = 3, ensure_ascii: bool = True) -> str:
        """运行Brave搜索工具"""
        if not query:
            return "请提供搜索查询"

        # 实际使用时，应从凭据存储中获取API密钥
        api_key = "YOUR_BRAVE_SEARCH_API_KEY"
        base_url = self.BASE_URL

        try:
            # 调用搜索API
            search_results = self._search_request(
                query=query,
                api_key=api_key,
                base_url=base_url,
                count=count
            )

            # 处理搜索结果
            if not search_results:
                return f"在Brave搜索中未找到'{query}'的结果"

            # 格式化结果
            formatted_results = [
                {
                    "title": item.get("title"),
                    "link": item.get("url"),
                    "snippet": item.get("description"),
                }
                for item in search_results
            ]

            # 转换为JSON字符串
            results_json = json.dumps(formatted_results, ensure_ascii=ensure_ascii, indent=2)

            # 将JSON解析为更友好的文本格式
            text_results = "搜索结果:\n\n"
            for i, result in enumerate(formatted_results):
                text_results += f"{i+1}. {result.get('title')}\n"
                text_results += f"   链接: {result.get('link')}\n"
                text_results += f"   摘要: {result.get('snippet')}\n\n"

            return text_results

        except Exception as e:
            return f"搜索失败: {str(e)}"

    def _search_request(
        self,
        query: str,
        api_key: str,
        base_url: str,
        count: int
    ) -> List[Dict[str, Any]]:
        """发送搜索请求到Brave API"""
        headers = {
            "X-Subscription-Token": api_key,
            "Accept": "application/json",
        }

        # 准备请求参数
        params = {"q": query, "count": count}

        # 准备URL
        req = requests.PreparedRequest()
        req.prepare_url(base_url, params)
        if req.url is None:
            raise ValueError("准备的URL为空，这不应该发生")

        # 发送请求
        response = requests.get(req.url, headers=headers)
        if not response.ok:
            raise Exception(f"HTTP错误 {response.status_code}")

        # 解析响应
        return response.json().get("web", {}).get("results", [])


@add_attribute("args_schema", BraveSearchInput)
def brave_search(**kwargs) -> BaseTool:
    """返回Brave搜索工具"""
    return BraveSearchTool()

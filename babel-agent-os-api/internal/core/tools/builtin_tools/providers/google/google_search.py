#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/4/1 16:00
@Author  : Open Source Contributors
@File    : google_search.py
"""
from typing import Any, Dict, List, Optional
import json
import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class GoogleSearchInput(BaseModel):
    """Google搜索工具输入参数"""
    query: str = Field(description="搜索查询，用于在Google上搜索信息")
    num_results: int = Field(
        default=5,
        description="返回的搜索结果数量",
        ge=1,
        le=10
    )
    include_snippets: bool = Field(
        default=True,
        description="是否在结果中包含网页摘要"
    )


class GoogleSearchTool(BaseTool):
    """Google搜索工具"""
    name: str = "google_search"
    description: str = "通过Google搜索引擎查找网络上的信息"
    args_schema: type[BaseModel] = GoogleSearchInput

    def _run(
        self,
        query: str,
        num_results: int = 5,
        include_snippets: bool = True,
    ) -> str:
        """执行Google搜索"""
        try:
            # 验证参数
            if not query:
                return "请提供搜索查询"

            # 获取API密钥和引擎ID
            api_key = self.kwargs.get('credentials', {}).get('google_api_key', '')
            cse_id = self.kwargs.get('credentials', {}).get('google_cse_id', '')

            if not api_key or not cse_id:
                return "未找到Google搜索API密钥或自定义搜索引擎ID"

            # 构建API URL和参数
            url = "https://www.googleapis.com/customsearch/v1"
            params = {
                'key': api_key,
                'cx': cse_id,
                'q': query,
                'num': min(num_results, 10)  # Google API最多返回10个结果
            }

            # 发送请求
            response = requests.get(url, params=params)

            # 处理响应
            if response.status_code != 200:
                return f"API请求错误: {response.text}"

            search_results = response.json()
            result_items = search_results.get('items', [])

            if not result_items:
                return f"未找到与 '{query}' 相关的搜索结果"

            # 格式化搜索结果
            formatted_results = []

            for i, item in enumerate(result_items[:num_results], 1):
                title = item.get('title', '无标题')
                link = item.get('link', '无链接')
                snippet = item.get('snippet', '无摘要') if include_snippets else None

                result = f"{i}. {title}\n   链接: {link}"
                if include_snippets and snippet:
                    result += f"\n   摘要: {snippet}"

                formatted_results.append(result)

            # 返回结果
            results_text = "\n\n".join(formatted_results)
            return f"Google搜索 '{query}' 的结果：\n\n{results_text}"

        except Exception as e:
            return f"搜索过程中发生错误: {str(e)}"


@add_attribute("args_schema", GoogleSearchInput)
def google_search(**kwargs) -> BaseTool:
    """返回Google搜索工具"""
    return GoogleSearchTool(**kwargs)

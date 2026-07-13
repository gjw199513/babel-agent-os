#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 14:30
@Author  : Open Source Contributors
@File    : google.py
"""
import json
from typing import Type, Any, Dict, List, Optional

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class GoogleSearchArgsSchema(BaseModel):
    query: str = Field(description="搜索查询内容")
    num_results: int = Field(default=5, description="返回的结果数量，默认为5")
    language: str = Field(default="zh", description="搜索结果的语言，例如zh表示中文，en表示英文")


class GoogleSearchTool(BaseTool):
    """Google搜索工具"""
    name: str = "google_search"
    description: str = "使用Google搜索引擎获取网络信息"
    args_schema: Type[BaseModel] = GoogleSearchArgsSchema

    def _run(self, *args: Any, **kwargs: Any) -> str:
        """执行Google搜索"""
        try:
            # 获取参数
            query = kwargs.get("query", "")
            num_results = kwargs.get("num_results", 5)
            language = kwargs.get("language", "zh")

            if not query:
                return "搜索查询内容不能为空"

            # 获取API密钥和搜索引擎ID
            api_key = self.credentials.get("google_api_key", "")
            cx = self.credentials.get("google_cx", "")

            if not api_key or not cx:
                return "缺少Google搜索API凭证信息"

            # 构建API请求
            url = "https://www.googleapis.com/customsearch/v1"
            params = {
                "key": api_key,
                "cx": cx,
                "q": query,
                "num": min(num_results, 10),  # Google API最多返回10个结果
                "hl": language
            }

            # 发送请求
            response = requests.get(url, params=params)
            response.raise_for_status()
            result = response.json()

            # 处理搜索结果
            items = result.get("items", [])

            if not items:
                return f"未找到与'{query}'相关的搜索结果"

            # 构建结果文本
            search_results = f"Google搜索结果 - '{query}':\n\n"

            for i, item in enumerate(items, 1):
                title = item.get("title", "无标题")
                link = item.get("link", "")
                snippet = item.get("snippet", "无描述")

                search_results += f"{i}. {title}\n"
                search_results += f"   链接: {link}\n"
                search_results += f"   描述: {snippet}\n\n"

            return search_results

        except Exception as e:
            return f"Google搜索失败: {str(e)}"


@add_attribute("args_schema", GoogleSearchArgsSchema)
def google_search(**kwargs) -> BaseTool:
    """返回Google搜索工具"""
    return GoogleSearchTool()

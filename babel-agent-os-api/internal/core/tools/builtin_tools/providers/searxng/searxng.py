#!/usr/bin/env python
# -*- coding: utf-8 -*-

# ctime: 2023-06-09
# mtime: 2023-06-09 16:00:00
# author: AI
# file: searxng/searxng.py

import os
from typing import Any, Dict, List, Optional, Union

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class SearXNGSearchArgsSchema(BaseModel):
    query: str = Field(..., description="搜索查询内容")
    search_type: str = Field("general", description="搜索类别，如general、images、videos等")
    result_format: str = Field("text", description="结果格式，可以是text或json")


class SearXNGSearchTool(BaseTool):
    """SearXNG搜索工具，用于通过开源的SearXNG元搜索引擎进行搜索查询"""

    name: str = "searxng"
    args_schema: type[BaseModel] = SearXNGSearchArgsSchema
    description: str = "使用SearXNG元搜索引擎进行互联网搜索，支持多种搜索类别"

    def _run(self, query: str, search_type: str = "general", result_format: str = "text") -> str:
        """
        运行SearXNG搜索

        Args:
            query: 搜索查询内容
            search_type: 搜索类别
            result_format: 结果格式

        Returns:
            搜索结果文本
        """
        # 检查查询内容
        if not query:
            raise ValueError("请提供搜索查询内容")

        # 获取SearXNG基础URL
        base_url = os.getenv("SEARXNG_BASE_URL")
        if not base_url:
            raise ValueError("未找到SEARXNG_BASE_URL环境变量")

        # 构建请求参数
        params = {
            "q": query,
            "format": "json",
            "categories": search_type,
        }

        try:
            # 发送搜索请求
            response = requests.get(base_url, params=params)
            response.raise_for_status()

            # 解析结果
            data = response.json()
            results = data.get("results", [])

            if not results:
                return "未找到相关结果"

            # 根据指定格式返回结果
            if result_format == "json":
                return str(results)  # 简单转换为字符串
            else:
                # 文本格式化结果
                formatted_results = []
                for i, result in enumerate(results, 1):
                    title = result.get("title", "无标题")
                    url = result.get("url", "")
                    content = result.get("content", "无描述")

                    formatted_result = f"{i}. {title}\n   URL: {url}\n   {content}\n"
                    formatted_results.append(formatted_result)

                return "\n".join(formatted_results)

        except requests.exceptions.RequestException as e:
            return f"搜索请求失败: {str(e)}"
        except Exception as e:
            return f"搜索过程中出错: {str(e)}"

    async def _arun(self, query: str, search_type: str = "general", result_format: str = "text") -> str:
        """异步执行搜索（调用同步方法）"""
        return self._run(query, search_type, result_format)


@add_attribute("args_schema", SearXNGSearchArgsSchema)
def searxng(**kwargs) -> BaseTool:
    """返回SearXNG搜索工具"""
    return SearXNGSearchTool()

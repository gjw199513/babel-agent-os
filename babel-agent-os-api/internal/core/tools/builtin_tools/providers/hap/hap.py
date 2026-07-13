#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 17:30
@Author  : Open Source Contributors
@File    : hap.py
"""
import json
from typing import Type, Any, Dict, List, Optional

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class HapQueryArgsSchema(BaseModel):
    query: str = Field(description="查询内容或问题")
    language: str = Field(default="zh", description="返回结果的语言，例如：zh(中文)、en(英文)")
    max_results: int = Field(default=5, description="返回结果的最大数量")


class HapQueryTool(BaseTool):
    """HAP垂直搜索工具"""
    name: str = "hap_query"
    description: str = "使用HAP（Human API）进行垂直领域搜索和问答"
    args_schema: Type[BaseModel] = HapQueryArgsSchema

    def _run(self, *args: Any, **kwargs: Any) -> str:
        """执行HAP查询"""
        try:
            # 获取参数
            query = kwargs.get("query", "")
            language = kwargs.get("language", "zh")
            max_results = min(kwargs.get("max_results", 5), 10)  # 最多10条结果

            if not query:
                return "查询内容不能为空"

            # 获取API密钥
            api_key = self.credentials.get("hap_api_key", "")

            if not api_key:
                return "缺少HAP API凭证信息"

            # 构建API请求
            url = "https://api.hap.earth/api/v1/query"
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}"
            }

            payload = {
                "query": query,
                "language": language,
                "max_results": max_results
            }

            # 发送请求
            response = requests.post(url, headers=headers, json=payload)
            response.raise_for_status()
            result = response.json()

            # 处理查询结果
            answers = result.get("answers", [])
            sources = result.get("sources", [])

            if not answers:
                return "未找到相关答案"

            # 构建结果文本
            query_result = f"HAP查询结果 - '{query}':\n\n"

            # 添加主要回答
            main_answer = answers[0].get("text", "")
            if main_answer:
                query_result += f"回答:\n{main_answer}\n\n"

            # 添加来源信息
            if sources:
                query_result += "参考来源:\n"
                for i, source in enumerate(sources[:5], 1):  # 最多显示5个来源
                    title = source.get("title", "未知标题")
                    url = source.get("url", "")

                    query_result += f"{i}. {title}\n"
                    if url:
                        query_result += f"   链接: {url}\n"
                    query_result += "\n"

            return query_result

        except Exception as e:
            return f"HAP查询失败: {str(e)}"


@add_attribute("args_schema", HapQueryArgsSchema)
def hap_query(**kwargs) -> BaseTool:
    """返回HAP垂直搜索工具"""
    return HapQueryTool()

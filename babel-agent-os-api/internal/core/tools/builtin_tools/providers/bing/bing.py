#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/3/31 12:00
@Author  : Open Source Contributors
@File    : bing.py
"""
import json
from typing import Any, ClassVar, Dict, List, Optional, Union
from urllib.parse import quote

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class BingSearchInput(BaseModel):
    """Bing搜索工具输入参数"""
    query: str = Field(description="搜索查询词")
    limit: int = Field(default=5, description="返回结果数量，最大为10")
    result_type: str = Field(
        default="text",
        description="结果类型，可选择'text'(文本)、'json'(JSON)或'link'(链接)"
    )
    market: str = Field(default="US", description="搜索市场区域，如'US'、'CN'等")
    language: str = Field(default="en", description="搜索语言，如'en'、'zh-Hans'等")


class BingSearchTool(BaseTool):
    """Bing搜索工具"""
    name: str = "bing_search"
    description: str = "一个使用Bing搜索API的网络搜索工具，可以搜索最新的互联网信息"
    args_schema: type[BaseModel] = BingSearchInput

    # Bing搜索API URL
    API_URL: ClassVar[str] = "https://api.bing.microsoft.com/v7.0/search"

    def _run(
        self,
        query: str,
        limit: int = 5,
        result_type: str = "text",
        market: str = "US",
        language: str = "en"
    ) -> str:
        """运行Bing搜索工具"""
        if not query:
            return "请提供搜索查询"

        # 实际使用时，应从凭据存储中获取API密钥
        subscription_key = "YOUR_BING_SUBSCRIPTION_KEY"
        server_url = self.API_URL

        # 限制结果数量
        limit = min(limit, 10)

        # 设置过滤器
        filters = ["WebPages", "Entities", "News", "RelatedSearches", "Computation"]

        try:
            # 调用Bing搜索API
            results = self._invoke_bing(
                server_url=server_url,
                subscription_key=subscription_key,
                query=query,
                limit=limit,
                result_type=result_type,
                market=market,
                lang=language,
                filters=filters
            )

            return results

        except Exception as e:
            return f"搜索失败: {str(e)}"

    def _invoke_bing(
        self,
        server_url: str,
        subscription_key: str,
        query: str,
        limit: int,
        result_type: str,
        market: str,
        lang: str,
        filters: List[str],
    ) -> str:
        """调用Bing搜索API"""
        market_code = f"{lang}-{market}"
        accept_language = f"{lang},{market_code};q=0.9"
        headers = {
            "Ocp-Apim-Subscription-Key": subscription_key,
            "Accept-Language": accept_language
        }

        # 构建请求URL
        encoded_query = quote(query)
        request_url = f"{server_url}?q={encoded_query}&mkt={market_code}&count={limit}&responseFilter={','.join(filters)}"

        # 发送请求
        response = requests.get(request_url, headers=headers)

        # 处理响应
        if response.status_code != 200:
            raise Exception(f"错误 {response.status_code}: {response.text}")

        data = response.json()

        # 解析搜索结果
        search_results = data.get("webPages", {}).get("value", [])[:limit]
        related_searches = data.get("relatedSearches", {}).get("value", [])
        entities = data.get("entities", {}).get("value", [])
        news = data.get("news", {}).get("value", [])
        computation = data.get("computation", {}).get("value", None)

        # 根据请求的结果类型格式化输出
        if result_type == "link":
            # 返回链接格式
            links = []

            if search_results:
                for result in search_results:
                    links.append(f"{result.get('name', '')}: {result.get('url', '')}")

            if entities:
                for entity in entities:
                    if "url" in entity:
                        links.append(f"{entity.get('name', '')}: {entity.get('url', '')}")

            if news:
                for news_item in news:
                    links.append(f"{news_item.get('name', '')}: {news_item.get('url', '')}")

            return "\n\n".join(links)

        elif result_type == "json":
            # 返回JSON格式
            result = {}

            if search_results:
                result["organic"] = [
                    {
                        "title": item.get("name", ""),
                        "snippet": item.get("snippet", ""),
                        "url": item.get("url", ""),
                        "siteName": item.get("siteName", ""),
                    }
                    for item in search_results
                ]

            if computation and "expression" in computation and "value" in computation:
                result["computation"] = {
                    "expression": computation["expression"],
                    "value": computation["value"]
                }

            if entities:
                result["entities"] = [
                    {
                        "name": item.get("name", ""),
                        "url": item.get("url", ""),
                        "description": item.get("description", ""),
                    }
                    for item in entities
                ]

            if news:
                result["news"] = [
                    {
                        "name": item.get("name", ""),
                        "url": item.get("url", "")
                    }
                    for item in news
                ]

            if related_searches:
                result["related_searches"] = [
                    {
                        "displayText": item.get("displayText", ""),
                        "url": item.get("webSearchUrl", "")
                    }
                    for item in related_searches
                ]

            return json.dumps(result, ensure_ascii=False, indent=2)

        else:
            # 返回文本格式
            text = ""

            if search_results:
                text += "搜索结果:\n"
                for i, result in enumerate(search_results):
                    text += f"{i + 1}: {result.get('name', '')} - {result.get('snippet', '')}\n"

            if computation and "expression" in computation and "value" in computation:
                text += "\n计算结果:\n"
                text += f"{computation['expression']} = {computation['value']}\n"

            if entities:
                text += "\n实体信息:\n"
                for entity in entities:
                    description = f" - {entity.get('description', '')}" if "description" in entity else ""
                    text += f"{entity.get('name', '')}{description}\n"

            if news:
                text += "\n新闻:\n"
                for news_item in news:
                    text += f"- {news_item.get('name', '')}\n"

            if related_searches:
                text += "\n相关搜索:\n"
                for related in related_searches:
                    text += f"- {related.get('displayText', '')}\n"

            return text


@add_attribute("args_schema", BingSearchInput)
def bing_search(**kwargs) -> BaseTool:
    """返回Bing搜索工具"""
    return BingSearchTool()

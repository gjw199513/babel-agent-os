#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/4/17 21:00
@Author  : Open Source Contributors
@File    : tavily_search.py
"""
import os
from typing import Any, Optional

import requests
from pydantic import BaseModel, ConfigDict, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute

TAVILY_API_URL = "https://api.tavily.com"


class TavilySearch:
    """
    A class for performing search operations using the Tavily Search API.
    """

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    def raw_results(self, params: dict[str, Any]) -> dict:
        """
        Retrieves raw search results from the Tavily Search API.
        """
        if "api_key" in params:
            del params["api_key"]

        processed_params = self._process_params(params)

        headers = {
            "Authorization": f"Bearer {self.api_key}"
        }

        response = requests.post(f"{TAVILY_API_URL}/search", json=processed_params, headers=headers)
        response.raise_for_status()
        return response.json()

    def _process_params(self, params: dict[str, Any]) -> dict:
        """
        Processes and validates the search parameters.
        """
        processed_params = {}
        for key, value in params.items():
            # Tavily 目前会把空字符串参数（例如 UI 默认的 time_range=""）
            # 视作无效枚举；不要把“未选择”传给服务端。
            if value is None or value == "None" or value == "not_specified":
                continue
            if isinstance(value, str) and not value.strip():
                continue
            if key in ["include_domains", "exclude_domains"]:
                if isinstance(value, str):
                    processed_params[key] = [
                        domain.strip() for domain in value.replace(",", " ").split()
                    ]
            elif key in [
                "include_images",
                "include_image_descriptions",
                "include_answer",
                "include_raw_content",
            ]:
                if isinstance(value, str):
                    processed_params[key] = value.lower() == "true"
                else:
                    processed_params[key] = bool(value)
            elif key in ["max_results", "days"]:
                if isinstance(value, str):
                    processed_params[key] = int(value)
                else:
                    processed_params[key] = value
            elif key in ["search_depth", "topic", "query", "time_range"]:
                processed_params[key] = value
            else:
                pass
        processed_params.setdefault("search_depth", "basic")
        processed_params.setdefault("topic", "general")
        processed_params.setdefault("max_results", 5)
        if processed_params.get("topic") == "news":
            processed_params.setdefault("days", 3)
        return processed_params


class TavilySearchArgsSchema(BaseModel):
    query: str = Field(description="搜索查询字符串")
    search_depth: str = Field(
        default="basic",
        description="搜索深度，可以是'basic'或'advanced'"
    )
    topic: str = Field(
        default="general",
        description="搜索主题，可以是'general'或'news'"
    )
    max_results: int = Field(
        default=5,
        description="返回的最大结果数"
    )
    include_domains: Optional[str] = Field(
        default="",
        description="要包含的域名，多个域名用逗号分隔"
    )
    exclude_domains: Optional[str] = Field(
        default="",
        description="要排除的域名，多个域名用逗号分隔"
    )
    include_images: bool = Field(
        default=False,
        description="是否包含图片结果"
    )
    include_image_descriptions: bool = Field(
        default=False,
        description="是否包含图片描述"
    )
    include_answer: bool = Field(
        default=False,
        description="是否包含AI生成的答案"
    )
    include_raw_content: bool = Field(
        default=False,
        description="是否包含原始内容"
    )
    time_range: Optional[str] = Field(
        default="",
        description="时间范围，如'1d'、'1w'、'1m'"
    )
    days: Optional[int] = Field(
        default=None,
        description="对于'news'主题，搜索的时间范围（天）"
    )


class TavilySearchTool(BaseTool):
    """用于执行Tavily网络搜索的工具"""

    name: str = "tavily_search"
    description: str = "用于执行Tavily网络搜索的工具，可搜索网络获取最新信息"
    # LangChain 的 ArgsSchema 同时接受 Pydantic 模型和 JSON Schema；使用 Any
    # 保持与其泛型别名兼容，避免静态检查误判为不变属性覆写。
    args_schema: Any = TavilySearchArgsSchema
    api_key: str = Field(default="default_key_for_testing")  # 设置默认值

    model_config = ConfigDict(extra="allow", arbitrary_types_allowed=True)

    def __init__(
            self,
            api_key: str,
            **kwargs: Any,
    ) -> None:
        """初始化Tavily搜索工具"""
        super().__init__(**kwargs)
        self.api_key = api_key
        self.tavily_search = TavilySearch(api_key)

    def _run(
            self,
            query: str,
            search_depth: str = "basic",
            topic: str = "general",
            max_results: int = 5,
            include_domains: Optional[str] = None,
            exclude_domains: Optional[str] = None,
            include_images: bool = False,
            include_image_descriptions: bool = False,
            include_answer: bool = False,
            include_raw_content: bool = False,
            time_range: Optional[str] = None,
            days: Optional[int] = None,
    ) -> str:
        """运行Tavily搜索工具"""
        params = {
            "query": query,
            "search_depth": search_depth,
            "topic": topic,
            "max_results": max_results,
            "include_domains": include_domains,
            "exclude_domains": exclude_domains,
            "include_images": include_images,
            "include_image_descriptions": include_image_descriptions,
            "include_answer": include_answer,
            "include_raw_content": include_raw_content,
            "time_range": time_range,
            "days": days,
        }

        try:
            raw_results = self.tavily_search.raw_results(params)
            return self._format_results_as_text(raw_results, params)
        except Exception as e:
            return f"Error occurred while searching: {str(e)}"

    def _format_results_as_text(
            self, raw_results: dict, params: dict[str, Any]
    ) -> str:
        """
        将原始结果格式化为文本
        """
        output_lines = []
        if params.get("include_answer", False) and raw_results.get("answer"):
            output_lines.append(f"**答案:** {raw_results['answer']}\n")
        if params.get("include_images", False) and raw_results.get("images"):
            output_lines.append("**图片:**\n")
            for image in raw_results["images"]:
                if (
                        params.get("include_image_descriptions", False)
                        and "description" in image
                ):
                    output_lines.append(f"![{image['description']}]({image['url']})\n")
                else:
                    output_lines.append(f"![]({image['url']})\n")
        if "results" in raw_results:
            for idx, result in enumerate(raw_results["results"], 1):
                title = result.get("title", "无标题")
                url = result.get("url", "")
                content = result.get("content", "")
                published_date = result.get("published_date", "")
                score = result.get("score", "")
                output_lines.append(f"### 结果 {idx}: [{title}]({url})\n")
                if params.get("topic") == "news" and published_date:
                    output_lines.append(f"**发布日期:** {published_date}\n")
                output_lines.append(f"**URL:** {url}\n")
                if score:
                    output_lines.append(f"**相关性分数:** {score}\n")
                if content:
                    output_lines.append(f"**内容:**\n{content}\n")
                if params.get("include_raw_content", False) and result.get(
                        "raw_content"
                ):
                    output_lines.append(f"**原始内容:**\n{result['raw_content']}\n")
                output_lines.append("---\n")
        return "\n".join(output_lines)


@add_attribute("args_schema", TavilySearchArgsSchema)
def tavily_search(**kwargs) -> BaseTool:
    """返回Tavily搜索的LangChain工具"""
    # 首先从环境变量获取API key
    api_key = os.environ.get("TAVILY_API_KEY")

    # 如果kwargs中有api_key且不为空，则使用kwargs中的值
    api_key = kwargs.pop("api_key", api_key)

    # 优先从TAVILY_API_KEY参数获取
    if "TAVILY_API_KEY" in kwargs and kwargs["TAVILY_API_KEY"]:
        api_key = kwargs.pop("TAVILY_API_KEY")

    # 确保工具初始化时api_key在kwargs中而不是单独传递
    kwargs["api_key"] = api_key

    # 不再抛出错误，总是返回工具
    return TavilySearchTool(**kwargs)

#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/4/17 21:10
@Author  : Open Source Contributors
@File    : tavily_extract.py
"""
import os
from typing import Any

import requests
from pydantic import BaseModel, ConfigDict, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute

TAVILY_API_URL = "https://api.tavily.com"


class TavilyExtract:
    """
    A class for extracting content from web pages using the Tavily Extract API.
    """

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    def extract_content(self, params: dict[str, Any]) -> dict:
        """
        Retrieves extracted content from the Tavily Extract API.
        """
        processed_params = self._process_params(params)

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        response = requests.post(
            f"{TAVILY_API_URL}/extract",
            json=processed_params,
            headers=headers
        )
        response.raise_for_status()
        return response.json()

    def _process_params(self, params: dict[str, Any]) -> dict:
        """
        Processes and validates the extraction parameters.
        """
        processed_params = {}

        if "urls" in params:
            urls = params["urls"]
            if isinstance(urls, str):
                url_list = [url.strip() for url in urls.split(',') if url.strip()]
                processed_params["urls"] = url_list
            elif isinstance(urls, list):
                processed_params["urls"] = urls
        else:
            raise ValueError("The 'urls' parameter is required.")

        if not processed_params.get("urls"):
            raise ValueError("At least one valid URL must be provided.")

        if "include_images" in params:
            include_images = params["include_images"]
            if isinstance(include_images, str):
                processed_params["include_images"] = include_images.lower() == "true"
            else:
                processed_params["include_images"] = bool(include_images)

        if "extract_depth" in params:
            extract_depth = params["extract_depth"]
            if extract_depth not in ["basic", "advanced"]:
                raise ValueError("extract_depth must be either 'basic' or 'advanced'")
            processed_params["extract_depth"] = extract_depth

        return processed_params


class TavilyExtractArgsSchema(BaseModel):
    urls: str = Field(description="要提取内容的URL，多个URL用逗号分隔")
    include_images: bool = Field(
        default=False,
        description="是否包含图片在响应中"
    )
    extract_depth: str = Field(
        default="basic",
        description="提取深度，可以是'basic'或'advanced'。高级提取获取更多数据，但会消耗更多信用点并可能增加延迟"
    )


class TavilyExtractTool(BaseTool):
    """用于从网页提取内容的Tavily Extract工具"""

    name: str = "tavily_extract"
    description: str = "从指定URL提取网页内容，可选择包含图片和控制提取深度"
    args_schema: type[BaseModel] = TavilyExtractArgsSchema
    api_key: str = Field(default="default_key_for_testing")  # 设置默认值

    model_config = ConfigDict(extra="allow", arbitrary_types_allowed=True)

    def __init__(
            self,
            api_key: str,
            **kwargs: Any,
    ) -> None:
        """初始化Tavily Extract工具"""
        super().__init__(**kwargs)
        self.api_key = api_key
        self.tavily_extract = TavilyExtract(api_key)

    def _run(
            self,
            urls: str,
            include_images: bool = False,
            extract_depth: str = "basic",
    ) -> str:
        """运行Tavily Extract工具"""
        params = {
            "urls": urls,
            "include_images": include_images,
            "extract_depth": extract_depth,
        }

        try:
            raw_results = self.tavily_extract.extract_content(params)
            return self._format_results_as_text(raw_results)
        except Exception as e:
            return f"提取内容时发生错误: {str(e)}"

    def _format_results_as_text(self, raw_results: dict) -> str:
        """
        将原始提取结果格式化为文本
        """
        output_lines = []
        for idx, result in enumerate(raw_results.get("results", []), 1):
            url = result.get("url", "")
            raw_content = result.get("raw_content", "")
            output_lines.append(f"## 提取内容 {idx}: {url}\n")
            output_lines.append(f"**原始内容:**\n{raw_content}\n")

            if "images" in result and result["images"]:
                output_lines.append("**图片:**\n")
                for i, image_url in enumerate(result["images"], 1):
                    output_lines.append(f"![图片 {i} 来自 {url}]({image_url})\n")

            output_lines.append("---\n")

        if raw_results.get("failed_results"):
            output_lines.append("## 失败的URL:\n")
            for failed in raw_results["failed_results"]:
                url = failed.get("url", "")
                error = failed.get("error", "未知错误")
                output_lines.append(f"- {url}: {error}\n")

        return "\n".join(output_lines)


@add_attribute("args_schema", TavilyExtractArgsSchema)
def tavily_extract(**kwargs) -> BaseTool:
    """返回Tavily内容提取的LangChain工具"""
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
    return TavilyExtractTool(**kwargs)

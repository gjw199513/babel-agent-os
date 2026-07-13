#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/4/7 22:48
@Author  : Open Source Contributors
@File    : jina_search.py
"""
import os
import requests
from typing import Any, ClassVar, Dict
from yarl import URL
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool, ToolException

from internal.lib.helper import add_attribute


class JinaSearchArgsSchema(BaseModel):
    query: str = Field(description="搜索查询内容，应该是简单的问题")
    image_caption: bool = Field(default=False, description="是否为图片生成说明文字")
    gather_all_links_at_the_end: bool = Field(default=False, description="是否在最后收集所有链接")
    gather_all_images_at_the_end: bool = Field(default=False, description="是否在最后收集所有图片")
    proxy_server: str = Field(default="", description="代理服务器地址")
    no_cache: bool = Field(default=False, description="是否绕过缓存")


class JinaSearchTool(BaseTool):
    name: str = "jina_search"
    description: str = "在网络上搜索信息的工具。输入应该是简单的问题。"
    args_schema: type[BaseModel] = JinaSearchArgsSchema
    _jina_search_endpoint: ClassVar[str] = "https://s.jina.ai/"

    def _run(self, query: str, image_caption: bool = False, gather_all_links_at_the_end: bool = False,
             gather_all_images_at_the_end: bool = False, proxy_server: str = "", no_cache: bool = False) -> str:
        headers = {"Accept": "application/json"}

        # 首先尝试从环境变量获取 API 密钥
        api_key = os.environ.get("JINA_API_KEY", "")

        # 如果环境变量中没有，则检查是否作为参数传入
        if not api_key and hasattr(self, 'api_key') and self.api_key:
            api_key = self.api_key

        # 如果有 API 密钥，则添加到请求头中
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        else:
            # 如果没有 API 密钥，可能会返回 401 错误
            print("警告: 未提供 Jina API 密钥，请求可能会失败")

        if image_caption:
            headers["X-With-Generated-Alt"] = "true"
        if gather_all_links_at_the_end:
            headers["X-With-Links-Summary"] = "true"
        if gather_all_images_at_the_end:
            headers["X-With-Images-Summary"] = "true"
        if proxy_server and proxy_server != "":
            headers["X-Proxy-Url"] = proxy_server
        if no_cache:
            headers["X-No-Cache"] = "true"

        try:
            response = requests.get(
                str(URL(self._jina_search_endpoint + query)),
                headers=headers,
                timeout=(10, 60),
            )
            response.raise_for_status()
            return response.text
        except Exception as e:
            raise ToolException(f"Error with Jina Search: {str(e)}")


@add_attribute("args_schema", JinaSearchArgsSchema)
def jina_search(**kwargs) -> BaseTool:
    """返回Jina Search的LangChain工具"""
    tool = JinaSearchTool()

    # 从参数中获取 API 密钥
    if "JINA_API_KEY" in kwargs and kwargs.get("JINA_API_KEY"):
        tool.api_key = kwargs.get("JINA_API_KEY")

    return tool

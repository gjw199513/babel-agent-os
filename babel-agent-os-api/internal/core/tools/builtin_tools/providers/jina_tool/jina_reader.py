#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/4/7 22:50
@Author  : Open Source Contributors
@File    : jina_reader.py
"""
import json
import os
from typing import ClassVar, Optional

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool, ToolException
from yarl import URL

from internal.lib.helper import add_attribute


class JinaReaderArgsSchema(BaseModel):
    url: str = Field(description="要读取内容的网页URL")
    request_params: Optional[str] = Field(default="", description="JSON格式的请求参数")
    target_selector: Optional[str] = Field(default="", description="目标选择器")
    wait_for_selector: Optional[str] = Field(default="", description="等待选择器")
    remove_images: bool = Field(default=False, description="是否移除图片")
    image_caption: bool = Field(default=False, description="是否为图片生成说明文字")
    gather_all_links_at_the_end: bool = Field(default=False, description="是否在最后收集所有链接")
    gather_all_images_at_the_end: bool = Field(default=False, description="是否在最后收集所有图片")
    proxy_server: Optional[str] = Field(default="", description="代理服务器地址")
    no_cache: bool = Field(default=False, description="是否绕过缓存")
    no_cache_track: bool = Field(default=False, description="是否不跟踪缓存")
    summary: bool = Field(default=False, description="是否生成摘要")


class JinaReaderTool(BaseTool):
    name: str = "jina_reader"
    description: str = "从网页中读取和提取内容的工具。输入是网页的URL。"
    args_schema: type[BaseModel] = JinaReaderArgsSchema
    _jina_reader_endpoint: ClassVar[str] = "https://r.jina.ai/"

    def _run(self, url: str, request_params: str = "", target_selector: str = "",
             wait_for_selector: str = "", remove_images: bool = False, image_caption: bool = False,
             gather_all_links_at_the_end: bool = False, gather_all_images_at_the_end: bool = False,
             proxy_server: str = "", no_cache: bool = False, no_cache_track: bool = False,
             summary: bool = False) -> str:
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

        params = None
        if request_params and request_params != "":
            try:
                params = json.loads(request_params)
                if not isinstance(params, dict):
                    raise ValueError("request_params必须是JSON对象")
            except (json.JSONDecodeError, ValueError) as e:
                raise ToolException(f"无效的request_params: {e}")

        if target_selector and target_selector != "":
            headers["X-Target-Selector"] = target_selector
        if wait_for_selector and wait_for_selector != "":
            headers["X-Wait-For-Selector"] = wait_for_selector
        if remove_images:
            headers["X-Retain-Images"] = "none"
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
        if no_cache_track:
            headers["DNT"] = "1"

        try:
            response = requests.get(
                str(URL(self._jina_reader_endpoint + url)),
                headers=headers,
                params=params,
                timeout=(10, 60),
            )
            response.raise_for_status()
            return response.text
        except Exception as e:
            raise ToolException(f"Error with Jina Reader: {str(e)}")


@add_attribute("args_schema", JinaReaderArgsSchema)
def jina_reader(**kwargs) -> BaseTool:
    """返回Jina Reader的LangChain工具"""
    tool = JinaReaderTool()

    # 从参数中获取 API 密钥
    if "JINA_API_KEY" in kwargs and kwargs.get("JINA_API_KEY"):
        tool.api_key = kwargs.get("JINA_API_KEY")

    return tool

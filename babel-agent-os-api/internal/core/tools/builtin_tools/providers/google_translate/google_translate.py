#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/4/8 15:00
@Author  : Open Source Contributors
@File    : google_translate.py
"""
import os
from typing import Optional, Type, Dict, Any

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


def patch_requests():
    """补丁requests.get方法，为Google翻译API调用添加超时参数"""
    original_get = requests.get

    def patched_get(*args, **kwargs):
        # 检查是否是Google翻译API的请求
        is_google_request = False
        if args and 'translate.googleapis.com' in args[0]:
            is_google_request = True
        elif 'url' in kwargs and 'translate.googleapis.com' in kwargs['url']:
            is_google_request = True

        # 如果是Google翻译请求且未指定超时，则添加超时
        if is_google_request and 'timeout' not in kwargs:
            timeout = int(os.environ.get("GOOGLE_TRANSLATE_TIMEOUT", "30"))
            kwargs['timeout'] = timeout

        return original_get(*args, **kwargs)

    # 替换原始get方法
    requests.get = patched_get


class GoogleTranslateInput(BaseModel):
    """Google翻译工具的输入参数"""
    content: str = Field(..., description="需要翻译的文本内容")
    dest: str = Field(default="en", description="目标语言代码")


class GoogleTranslateTool(BaseTool):
    """Google翻译工具"""
    name: str = "google_translate"
    description: str = "一个用于将文本翻译成指定语言的工具。"
    args_schema: Type[BaseModel] = GoogleTranslateInput

    def _run(self, **kwargs: Any) -> str:
        """执行翻译"""
        try:
            content = kwargs.get('content', '')
            dest = kwargs.get('dest', 'en')

            if not content:
                return "请输入需要翻译的文本内容"

            url = "https://translate.googleapis.com/translate_a/single"
            params = {
                "client": "gtx",
                "sl": "auto",
                "tl": dest,
                "dt": "t",
                "q": content
            }

            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
            }

            response_json = requests.get(
                url, params=params, headers=headers).json()
            result = response_json[0]
            translated_text = ''.join([item[0] for item in result if item[0]])
            return str(translated_text)
        except Exception as e:
            error_msg = str(e)
            if "ConnectTimeout" in error_msg or "timed out" in error_msg:
                return "Google翻译请求超时。这可能是由于网络连接问题或者Google服务在您所在地区访问受限。请检查您的网络连接，或者尝试使用代理服务器。"
            elif "ConnectionError" in error_msg:
                return "无法连接到Google翻译服务。请检查您的网络连接，或者使用代理服务器后再试。"
            else:
                return f"翻译过程中出现错误: {error_msg}"


def google_translate(
        content: str,
        dest: str = "en",
        timeout: Optional[int] = 30
) -> BaseTool:
    """返回Google翻译工具"""
    # 设置超时环境变量
    os.environ["GOOGLE_TRANSLATE_TIMEOUT"] = str(timeout)

    # 应用请求补丁
    patch_requests()

    # 设置环境变量可以配置代理
    # 例如: export HTTP_PROXY="http://127.0.0.1:7890"
    # 例如: export HTTPS_PROXY="http://127.0.0.1:7890"
    return GoogleTranslateTool()

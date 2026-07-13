#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/11 21:53
@Author  : Open Source Contributors
@File    : wikipedia_search.py
"""
import os
from typing import Optional

import requests
from langchain_community.tools.wikipedia.tool import WikipediaQueryRun, WikipediaQueryInput
from langchain_community.utilities import WikipediaAPIWrapper
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


# 修改requests库的get方法，添加超时参数
def patch_requests():
    """补丁requests.get方法，为维基百科API调用添加超时参数"""
    original_get = requests.get

    def patched_get(*args, **kwargs):
        # 检查是否是维基百科API的请求
        is_wiki_request = False
        if args and 'wikipedia.org' in args[0]:
            is_wiki_request = True
        elif 'url' in kwargs and 'wikipedia.org' in kwargs['url']:
            is_wiki_request = True

        # 如果是维基百科请求且未指定超时，则添加超时
        if is_wiki_request and 'timeout' not in kwargs:
            timeout = int(os.environ.get("WIKIPEDIA_TIMEOUT", "30"))
            kwargs['timeout'] = timeout

        return original_get(*args, **kwargs)

    # 替换原始get方法
    requests.get = patched_get


class CustomWikipediaQueryRun(WikipediaQueryRun):
    """自定义维基百科搜索工具，添加友好的错误处理"""

    def _run(self, query: str) -> str:
        """执行搜索，捕获可能的异常并提供友好的错误信息"""
        try:
            return super()._run(query)
        except Exception as e:
            error_msg = str(e)
            if "ConnectTimeout" in error_msg or "timed out" in error_msg:
                return "维基百科搜索请求超时。这可能是由于网络连接问题或者维基百科服务在您所在地区访问受限。请检查您的网络连接，或者尝试使用代理服务器。"
            elif "ConnectionError" in error_msg:
                return "无法连接到维基百科服务。请检查您的网络连接，或者使用代理服务器后再试。"
            else:
                return f"搜索过程中出现错误: {error_msg}"


@add_attribute("args_schema", WikipediaQueryInput)
def wikipedia_search(
        timeout: Optional[int] = 30,
        top_k_results: int = 3,
        lang: str = "zh"
) -> BaseTool:
    """返回维基百科搜索工具"""
    # 设置超时环境变量
    os.environ["WIKIPEDIA_TIMEOUT"] = str(timeout)

    # 应用请求补丁
    patch_requests()

    # 设置环境变量可以配置代理
    # 例如: export HTTP_PROXY="http://127.0.0.1:7890"
    # 例如: export HTTPS_PROXY="http://127.0.0.1:7890"
    return CustomWikipediaQueryRun(
        api_wrapper=WikipediaAPIWrapper(
            top_k_results=top_k_results,
            lang=lang,
            doc_content_chars_max=4000
        ),
    )

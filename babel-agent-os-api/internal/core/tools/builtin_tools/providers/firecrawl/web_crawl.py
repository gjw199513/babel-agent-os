#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/14 15:59
@Author  : Open Source Contributors
@File    : web_crawl.py
"""
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class WebCrawlInput(BaseModel):
    """网站爬取工具的输入参数"""
    domain: str = Field(description="要爬取的网站域名")
    depth: int = Field(default=2, description="爬取深度")


@add_attribute("args_schema", WebCrawlInput)
def web_crawl(*args, **kwargs):
    """网站爬取函数"""
    return BaseTool(
        name="web_crawl",
        description="网站爬取工具",
        func=lambda **kw: {"message": "网站爬取功能尚未实现"},
        args_schema=WebCrawlInput
    )

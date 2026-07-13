#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/14 15:59
@Author  : Open Source Contributors
@File    : web_scrape.py
"""
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class WebScrapeInput(BaseModel):
    """网页解析工具的输入参数"""
    url: str = Field(description="要解析的网页URL")
    selector: str = Field(default="", description="CSS选择器，用于提取特定内容")


@add_attribute("args_schema", WebScrapeInput)
def web_scrape(*args, **kwargs):
    """网页解析函数"""
    return BaseTool(
        name="web_scrape",
        description="网页解析工具",
        func=lambda **kw: {"message": "网页解析功能尚未实现"},
        args_schema=WebScrapeInput
    )

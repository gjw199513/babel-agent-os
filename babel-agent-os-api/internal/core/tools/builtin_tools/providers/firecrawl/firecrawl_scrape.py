#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/14 15:59
@Author  : Open Source Contributors
@File    : firecrawl_scrape.py
"""
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class FirecrawlScrapeInput(BaseModel):
    """网页抓取工具的输入参数"""
    url: str = Field(description="要抓取的网页URL")


@add_attribute("args_schema", FirecrawlScrapeInput)
def firecrawl_scrape(*args, **kwargs):
    """网页抓取函数"""
    return BaseTool(
        name="firecrawl_scrape",
        description="网页抓取工具",
        func=lambda **kw: {"message": "网页抓取功能尚未实现"},
        args_schema=FirecrawlScrapeInput
    )

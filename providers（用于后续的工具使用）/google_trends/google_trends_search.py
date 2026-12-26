#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 10:55
@Author  : gjw199513
@File    : google_trends_search.py
"""
from langchain_community.tools.google_trends.tool import GoogleTrendsQueryRun
from langchain_community.utilities.google_trends import GoogleTrendsAPIWrapper
from langchain_core.pydantic_v1 import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class GoogleTrendsInput(BaseModel):
    query: str = Field(description="需要查询趋势的关键词")


@add_attribute("args_schema", GoogleTrendsInput)
def google_trends_search(**kwargs) -> BaseTool:
    """返回Google Trends搜索工具"""
    return GoogleTrendsQueryRun(
        description="一个用于查询Google搜索趋势的工具，当你需要了解某个关键词的搜索热度变化时可以使用该工具，输入应为查询关键词",
        api_wrapper=GoogleTrendsAPIWrapper(),
        args_schema=GoogleTrendsInput,
    ) 
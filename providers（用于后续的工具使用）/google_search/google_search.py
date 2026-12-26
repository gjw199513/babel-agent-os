#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 10:15
@Author  : gjw199513
@File    : google_search.py
"""
from langchain_community.tools.google_search.tool import GoogleSearchResults
from langchain_community.utilities.google_search import GoogleSearchAPIWrapper
from langchain_core.pydantic_v1 import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class GoogleSearchInput(BaseModel):
    query: str = Field(description="需要搜索的查询语句")


@add_attribute("args_schema", GoogleSearchInput)
def google_search(**kwargs) -> BaseTool:
    """返回Google搜索工具"""
    return GoogleSearchResults(
        description="一个强大的搜索工具，当你需要查询最新信息、搜索网页或获取特定信息时可以使用该工具，输入应为查询语句",
        args_schema=GoogleSearchInput,
    ) 
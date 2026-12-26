#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 10:45
@Author  : gjw199513
@File    : brave_search.py
"""
from langchain_community.tools.brave_search.tool import BraveSearch
from langchain_core.pydantic_v1 import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class BraveSearchInput(BaseModel):
    query: str = Field(description="需要搜索的查询语句")


@add_attribute("args_schema", BraveSearchInput)
def brave_search(**kwargs) -> BaseTool:
    """返回Brave搜索工具"""
    return BraveSearch(
        description="一个注重隐私的搜索工具，当你需要搜索网页或获取特定信息时可以使用该工具，输入应为查询语句",
        args_schema=BraveSearchInput,
    ) 
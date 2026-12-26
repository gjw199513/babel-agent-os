#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 11:00
@Author  : gjw199513
@File    : google_places_search.py
"""
from langchain_community.tools.google_places.tool import GooglePlacesTool
from langchain_core.pydantic_v1 import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class GooglePlacesInput(BaseModel):
    query: str = Field(description="需要查询的地点名称")


@add_attribute("args_schema", GooglePlacesInput)
def google_places_search(**kwargs) -> BaseTool:
    """返回Google Places搜索工具"""
    return GooglePlacesTool(
        description="一个用于查询地点信息的工具，当你需要了解某个地点的详细信息、评分、评论等时可以使用该工具，输入应为地点名称",
        args_schema=GooglePlacesInput,
    ) 
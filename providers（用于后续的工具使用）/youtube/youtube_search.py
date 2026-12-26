#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 10:20
@Author  : gjw199513
@File    : youtube_search.py
"""
from langchain_community.tools.youtube.search import YouTubeSearchTool
from langchain_core.pydantic_v1 import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class YouTubeSearchInput(BaseModel):
    query: str = Field(description="需要在YouTube上搜索的查询语句")


@add_attribute("args_schema", YouTubeSearchInput)
def youtube_search(**kwargs) -> BaseTool:
    """返回YouTube搜索工具"""
    return YouTubeSearchTool(
        description="一个用于搜索YouTube视频的工具，输入应为查询语句",
        args_schema=YouTubeSearchInput,
    ) 
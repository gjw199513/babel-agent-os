#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 10:00
@Author  : gjw199513
@File    : arxiv_search.py
"""
from langchain_community.tools.arxiv.tool import ArxivQueryRun
from langchain_community.utilities.arxiv import ArxivAPIWrapper
from langchain_core.pydantic_v1 import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class ArxivInput(BaseModel):
    query: str = Field(description="搜索查询语句")


@add_attribute("args_schema", ArxivInput)
def arxiv_search(**kwargs) -> BaseTool:
    """返回Arxiv搜索工具"""
    return ArxivQueryRun(
        description="一个用于搜索物理学、数学、计算机科学等学术论文的工具，输入应为搜索查询语句",
        api_wrapper=ArxivAPIWrapper(),
        args_schema=ArxivInput,
    ) 
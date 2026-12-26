#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 10:10
@Author  : gjw199513
@File    : pubmed_search.py
"""
from langchain_community.tools.pubmed.tool import PubmedQueryRun
from langchain_community.utilities.pubmed import PubMedAPIWrapper
from langchain_core.pydantic_v1 import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class PubmedInput(BaseModel):
    query: str = Field(description="医学相关查询语句")


@add_attribute("args_schema", PubmedInput)
def pubmed_search(**kwargs) -> BaseTool:
    """返回PubMed搜索工具"""
    return PubmedQueryRun(
        description="一个用于搜索医学、健康和生物医学文献的工具，输入应为查询语句",
        api_wrapper=PubMedAPIWrapper(),
        args_schema=PubmedInput,
    ) 
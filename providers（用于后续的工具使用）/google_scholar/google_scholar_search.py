#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 10:50
@Author  : gjw199513
@File    : google_scholar_search.py
"""
from langchain_community.tools.google_scholar.tool import GoogleScholarQueryRun
from langchain_community.utilities.google_scholar import GoogleScholarAPIWrapper
from langchain_core.pydantic_v1 import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class GoogleScholarInput(BaseModel):
    query: str = Field(description="需要搜索的学术论文查询语句")


@add_attribute("args_schema", GoogleScholarInput)
def google_scholar_search(**kwargs) -> BaseTool:
    """返回Google Scholar搜索工具"""
    return GoogleScholarQueryRun(
        description="一个用于搜索学术论文的工具，当你需要查找学术研究、科学论文或最新的研究成果时可以使用该工具，输入应为查询语句",
        api_wrapper=GoogleScholarAPIWrapper(),
        args_schema=GoogleScholarInput,
    ) 
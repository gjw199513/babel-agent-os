#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 10:05
@Author  : gjw199513
@File    : wolfram_alpha_search.py
"""
from langchain_community.tools.wolfram_alpha.tool import WolframAlphaQueryRun
from langchain_community.utilities.wolfram_alpha import WolframAlphaAPIWrapper
from langchain_core.pydantic_v1 import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class WolframAlphaInput(BaseModel):
    query: str = Field(description="数学、科学等查询语句")


@add_attribute("args_schema", WolframAlphaInput)
def wolfram_alpha_search(**kwargs) -> BaseTool:
    """返回Wolfram Alpha搜索工具"""
    return WolframAlphaQueryRun(
        description="一个用于解答数学、科学、技术、文化、社会和日常生活问题的工具，输入应为查询语句",
        api_wrapper=WolframAlphaAPIWrapper(),
        args_schema=WolframAlphaInput,
    ) 
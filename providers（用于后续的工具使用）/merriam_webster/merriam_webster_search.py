#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 10:30
@Author  : gjw199513
@File    : merriam_webster_search.py
"""
from langchain_community.tools.merriam_webster.tool import MerriamWebsterQueryRun
from langchain_community.utilities.merriam_webster import MerriamWebsterAPIWrapper
from langchain_core.pydantic_v1 import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class MerriamWebsterInput(BaseModel):
    query: str = Field(description="需要查询定义的单词")


@add_attribute("args_schema", MerriamWebsterInput)
def merriam_webster_search(**kwargs) -> BaseTool:
    """返回Merriam-Webster搜索工具"""
    return MerriamWebsterQueryRun(
        description="一个用于查询单词定义的工具，输入应为需要查询的单词",
        api_wrapper=MerriamWebsterAPIWrapper(),
        args_schema=MerriamWebsterInput,
    ) 
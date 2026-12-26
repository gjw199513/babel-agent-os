#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/3/27 08:25
@Author  : gjw199513
@File    : pandas_query.py
"""
import pandas as pd
from langchain_community.tools import PythonAstREPLTool
from langchain_core.pydantic_v1 import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class PandasQueryInput(BaseModel):
    query: str = Field(description="需要对DataFrame执行的数据分析操作")
    df_name: str = Field(description="要操作的DataFrame变量名")


@add_attribute("args_schema", PandasQueryInput)
def pandas_query(**kwargs) -> BaseTool:
    """返回Pandas数据分析工具"""
    return PythonAstREPLTool(
        description="一个用于数据分析的工具，基于Pandas库进行DataFrame操作。当你需要对数据进行分析、处理、统计或可视化时可以使用该工具。工具接受一个查询语句和一个DataFrame变量名。",
        args_schema=PandasQueryInput,
    )
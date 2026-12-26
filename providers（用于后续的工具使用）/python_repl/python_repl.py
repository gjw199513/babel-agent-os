#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/3/27 08:30
@Author  : gjw199513
@File    : python_repl.py
"""
from langchain_community.tools import PythonREPLTool
from langchain_core.pydantic_v1 import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class PythonREPLInput(BaseModel):
    query: str = Field(description="需要执行的Python代码")


@add_attribute("args_schema", PythonREPLInput)
def python_repl(**kwargs) -> BaseTool:
    """返回Python REPL执行工具"""
    return PythonREPLTool(
        description="一个Python代码执行环境，可以执行任意Python代码并返回结果。当你需要进行复杂计算、数据处理或编写执行Python脚本时可以使用该工具。工具的输入是Python代码。",
        args_schema=PythonREPLInput,
    ) 
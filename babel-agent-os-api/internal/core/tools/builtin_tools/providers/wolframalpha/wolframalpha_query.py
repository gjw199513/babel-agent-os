#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 10:00
@Author  : Open Source Contributors
@File    : wolframalpha_query.py
"""
import os

from langchain_community.tools.wolfram_alpha.tool import WolframAlphaQueryRun
from langchain_community.utilities.wolfram_alpha import WolframAlphaAPIWrapper
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class WolframAlphaArgsSchema(BaseModel):
    query: str = Field(description="输入应该是一个计算问题，格式清晰明确，比如'what is the mass of the earth?'")


@add_attribute("args_schema", WolframAlphaArgsSchema)
def wolframalpha_query(**kwargs) -> BaseTool:
    app_id = os.getenv("WOLFRAM_ALPHA_APPID")
    if app_id:
        kwargs["wolfram_alpha_appid"] = app_id
    """返回WolframAlpha查询工具"""
    tool = WolframAlphaQueryRun(
        api_wrapper=WolframAlphaAPIWrapper(**kwargs),
        args_schema=WolframAlphaArgsSchema,
    )
    # 确保工具具有正确的args_schema类属性
    tool.args_schema = WolframAlphaArgsSchema
    return tool

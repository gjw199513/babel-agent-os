#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 10:35
@Author  : gjw199513
@File    : openweathermap_search.py
"""
from langchain_community.tools.openweathermap.tool import OpenWeatherMapQueryRun
from langchain_community.utilities.openweathermap import OpenWeatherMapAPIWrapper
from langchain_core.pydantic_v1 import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class OpenWeatherMapInput(BaseModel):
    location: str = Field(description="需要查询天气的地点，例如：London,GB")


@add_attribute("args_schema", OpenWeatherMapInput)
def openweathermap_search(**kwargs) -> BaseTool:
    """返回OpenWeatherMap搜索工具"""
    return OpenWeatherMapQueryRun(
        description="一个用于查询指定地点天气信息的工具，输入应为地点名称",
        api_wrapper=OpenWeatherMapAPIWrapper(),
        args_schema=OpenWeatherMapInput,
    ) 
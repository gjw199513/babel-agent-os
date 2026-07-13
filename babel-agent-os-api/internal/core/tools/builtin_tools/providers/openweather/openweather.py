#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/13 09:30
@Author  : Open Source Contributors
@File    : openweather.py
"""
from typing import Type, Any, Dict, List, Optional

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class WeatherForecastArgsSchema(BaseModel):
    location: str = Field(description="查询天气的位置，例如：北京、上海、广州")
    days: int = Field(default=1, description="预报的天数，默认为1天")
    language: str = Field(default="zh_cn", description="返回结果的语言，例如：zh_cn、en")


class WeatherForecastTool(BaseTool):
    """天气预报工具"""
    name: str = "weather_forecast"
    description: str = "获取指定位置的天气预报信息"
    args_schema: Type[BaseModel] = WeatherForecastArgsSchema

    def _run(self, *args: Any, **kwargs: Any) -> str:
        """获取天气预报"""
        try:
            # 获取参数
            location = kwargs.get("location", "").strip()
            days = kwargs.get("days", 1)
            language = kwargs.get("language", "zh_cn")

            if not location:
                return "位置不能为空"

            if days < 1 or days > 7:
                return "预报天数必须在1-7之间"

            # 模拟天气预报
            return f"{location}未来{days}天天气预报（模拟数据）：晴天，温度20-28℃，微风"

        except Exception as e:
            return f"获取天气预报时出错: {str(e)}"


@add_attribute("args_schema", WeatherForecastArgsSchema)
def weather_forecast(**kwargs) -> BaseTool:
    """返回天气预报工具"""
    return WeatherForecastTool()

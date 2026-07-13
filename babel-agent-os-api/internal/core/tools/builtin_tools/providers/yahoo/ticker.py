#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/4/1 10:51
@Author  : Open Source Contributors
@File    : ticker.py
"""
from typing import Any

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class TickerArgsSchema(BaseModel):
    symbol: str = Field(description="股票代码，例如 AAPL")


@add_attribute("args_schema", TickerArgsSchema)
def ticker(**kwargs) -> BaseTool:
    """返回雅虎财经股票信息查询工具"""
    from langchain.tools.base import Tool

    def _run(symbol: str) -> str:
        """执行雅虎财经股票信息查询"""
        if not symbol:
            return "请输入股票代码"

        try:
            # 导入yfinance库
            import yfinance

            # 获取股票信息
            ticker_info = yfinance.Ticker(symbol).info
            return str(ticker_info)
        except ImportError:
            return "未安装yfinance库，请使用pip install yfinance安装"
        except Exception as e:
            return f"查询股票信息时出错: {str(e)}"

    return Tool(
        name="ticker",
        description="查询雅虎财经股票信息，输入应为股票代码，如AAPL",
        func=_run,
        args_schema=TickerArgsSchema,
    )
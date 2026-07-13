#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/4/1 10:53
@Author  : Open Source Contributors
@File    : news.py
"""
from typing import Any

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class NewsArgsSchema(BaseModel):
    symbol: str = Field(description="股票代码，例如 AAPL")


@add_attribute("args_schema", NewsArgsSchema)
def news(**kwargs) -> BaseTool:
    """返回雅虎财经新闻查询工具"""
    from langchain.tools.base import Tool

    def _run(symbol: str) -> str:
        """执行雅虎财经新闻查询"""
        if not symbol:
            return "请输入股票代码"

        try:
            # 导入yfinance库
            import yfinance

            # 获取公司信息
            company = yfinance.Ticker(symbol)

            # 检查公司是否存在
            try:
                if company.isin is None:
                    return f"未找到股票代码为 {symbol} 的公司"
            except Exception:
                return f"未找到股票代码为 {symbol} 的公司"

            # 获取新闻链接
            links = []
            try:
                links = [n["link"] for n in company.news if n["type"] == "STORY"]
            except Exception:
                pass

            if not links:
                return f"未找到关于 {symbol} 的新闻"

            # 返回新闻链接
            result = "\n\n".join(links)
            return result
        except ImportError:
            return "未安装yfinance库，请使用pip install yfinance安装"
        except Exception as e:
            return f"查询新闻时出错: {str(e)}"

    return Tool(
        name="news",
        description="查询雅虎财经股票相关新闻，输入应为股票代码，如AAPL",
        func=_run,
        args_schema=NewsArgsSchema,
    )
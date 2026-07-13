#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/4/1 10:55
@Author  : Open Source Contributors
@File    : analytics.py
"""
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class AnalyticsArgsSchema(BaseModel):
    symbol: str = Field(description="股票代码，例如 AAPL")
    start_date: str = Field(description="开始日期，格式为YYYY-MM-DD", default="")
    end_date: str = Field(description="结束日期，格式为YYYY-MM-DD", default="")


@add_attribute("args_schema", AnalyticsArgsSchema)
def analytics(**kwargs) -> BaseTool:
    """返回雅虎财经分析工具"""
    from langchain.tools.base import Tool

    def _run(symbol: str, start_date: str = "", end_date: str = "") -> str:
        """执行雅虎财经分析"""
        if not symbol:
            return "请输入股票代码"

        try:
            # 导入必要的库
            import pandas as pd
            import yfinance

            # 设置时间范围
            time_range = [None, None]
            if start_date:
                time_range[0] = start_date
            else:
                time_range[0] = "1800-01-01"

            if end_date:
                time_range[1] = end_date
            else:
                time_range[1] = datetime.now().strftime("%Y-%m-%d")

            # 下载股票数据
            stock_data = yfinance.download(symbol, start=time_range[0], end=time_range[1])

            if stock_data.empty:
                return f"未找到股票代码为 {symbol} 的数据"

            # 分析数据
            max_segments = min(15, len(stock_data))
            rows_per_segment = len(stock_data) // (max_segments or 1)
            summary_data = []

            for i in range(max_segments):
                start_idx = i * rows_per_segment
                end_idx = (i + 1) * rows_per_segment if i < max_segments - 1 else len(stock_data)
                segment_data = stock_data.iloc[start_idx:end_idx]

                segment_summary = {
                    "Start Date": segment_data.index[0].strftime("%Y-%m-%d"),
                    "End Date": segment_data.index[-1].strftime("%Y-%m-%d"),
                    "Average Close": round(segment_data["Close"].mean(), 2),
                    "Average Volume": int(segment_data["Volume"].mean()),
                    "Average Open": round(segment_data["Open"].mean(), 2),
                    "Average High": round(segment_data["High"].mean(), 2),
                    "Average Low": round(segment_data["Low"].mean(), 2),
                    "Average Adj Close": round(segment_data["Adj Close"].mean(), 2),
                    "Max Close": round(segment_data["Close"].max(), 2),
                    "Min Close": round(segment_data["Close"].min(), 2),
                    "Max Volume": int(segment_data["Volume"].max()),
                    "Min Volume": int(segment_data["Volume"].min()),
                }

                summary_data.append(segment_summary)

            # 创建数据框
            summary_df = pd.DataFrame(summary_data)

            return str(summary_df.to_dict())
        except ImportError:
            return "未安装必要的库，请使用pip install yfinance pandas安装"
        except Exception as e:
            return f"分析股票数据时出错: {str(e)}"

    return Tool(
        name="analytics",
        description="分析雅虎财经股票数据，输入应为股票代码和可选的开始/结束日期",
        func=_run,
        args_schema=AnalyticsArgsSchema,
    )
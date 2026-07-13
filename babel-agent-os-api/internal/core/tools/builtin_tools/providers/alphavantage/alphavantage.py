#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/3/31 11:20
@Author  : Open Source Contributors
@File    : alphavantage.py
"""
import json
from typing import Any, ClassVar, Dict, List, Optional, Union

import requests
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class QueryStockInput(BaseModel):
    """股票查询工具输入参数"""
    code: str = Field(description="股票代码，例如：AAPL、MSFT等")


class QueryStockTool(BaseTool):
    """股票查询工具"""
    name: str = "query_stock"
    description: str = "一个查询股票信息的工具，可获取指定股票代码的每日开盘价、最高价、最低价、收盘价和交易量等信息"
    args_schema: type[BaseModel] = QueryStockInput

    # AlphaVantage API配置
    api_url: ClassVar[str] = "https://www.alphavantage.co/query"

    def _run(self, code: str) -> str:
        """运行股票查询工具"""
        if not code:
            return "请提供股票代码"

        # 实际使用时，应从凭据存储中获取API密钥
        api_key = "YOUR_ALPHAVANTAGE_API_KEY"

        params = {
            "function": "TIME_SERIES_DAILY",
            "symbol": code,
            "outputsize": "compact",
            "datatype": "json",
            "apikey": api_key,
        }

        try:
            response = requests.get(url=self.api_url, params=params)
            response.raise_for_status()
            data = response.json()

            # 处理响应数据
            result = self._handle_response(data)

            if not result:
                return f"未找到股票代码 {code} 的相关信息"

            # 生成结果摘要
            summary = []
            for date, values in list(result.items())[:5]:  # 只取最近5天的数据
                summary.append(
                    f"日期: {date}\n"
                    f"  开盘价: {values['open']}\n"
                    f"  最高价: {values['high']}\n"
                    f"  最低价: {values['low']}\n"
                    f"  收盘价: {values['close']}\n"
                    f"  交易量: {values['volume']}"
                )

            return f"股票 {code} 近期数据:\n\n" + "\n\n".join(summary)

        except Exception as e:
            return f"查询股票信息失败: {str(e)}"

    def _handle_response(self, response: Dict[str, Any]) -> Dict[str, Dict[str, str]]:
        """处理API响应数据"""
        result = response.get("Time Series (Daily)", {})
        if not result:
            return {}

        stock_result = {}
        for k, v in result.items():
            stock_result[k] = {
                "open": v.get("1. open"),
                "high": v.get("2. high"),
                "low": v.get("3. low"),
                "close": v.get("4. close"),
                "volume": v.get("5. volume")
            }

        return stock_result


@add_attribute("args_schema", QueryStockInput)
def query_stock(**kwargs) -> BaseTool:
    """返回股票查询工具"""
    return QueryStockTool()

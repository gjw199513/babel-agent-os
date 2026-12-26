#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 11:11
@Author  : gjw199513
@File    : yahoo_finance_news.py
"""
from langchain_community.tools import YahooFinanceNewsTool
from langchain_core.pydantic_v1 import BaseModel
from internal.lib.helper import add_attribute


class YahooFinanceNewsInput(BaseModel):
    query: str = "股票代码或公司名称"


@add_attribute("args_schema", YahooFinanceNewsInput)
def yahoo_finance_news() -> YahooFinanceNewsTool:
    """A tool for getting news about stocks and companies from Yahoo Finance."""
    return YahooFinanceNewsTool()

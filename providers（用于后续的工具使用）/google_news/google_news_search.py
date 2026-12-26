#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 11:08
@Author  : gjw199513
@File    : google_news_search.py
"""
from langchain_community.tools import GoogleNewsQueryRun
from langchain_core.pydantic_v1 import BaseModel
from internal.lib.helper import add_attribute


class GoogleNewsInput(BaseModel):
    query: str = "新闻关键词"


@add_attribute("args_schema", GoogleNewsInput)
def google_news_search() -> GoogleNewsQueryRun:
    """A tool for querying Google News to find relevant news articles."""
    return GoogleNewsQueryRun()

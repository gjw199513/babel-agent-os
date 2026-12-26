#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 11:11
@Author  : gjw199513
@File    : jira_search.py
"""
from langchain_community.tools import JiraSearchTool
from langchain_core.pydantic_v1 import BaseModel
from langchain.tools import Tool


class JiraSearchInput(BaseModel):
    query: str = "搜索关键词"


def jira_search() -> Tool:
    """A tool for searching Jira issues."""
    return Tool(
        name="jira_search",
        description="一个用于搜索Jira问题的工具。",
        func=JiraSearchTool().run,
        args_schema=JiraSearchInput
    ) 
#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 11:11
@Author  : gjw199513
@File    : github_search.py
"""
from langchain.tools import Tool
from langchain_community.tools import GitHubSearchTool
from langchain_core.pydantic_v1 import BaseModel


class GitHubSearchInput(BaseModel):
    query: str = "搜索关键词"


def github_search() -> Tool:
    """A tool for searching GitHub repositories."""
    return Tool(
        name="github_search",
        description="一个用于搜索GitHub代码仓库的工具。",
        func=GitHubSearchTool().run,
        args_schema=GitHubSearchInput
    )

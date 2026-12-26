#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 10:25
@Author  : gjw199513
@File    : reddit_search.py
"""
from langchain_community.tools.reddit_search.tool import RedditSearchRun, RedditSearchSchema
from langchain_community.utilities.reddit_search import RedditSearchAPIWrapper
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


@add_attribute("args_schema", RedditSearchSchema)
def reddit_search(**kwargs) -> BaseTool:
    """返回Reddit搜索工具"""
    return RedditSearchRun(
        description="一个用于搜索Reddit帖子的工具，可以按照子版块(subreddit)、排序方式和时间过滤进行搜索",
        api_wrapper=RedditSearchAPIWrapper(),
    ) 
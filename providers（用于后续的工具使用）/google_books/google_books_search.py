#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 11:11
@Author  : gjw199513
@File    : google_books_search.py
"""
from langchain_community.tools import GoogleBooksQueryRun
from langchain_core.pydantic_v1 import BaseModel
from internal.lib.helper import add_attribute


class GoogleBooksInput(BaseModel):
    query: str = "书籍名称或作者"


@add_attribute("args_schema", GoogleBooksInput)
def google_books_search() -> GoogleBooksQueryRun:
    """A tool for querying Google Books to find book information and previews."""
    return GoogleBooksQueryRun()

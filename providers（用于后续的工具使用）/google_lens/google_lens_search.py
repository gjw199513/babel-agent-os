#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 11:05
@Author  : gjw199513
@File    : google_lens_search.py
"""
from langchain_community.tools import GoogleLensQueryRun
from langchain_core.pydantic_v1 import BaseModel
from internal.lib.helper import add_attribute


class GoogleLensInput(BaseModel):
    query: str = "图片URL或描述"


@add_attribute("args_schema", GoogleLensInput)
def google_lens_search() -> GoogleLensQueryRun:
    """A tool for querying Google Lens to analyze images and find similar images."""
    return GoogleLensQueryRun()

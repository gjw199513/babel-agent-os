#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/3/31 19:30
@Author  : Open Source Contributors
@File    : __init__.py
"""
from internal.core.tools.builtin_tools.providers.crossref.crossref import (
    crossref_query_doi,
    crossref_query_title
)

__all__ = ["crossref_query_doi", "crossref_query_title"]
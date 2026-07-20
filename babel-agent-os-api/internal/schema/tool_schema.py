#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Schemas for the unified API/MCP tool registry."""

from wtforms import StringField
from wtforms.validators import Optional

from pkg.paginator import PaginatorReq


class GetToolProvidersWithPageReq(PaginatorReq):
    """分页查询统一工具提供者。"""

    search_word = StringField("search_word", validators=[Optional()])

#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/14 15:59
@Author  : Open Source Contributors
@File    : website_map.py
"""
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class WebsiteMapInput(BaseModel):
    """网站地图工具的输入参数"""
    domain: str = Field(description="要生成地图的网站域名")
    depth: int = Field(default=2, description="地图深度")


@add_attribute("args_schema", WebsiteMapInput)
def website_map(*args, **kwargs):
    """网站地图函数"""
    return BaseTool(
        name="website_map",
        description="网站地图生成工具",
        func=lambda **kw: {"message": "网站地图功能尚未实现"},
        args_schema=WebsiteMapInput
    )

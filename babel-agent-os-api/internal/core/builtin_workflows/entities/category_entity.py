#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/12/11 16:42
@Author  : Open Source Contributors
@File    : category_entity.py
"""
from pydantic import BaseModel, Field


class CategoryEntity(BaseModel):
    """内置工具分类实体"""
    category: str = Field(default="")  # 分类唯一标识
    name: str = Field(default="")  # 分类对应的名称

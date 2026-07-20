#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/11 15:58
@Author  : Open Source Contributors
@File    : tool_entity.py
"""
from enum import Enum
from typing import Optional, Any

from pydantic import BaseModel, Field


class ToolParamType(str, Enum):
    """工具参数类型枚举类"""
    STRING = "string"
    NUMBER = "number"
    BOOLEAN = "boolean"
    SELECT = "select"


class ToolParam(BaseModel):
    """工具参数类型"""
    name: str  # 参数的实际名字
    label: str  # 参数的展示标签
    type: ToolParamType  # 参数的类型
    required: bool = False  # 是否必填
    default: Optional[Any] = None  # 默认值
    min: Optional[float] = None  # 最小值
    max: Optional[float] = None  # 最大值
    options: list[dict[str, Any]] = Field(default_factory=list)  # 下拉菜单选项列表


class ToolEntity(BaseModel):
    """工具实体类，存储的信息映射的是工具名.yaml里的数据"""
    name: str  # 工具名字
    label: str  # 工具标签
    description: str  # 工具描述
    notice: Optional[str] = None  # 工具使用注意事项
    params: list[ToolParam] = Field(default_factory=list)  # 工具的参数信息
    url: Optional[str] = None  # 获取参数的URL地址
    source_kind: str = "builtin"  # builtin / github / mcp / api
    source_repo: str = ""
    source_commit: str = ""
    source_note_id: str = ""
    source_code_paths: list[str] = Field(default_factory=list)
    workflow_role: str = "node"
    # GitHub tools are grouped by upstream project. These fields are optional
    # so existing builtin, MCP, and API tools keep the old contract.
    package_id: str = ""
    package_label: str = ""
    package_description: str = ""
    package_purpose: str = ""
    package_service_surface: str = ""

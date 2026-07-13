#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/11/25 22:41
@Author  : opensource@example.invalid
@File    : variable_entity.py
"""
import re
from enum import Enum
from typing import Any, Optional, Union
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from internal.exception import ValidateErrorException


class VariableType(str, Enum):
    """变量的类型枚举"""
    STRING = "string"
    TEXT = "text"
    INT = "int"
    FLOAT = "float"
    BOOLEAN = "boolean"
    DATE = "date"
    DATETIME = "datetime"
    FILE = "file"
    JSON = "json"
    OBJECT = "object"
    MAP = "map"
    # 新增列表型数据
    LIST_STRING = "list[string]"
    LIST_INT = "list[int]"
    LIST_FLOAT = "list[float]"
    LIST_BOOLEAN = "list[boolean]"
    LIST_FILE = "list[file]"
    # 通用对象列表，适用于循环体批量处理结构化记录。
    LIST_OBJECT = "list[object]"


# 变量类型与声明的映射
VARIABLE_TYPE_MAP = {
    VariableType.STRING: str,
    VariableType.TEXT: str,
    VariableType.INT: int,
    VariableType.FLOAT: float,
    VariableType.BOOLEAN: bool,
    VariableType.DATE: str,
    VariableType.DATETIME: str,
    VariableType.FILE: dict,
    VariableType.JSON: dict,
    VariableType.OBJECT: dict,
    VariableType.MAP: dict,
    # 新增列表型数据类型映射
    VariableType.LIST_STRING: list[str],
    VariableType.LIST_INT: list[int],
    VariableType.LIST_FLOAT: list[float],
    VariableType.LIST_BOOLEAN: list[bool],
    VariableType.LIST_FILE: list[dict],
    VariableType.LIST_OBJECT: list[dict],
}

# 变量类型默认值映射
VARIABLE_TYPE_DEFAULT_VALUE_MAP = {
    VariableType.STRING: "",
    VariableType.TEXT: "",
    VariableType.INT: 0,
    VariableType.FLOAT: 0,
    VariableType.BOOLEAN: False,
    VariableType.DATE: "",
    VariableType.DATETIME: "",
    VariableType.FILE: {},
    VariableType.JSON: {},
    VariableType.OBJECT: {},
    VariableType.MAP: {},
    # 新增列表型数据默认值添加
    VariableType.LIST_STRING: [],
    VariableType.LIST_INT: [],
    VariableType.LIST_FLOAT: [],
    VariableType.LIST_BOOLEAN: [],
    VariableType.LIST_FILE: [],
    VariableType.LIST_OBJECT: [],
}

# 变量名字正则匹配规则
VARIABLE_NAME_PATTERN = r'^[A-Za-z_][A-Za-z0-9_-]*$'

# 描述最大长度
VARIABLE_DESCRIPTION_MAX_LENGTH = 1024


class VariableValueType(str, Enum):
    """变量内置值类型枚举"""
    REF = "ref"  # 引用类型
    LITERAL = "literal"  # 字面数据/直接输入
    GENERATED = "generated"  # 生成的值，一般用在开始节点或者output中


class VariableEntity(BaseModel):
    """变量实体信息"""

    class Value(BaseModel):
        """变量的实体值信息"""

        class Content(BaseModel):
            """变量内容实体信息，如果类型为引用，则使用content记录引用节点id+引用节点的变量名"""
            ref_node_id: Optional[UUID] = None
            ref_var_name: str = ""

            @field_validator("ref_node_id", mode="before")
            @classmethod
            def validate_ref_node_id(cls, ref_node_id: Optional[UUID]):
                return ref_node_id if ref_node_id != "" else None

        type: VariableValueType = VariableValueType.LITERAL
        # 更新:基础类型新增文件类型和列表型数据，并允许为空，默认值为None
        content: Union[
            Content,
            str,
            int,
            float,
            bool,
            dict,
            list[str],
            list[int],
            list[float],
            list[bool],
            list[dict],
            None,
        ] = None

        @field_validator("content", mode="before")
        @classmethod
        def validate_content(cls, content: Any):
            if isinstance(content, dict) and (
                "ref_node_id" in content or "ref_var_name" in content
            ):
                return cls.Content(**content)
            return content

    name: str = ""  # 变量的名字
    description: str = ""  # 变量的描述信息
    required: bool = True  # 变量是否必填
    type: VariableType = VariableType.STRING  # 变量的类型
    value: Value = Field(
        default_factory=lambda: VariableEntity.Value(
            type=VariableValueType.LITERAL,
            content="",
        )
    )  # 变量对应的值
    meta: dict[str, Any] = Field(default_factory=dict)  # 变量元数据，存储一些额外的信息
    properties: dict[str, "VariableEntity"] = Field(default_factory=dict)  # object 类型的子属性结构

    @field_validator("type", mode="before")
    @classmethod
    def validate_type(cls, value: Any) -> Any:
        """兼容旧图里出现过的大小写不一致列表类型。"""
        if isinstance(value, str) and value == "list[BOOLEAN]":
            return VariableType.LIST_BOOLEAN
        return value

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        """自定义校验函数，用于校验变量名字"""
        if not re.match(VARIABLE_NAME_PATTERN, value):
            raise ValidateErrorException("变量名字仅支持字母、数字和下划线，且以字母/下划线为开头")
        return value

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str) -> str:
        """自定义校验函数，用于校验描述信息，截取前1024个字符"""
        return value[:VARIABLE_DESCRIPTION_MAX_LENGTH]

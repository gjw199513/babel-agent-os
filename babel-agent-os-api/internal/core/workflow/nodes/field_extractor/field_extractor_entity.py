#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/12/18 12:10
@Author  : Open Source Contributors
@File    : field_extractor_entity.py
"""
from typing import Literal, Optional, List
from enum import Enum

from pydantic import Field, field_validator

from internal.core.workflow.entities.node_entity import BaseNodeData
from internal.core.workflow.entities.variable_entity import VariableEntity, VariableValueType


class DataFormatType(str, Enum):
    """数据格式类型"""
    JSON = "json"  # JSON格式
    XML = "xml"  # XML格式
    TEXT = "text"  # 纯文本格式
    CSV = "csv"  # CSV格式
    MARKDOWN = "markdown"  # Markdown格式


class FieldExtractorNodeData(BaseNodeData):
    """字段提取器节点数据"""
    input_format: DataFormatType = Field(
        default=DataFormatType.JSON,
        description="输入数据的格式类型"
    )  # 输入数据的格式类型

    extraction_path: str = Field(
        description="提取路径，例如JSON时使用JSONPath如$.data.result，XML时使用XPath如/root/data/item"
    )  # 提取路径

    # 可选的默认值，当提取失败时返回
    default_value: Optional[str] = Field(
        default=None,
        description="提取失败时返回的默认值"
    )  # 默认值

    # 高级选项: 如何处理提取到的数组
    array_handling: Literal["first", "last", "all", "join"] = Field(
        default="all",
        description="如何处理提取到的数组: 第一个元素(first)、最后一个元素(last)、所有元素(all)、合并成字符串(join)"
    )  # 数组处理方式

    # 当array_handling=join时的分隔符
    join_delimiter: Optional[str] = Field(
        default=",",
        description="当array_handling=join时使用的分隔符"
    )  # 连接分隔符

    inputs: List[VariableEntity] = Field(
        default_factory=lambda: [
            VariableEntity(name="input", value={"type": VariableValueType.REF})
        ],
        description="输入变量列表，支持多个输入变量，按顺序尝试提取字段"
    )  # 输入列表信息

    outputs: List[VariableEntity] = Field(
        default_factory=lambda: [
            VariableEntity(name="output", value={"type": VariableValueType.GENERATED})
        ],
        description="输出变量，固定为一个output变量"
    )  # 输出变量

    @field_validator("outputs", mode="before")
    @classmethod
    def validate_outputs(cls, value: List[VariableEntity]):
        """确保输出变量格式正确"""
        return [
            VariableEntity(name="output", value={"type": VariableValueType.GENERATED})
        ]

    @field_validator("inputs")
    @classmethod
    def validate_inputs(cls, value: List[VariableEntity]):
        """确保至少有一个输入变量"""
        if not value or len(value) == 0:
            return [VariableEntity(name="input", value={"type": VariableValueType.REF})]
        return value

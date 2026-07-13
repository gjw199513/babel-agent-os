#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/10/31 15:38
@Author  : Open Source Contributors
@File    : document_extractor_entity.py
"""
from typing import List

from pydantic import Field, field_validator

from internal.core.workflow.entities.node_entity import BaseNodeData, NodeType
from internal.core.workflow.entities.variable_entity import VariableEntity, VariableType, VariableValueType


class DocumentExtractorNodeData(BaseNodeData):
    """文档提取器节点数据结构"""
    node_type: NodeType = NodeType.DOCUMENT_EXTRACTOR
    # 是否处理数组文件
    is_array_file: bool = Field(default=False)
    # 文档提取输出的变量名
    output_var_name: str = Field(default="contents")
    # 输入变量信息
    inputs: List[VariableEntity] = Field(
        default_factory=lambda: [
            VariableEntity(
                name="files",
                type=VariableType.STRING,  # 使用STRING作为默认类型，实际上会根据引用的变量类型动态处理
                required=True,
                value=VariableEntity.Value(type=VariableValueType.LITERAL, content="")
            )
        ]
    )
    # 输出变量信息
    outputs: List[VariableEntity] = Field(
        default_factory=lambda: [
            VariableEntity(
                name="contents",
                type=VariableType.LIST_STRING,
                required=True,
                value=VariableEntity.Value(type=VariableValueType.LITERAL, content="")
            )
        ]
    )

    @field_validator("inputs")
    @classmethod
    def validate_inputs(cls, value: List[VariableEntity]):
        """校验输入变量信息"""
        # 确保只有一个files输入变量，防止重复
        if not value:
            # 如果为空，返回默认的单个files变量
            return [
                VariableEntity(
                    name="files",
                    type=VariableType.STRING,  # 使用STRING作为默认类型，实际上会根据引用的变量类型动态处理
                    required=True,
                    value=VariableEntity.Value(type=VariableValueType.LITERAL, content="")
                )
            ]

        # 如果已有多个变量，过滤掉重复的files变量，只保留第一个
        files_seen = False
        filtered_inputs = []

        for item in value:
            if item.name == "files":
                if not files_seen:
                    # 保持原始类型，不强制设置为STRING
                    filtered_inputs.append(item)
                    files_seen = True
            else:
                filtered_inputs.append(item)

        # 如果没有files变量，添加一个默认的
        if not files_seen:
            filtered_inputs.append(
                VariableEntity(
                    name="files",
                    type=VariableType.STRING,  # 使用STRING作为默认类型，实际上会根据引用的变量类型动态处理
                    required=True,
                    value=VariableEntity.Value(type=VariableValueType.LITERAL, content="")
                )
            )

        return filtered_inputs

    @field_validator("outputs")
    @classmethod
    def validate_outputs(cls, value: List[VariableEntity]):
        """校验输出变量信息"""
        # 确保只有一个contents输出变量
        if not value:
            return [
                VariableEntity(
                    name="contents",
                    type=VariableType.LIST_STRING,
                    required=True,
                    value=VariableEntity.Value(type=VariableValueType.LITERAL, content="")
                )
            ]

        # 确保有一个名为contents的输出变量
        contents_seen = False
        filtered_outputs = []

        for item in value:
            if item.name == "contents":
                if not contents_seen:
                    # 确保类型是LIST_STRING
                    item.type = VariableType.LIST_STRING
                    filtered_outputs.append(item)
                    contents_seen = True
            else:
                filtered_outputs.append(item)

        # 如果没有contents变量，添加一个默认的
        if not contents_seen:
            filtered_outputs.append(
                VariableEntity(
                    name="contents",
                    type=VariableType.LIST_STRING,
                    required=True,
                    value=VariableEntity.Value(type=VariableValueType.LITERAL, content="")
                )
            )

        return filtered_outputs

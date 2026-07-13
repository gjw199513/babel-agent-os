#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/7/31 11:00
@Author  : AI Assistant
@File    : loop_entity.py
"""
from enum import Enum
from typing import List

from pydantic import BaseModel, Field, field_validator

from internal.core.workflow.entities.node_entity import BaseNodeData
from internal.core.workflow.entities.variable_entity import VariableEntity, VariableType, VariableValueType


# 新增：终止条件模型
class ConditionOperator(str, Enum):
    CONTAINS = "contains"
    NOT_CONTAINS = "not_contains"
    START_WITH = "start_with"
    END_WITH = "end_with"
    IS = "is"
    IS_NOT = "is_not"
    IS_EMPTY = "is_empty"
    IS_NOT_EMPTY = "is_not_empty"
    EQUAL = "=="
    NOT_EQUAL = "!="
    GREATER_THAN = ">"
    LESS_THAN = "<"
    GREATER_THAN_OR_EQUAL = ">="
    LESS_THAN_OR_EQUAL = "<="


class TerminationCondition(BaseModel):
    variable_selector: str = Field(description="要检查的变量 ('item' 或 'index' 或 'result.属性名')")
    operator: ConditionOperator = Field(description="比较操作符")
    value: str = Field(default="", description="要比较的值")  # 值统一存储为字符串

    @field_validator("variable_selector")
    @classmethod
    def validate_selector(cls, v):
        if v in ['item', 'index'] or v.startswith('result.'):
            return v
        raise ValueError("variable_selector must be 'item', 'index' or start with 'result.'")


class LoopNodeData(BaseNodeData):
    """循环节点数据实体"""
    # iterator_selector 现在通过 inputs[0].value.content 来表示
    # iterator_selector: NodeVariableSelector = Field(
    #     default_factory=NodeVariableSelector,
    #     description="要迭代的列表变量选择器"
    # )
    output_type: str = Field(default="list", description="输出聚合类型，当前仅支持列表")  # 保留字段，暂未使用
    workflow_ids: List[str] = Field(
        default_factory=list,
        description="关联的工作流ID列表，将作为循环体执行"
    )
    inputs: List[VariableEntity] = Field(
        default=[
            VariableEntity(
                name="iterator",
                type=VariableType.LIST_STRING,  # 默认为字符串列表，前端可选其他列表类型
                value=VariableEntity.Value(type=VariableValueType.GENERATED, content=None),
                required=True
            )
        ],
        min_length=1,
        max_length=1,  # 强制只有一个输入 'iterator'
        description="节点输入参数，固定为 iterator"
    )
    outputs: List[VariableEntity] = Field(
        default=[
            VariableEntity(
                name="outputs", # 确保只有这一个输出
                type=VariableType.LIST_STRING,  # 聚合结果默认为字符串列表，可根据需要调整
                value=VariableEntity.Value(type=VariableValueType.GENERATED, content=None)
            )
        ],
        max_length=1, # 强制只有一个输出
        description="节点输出参数，聚合了每次循环的结果"
    )
    # 新增：终止条件列表
    termination_conditions: List[TerminationCondition] = Field(
        default_factory=list,
        description="循环终止条件列表"
    )
    # 新增：条件组合模式
    termination_operator_mode: str = Field(
        default="or",
        description="终止条件组合模式：'and'(全部满足) 或 'or'(任一满足)"
    )
    # 新增：最大循环次数
    max_loops: int = Field(
        default=100,
        ge=1,
        description="最大循环次数，防止无限循环"
    )
    # 新增：强制多次迭代模式
    force_multiple_iterations: bool = Field(
        default=False,
        description="强制多次迭代模式，当为True时，即使满足终止条件也会继续循环直到遍历完所有元素或达到最大循环次数"
    )

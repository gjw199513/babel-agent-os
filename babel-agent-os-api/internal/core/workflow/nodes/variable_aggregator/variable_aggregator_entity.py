#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/12/14 15:13
@Author  : Open Source Contributors
@File    : variable_aggregator_entity.py
"""
from typing import List
from pydantic import BaseModel, Field, model_validator

from internal.core.workflow.entities.node_entity import BaseNodeData
from internal.core.workflow.entities.variable_entity import VariableEntity, VariableValueType


class AggregationGroup(BaseModel):
    """聚合分组，支持多组变量聚合"""
    name: str = ""  # 分组名称
    inputs: List[VariableEntity] = Field(default_factory=list)  # 输入变量
    output: VariableEntity = Field(default_factory=lambda: VariableEntity(
        name="output",
        value={"type": VariableValueType.GENERATED}
    ))  # 输出变量


class VariableAggregatorNodeData(BaseNodeData):
    """变量聚合器节点数据"""
    enable_grouping: bool = False  # 是否启用聚合分组
    groups: List[AggregationGroup] = Field(default_factory=list)  # 变量聚合分组列表
    inputs: List[VariableEntity] = Field(default_factory=list)  # 输入变量列表
    outputs: List[VariableEntity] = Field(
        default_factory=lambda: [
            VariableEntity(name="output", value={"type": VariableValueType.GENERATED})
        ]
    )  # 输出变量列表

    @model_validator(mode="after")
    def validate_outputs(self):
        """验证输出变量，根据是否启用分组选择不同的输出方式"""
        if self.enable_grouping:
            # 如果启用了分组，则从分组中提取输出变量
            outputs = []
            for group in self.groups:
                if hasattr(group, "output") and group.output:
                    outputs.append(group.output)
            self.outputs = outputs
        else:
            # 如果未启用分组，则使用默认输出
            self.outputs = [
                VariableEntity(name="output", value={"type": VariableValueType.GENERATED})
            ]
        return self

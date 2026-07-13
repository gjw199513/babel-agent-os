#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2025/6/15 10:40
@Author  : Open Source Contributors
@File    : ifelse_entity.py
"""
from pydantic import BaseModel, Field, field_validator
import uuid

from internal.core.workflow.entities.node_entity import BaseNodeData
from internal.core.workflow.entities.variable_entity import VariableEntity
from internal.exception import FailException


class ConditionConfig(BaseModel):
    """条件配置，存储变量名、条件类型、比较值、条件组合操作符和条件类型"""
    variable_name: str = Field(default="")  # 变量名
    condition_type: str = Field(default="contains")  # 条件类型
    value: str = Field(default="")  # 比较值
    operator: str = Field(default="and")  # 条件组合操作符(and/or)
    branch_type: str = Field(default="if")  # 分支类型，if 或 elif
    group_index: int | None = Field(default=None) # ELIF 分组索引
    source_handle_id: str | None = Field(default=None) # 条件唯一句柄ID


class IfElseNodeData(BaseNodeData):
    """IF/ELSE条件分支节点数据"""
    inputs: list[VariableEntity] = Field(default_factory=list)  # 输入变量信息
    outputs: list[VariableEntity] = Field(default_factory=list)  # 输出变量信息
    classes: list[ConditionConfig] = Field(default_factory=list) # 分支条件列表 (IF/ELIF)
    else_source_handle_id: str | None = Field(default_factory=lambda: str(uuid.uuid4())) # ELSE 分支的唯一句柄 ID

    @field_validator("inputs")
    @classmethod
    def validate_inputs(cls, value: list[VariableEntity]):
        """校验输入变量信息"""
        if len(value) == 0:
            raise FailException("条件分支节点输入变量不能为空")
        return value

    @field_validator("outputs")
    @classmethod
    def validate_outputs(cls, value: list[VariableEntity]):
        """校验输出变量信息"""
        # 条件分支节点不需要输出变量
        return value

    @field_validator("classes")
    @classmethod
    def validate_classes(cls, value: list[ConditionConfig]):
        """校验条件列表，确保有效性"""
        if not value:
            return value

        branches = {}
        for cond in value:
            if cond.branch_type not in branches:
                branches[cond.branch_type] = []
            branches[cond.branch_type].append(cond)

        if "if" not in branches or len(branches["if"]) == 0:
            raise FailException("条件分支节点必须有至少一个IF条件")

        for branch_type, conditions in branches.items():
            if branch_type == "if":
                if len(conditions) > 1:
                    operator = conditions[0].operator
                    for cond in conditions[1:]:
                        if cond.operator != operator:
                            cond.operator = operator
            elif branch_type == "elif":
                elif_groups = {}
                for cond in conditions:
                    group_idx = cond.group_index if cond.group_index is not None else 0
                    if group_idx not in elif_groups:
                        elif_groups[group_idx] = []
                    elif_groups[group_idx].append(cond)

                for group_idx, group_conditions in elif_groups.items():
                    if len(group_conditions) > 1:
                        operator = group_conditions[0].operator
                        for cond in group_conditions[1:]:
                            if cond.operator != operator:
                                cond.operator = operator

        return value

    @field_validator("else_source_handle_id", mode="before")
    @classmethod
    def validate_else_source_handle_id(cls, v: str | None):
        """Ensure else_source_handle_id is populated."""
        if v is None:
            return str(uuid.uuid4())
        return v

    def get_classes_by_type(self, branch_type: str) -> list[ConditionConfig]:
        """获取指定类型的条件"""
        return [cond for cond in self.classes if cond.branch_type == branch_type]

    def get_if_classes(self) -> list[ConditionConfig]:
        """获取IF条件"""
        return self.get_classes_by_type("if")

    def get_elif_classes_groups(self) -> list[list[ConditionConfig]]:
        """获取ELIF条件组 (按 group_index 分组)"""
        elif_groups = {}
        for cond in self.get_classes_by_type("elif"):
            group_idx = cond.group_index if cond.group_index is not None else 0
            if group_idx not in elif_groups:
                elif_groups[group_idx] = []
            elif_groups[group_idx].append(cond)

        return [elif_groups[key] for key in sorted(elif_groups.keys())]

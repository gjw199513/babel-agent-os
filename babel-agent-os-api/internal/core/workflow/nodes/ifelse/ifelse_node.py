#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2025/6/15 10:42
@Author  : Open Source Contributors
@File    : ifelse_node.py
"""
from typing import Optional

from langchain_core.runnables import RunnableConfig

from internal.core.workflow.entities.workflow_entity import WorkflowState
from internal.core.workflow.nodes import BaseNode
from internal.core.workflow.utils.helper import extract_variables_from_state
from .ifelse_entity import IfElseNodeData, ConditionConfig


class IfElseNode(BaseNode):
    """条件分支节点"""
    node_data: IfElseNodeData

    def _evaluate_condition(self, condition: ConditionConfig, variables: dict) -> bool:
        """评估单个条件"""
        if not condition.variable_name or condition.variable_name not in variables:
            return False

        var_value = variables.get(condition.variable_name, "")
        condition_type = condition.condition_type
        compare_value = condition.value

        # 确定变量数据类型，优先尝试数字类型和布尔类型
        var_type = "string"  # 默认为字符串

        # 尝试转换为数字类型
        try:
            if isinstance(var_value, (int, float)):
                # 如果已经是数字类型，直接使用
                var_type = "float" if isinstance(var_value, float) else "int"
            elif isinstance(var_value, str) and var_value:
                # 尝试将字符串转换为数字
                if "." in var_value:
                    var_value = float(var_value)
                    var_type = "float"
                else:
                    var_value = int(var_value)
                    var_type = "int"
        except (ValueError, TypeError):
            # 尝试转换为布尔类型
            if isinstance(var_value, bool):
                var_type = "boolean"
            elif isinstance(var_value, str) and var_value.lower() in ["true", "false"]:
                var_value = var_value.lower() == "true"
                var_type = "boolean"
            else:
                # 仍然保持原始类型
                var_value = str(var_value)
                var_type = "string"

        # 尝试转换比较值为相同类型
        try:
            if var_type == "float":
                compare_value = float(compare_value)
            elif var_type == "int":
                compare_value = int(compare_value)
            elif var_type == "boolean":
                if isinstance(compare_value, bool):
                    pass  # 已经是布尔类型
                elif isinstance(compare_value, str):
                    compare_value = compare_value.lower() == "true"
                else:
                    compare_value = bool(compare_value)
        except (ValueError, TypeError):
            # 如果比较值无法转换为匹配的类型
            # 对于数字和布尔比较，我们可以尝试特殊处理一些情况
            if var_type in ["int", "float"] and condition_type in ["is_empty", "is_not_empty"]:
                # 这些条件不需要转换比较值
                pass
            else:
                # 回退到字符串比较，将两者都转为字符串
                var_value = str(var_value)
                compare_value = str(compare_value)
                var_type = "string"

        # 字符串类型条件
        if var_type == "string":
            var_value = str(var_value)
            compare_value = str(compare_value)
            if condition_type == "contains":
                return compare_value in var_value
            elif condition_type == "not_contains":
                return compare_value not in var_value
            elif condition_type == "start_with":
                return var_value.startswith(compare_value)
            elif condition_type == "end_with":
                return var_value.endswith(compare_value)
            elif condition_type == "is":
                return var_value == compare_value
            elif condition_type == "is_not":
                return var_value != compare_value
            elif condition_type == "is_empty":
                return not var_value
            elif condition_type == "is_not_empty":
                return bool(var_value)

        # 数字类型条件
        elif var_type in ["int", "float"]:
            if condition_type == "==":
                return var_value == compare_value
            elif condition_type == "!=":
                return var_value != compare_value
            elif condition_type == ">":
                return var_value > compare_value
            elif condition_type == "<":
                return var_value < compare_value
            elif condition_type == ">=":
                return var_value >= compare_value
            elif condition_type == "<=":
                return var_value <= compare_value
            elif condition_type == "is_empty":
                return var_value == 0
            elif condition_type == "is_not_empty":
                return var_value != 0

        # 布尔类型条件
        elif var_type == "boolean":
            if condition_type == "is":
                return var_value == compare_value
            elif condition_type == "is_not":
                return var_value != compare_value
            elif condition_type == "is_empty":
                return not var_value
            elif condition_type == "is_not_empty":
                return bool(var_value)

        return False

    def _evaluate_condition_set(self, conditions: list[ConditionConfig], variables: dict) -> bool:
        """评估一组条件"""
        if not conditions:
            return False

        operator = conditions[0].operator if conditions else "and"

        if operator == "and":
            return all(self._evaluate_condition(cond, variables) for cond in conditions)
        else:  # "or"
            return any(self._evaluate_condition(cond, variables) for cond in conditions)

    def invoke(self, state: WorkflowState, config: Optional[RunnableConfig] = None) -> str:
        """执行条件分支节点，返回应该执行的分支标识"""
        inputs_dict = extract_variables_from_state(self.node_data.inputs, state)

        if_classes = self.node_data.get_if_classes()
        if self._evaluate_condition_set(if_classes, inputs_dict):
            return f"branch_{if_classes[0].source_handle_id}" if if_classes and if_classes[0].source_handle_id else f"branch_{self.node_data.else_source_handle_id}"

        elif_groups = self.node_data.get_elif_classes_groups()
        for elif_group in elif_groups:
            if elif_group and self._evaluate_condition_set(elif_group, inputs_dict):
                return f"branch_{elif_group[0].source_handle_id}"

        return f"branch_{self.node_data.else_source_handle_id}"
#!/usr/bin/env python
# pyright: reportIncompatibleVariableOverride=false, reportIncompatibleMethodOverride=false, reportReturnType=false
# -*- coding: utf-8 -*-
"""
@Time    : 2024/12/14 15:13
@Author  : Open Source Contributors
@File    : variable_aggregator_node.py
"""
import time
from typing import Optional, Dict, Any

from langchain_core.runnables import RunnableConfig

from internal.core.workflow.entities.node_entity import NodeResult, NodeStatus
from internal.core.workflow.entities.workflow_entity import WorkflowState
from internal.core.workflow.nodes import BaseNode
from internal.core.workflow.utils.helper import extract_variables_from_state
from .variable_aggregator_entity import VariableAggregatorNodeData


class VariableAggregatorNode(BaseNode):
    """变量聚合器节点，将多路分支的变量聚合为一个变量"""
    node_data: VariableAggregatorNodeData

    @staticmethod
    def _has_usable_value(value: Any) -> bool:
        """Keep valid falsy business values while skipping empty fallbacks.

        ``0`` and ``False`` can be meaningful workflow values, whereas an
        omitted optional string, an empty object, or an empty list should allow
        the next configured source to provide the fallback.
        """
        return value not in (None, "", "[]", [], {})

    def invoke(self, state: WorkflowState, config: Optional[RunnableConfig] = None) -> WorkflowState:
        """变量聚合节点执行函数，聚合多个来源的变量"""
        # 1.记录开始时间
        start_at = time.perf_counter()

        # 2.提取节点中的输入数据
        inputs_dict = extract_variables_from_state(self.node_data.inputs, state)

        # 3.处理输出数据
        outputs: Dict[str, Any] = {}

        if self.node_data.enable_grouping:
            # 3.1 启用分组时，分组处理每组聚合
            for group in self.node_data.groups:
                # 提取该分组的输入变量
                group_inputs = extract_variables_from_state(group.inputs, state)
                # 获取该分组的第一个有效输入值作为输出
                group_output_value = None
                for value in group_inputs.values():
                    if self._has_usable_value(value):
                        group_output_value = value
                        break
                # 添加到输出字典中
                if group_output_value is not None:
                    outputs[group.output.name] = group_output_value
        else:
            # 3.2 未启用分组时，直接使用第一个非空输入值
            output_value = None
            for value in inputs_dict.values():
                if self._has_usable_value(value):
                    output_value = value
                    break

            # 将结果添加到输出中
            if output_value is not None:
                outputs["output"] = output_value

        # 4.构建响应状态并返回
        return {
            "node_results": [
                NodeResult(
                    node_data=self.node_data,
                    status=NodeStatus.SUCCEEDED,
                    inputs=inputs_dict,
                    outputs=outputs,
                    latency=(time.perf_counter() - start_at),
                )
            ]
        }

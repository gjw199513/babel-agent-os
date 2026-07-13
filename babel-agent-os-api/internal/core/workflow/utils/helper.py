#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/12/18 21:40
@Author  : Open Source Contributors
@File    : helper.py
"""
from typing import Any

from internal.core.workflow.entities.variable_entity import (
    VariableEntity,
    VariableValueType,
    VARIABLE_TYPE_MAP,
    VARIABLE_TYPE_DEFAULT_VALUE_MAP,
)
from internal.core.workflow.entities.workflow_entity import WorkflowState


def extract_variables_from_state(variables: list[VariableEntity], state: WorkflowState) -> dict[str, Any]:
    """从状态中提取变量映射值信息"""
    # 1.构建变量字典信息
    variables_dict = {}

    # 2.循环遍历输入变量实体
    for variable in variables:
        # 循环体/迭代体没有可见的开始节点。运行时上下文直接由容器注入到
        # 子图的 ``inputs``，通过变量 meta 显式声明读取哪个上下文值。
        # 这样画布边界就是入口/出口，不会再生成两颗占位节点。
        runtime_context = variable.meta.get("runtime_context") if variable.meta else None
        if runtime_context:
            variables_dict[variable.name] = state.get("inputs", {}).get(
                runtime_context,
                VARIABLE_TYPE_DEFAULT_VALUE_MAP.get(variable.type),
            )
            continue

        # 3.获取数据变量类型
        variable_type_cls = VARIABLE_TYPE_MAP.get(variable.type)
        if variable_type_cls is None:
            variable_type_cls = type(VARIABLE_TYPE_DEFAULT_VALUE_MAP.get(variable.type, ""))

        # 4.判断数据是引用还是直接输入
        if variable.value.type != VariableValueType.REF:
            try:
                # 安全地转换内容
                if variable.value.content is None:
                    # 如果内容为空，使用默认值
                    variables_dict[variable.name] = VARIABLE_TYPE_DEFAULT_VALUE_MAP.get(variable.type)
                else:
                    # 尝试转换为目标类型
                    variables_dict[variable.name] = variable_type_cls(variable.value.content)
            except Exception as e:
                # 转换失败时使用适当的默认值
                import logging
                logger = logging.getLogger(__name__)
                logger.warning(f"转换变量 {variable.name} 失败，使用默认值。错误: {e}")
                variables_dict[variable.name] = VARIABLE_TYPE_DEFAULT_VALUE_MAP.get(variable.type)
        else:
            ref_content = variable.value.content
            if not isinstance(ref_content, VariableEntity.Value.Content):
                variables_dict[variable.name] = VARIABLE_TYPE_DEFAULT_VALUE_MAP.get(variable.type)
                continue

            # 5.引用or生成数据类型，遍历节点获取数据
            for node_result in state.get("node_results", []):
                if node_result.node_data.id == ref_content.ref_node_id:
                    try:
                        # 6.提取数据并完成数据强制转换
                        ref_value = node_result.outputs.get(
                            ref_content.ref_var_name,
                            VARIABLE_TYPE_DEFAULT_VALUE_MAP.get(variable.type)
                        )
                        # 确保引用值可以安全转换
                        if ref_value is not None:
                            try:
                                variables_dict[variable.name] = variable_type_cls(ref_value)
                            except Exception as e:
                                # 处理转换错误
                                import logging
                                logger = logging.getLogger(__name__)
                                logger.warning(f"转换引用变量 {variable.name} 失败，使用原始值。错误: {e}")
                                # 对于列表类型，确保结果是列表
                                if variable.type.startswith('list'):
                                    if not isinstance(ref_value, list):
                                        ref_value = [ref_value]
                                variables_dict[variable.name] = ref_value
                        else:
                            variables_dict[variable.name] = VARIABLE_TYPE_DEFAULT_VALUE_MAP.get(variable.type)
                    except Exception as e:
                        import logging
                        logger = logging.getLogger(__name__)
                        logger.warning(f"提取引用变量 {variable.name} 失败，使用默认值。错误: {e}")
                        variables_dict[variable.name] = VARIABLE_TYPE_DEFAULT_VALUE_MAP.get(variable.type)
    return variables_dict

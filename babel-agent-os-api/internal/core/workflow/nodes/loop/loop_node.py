#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/7/31 11:02
@Author  : AI Assistant
@File    : loop_node.py
@Update  : 2024/8/1 实现循环节点子工作流执行功能，解决了循环节点无法执行子工作流的问题
"""
import json
import logging
import re
import time
from typing import Optional, Any, List, Dict

from pydantic import PrivateAttr
from langchain_core.runnables import RunnableConfig

from internal.core.workflow.entities.node_entity import NodeResult, NodeStatus, BaseNodeData
from internal.core.workflow.entities.workflow_entity import WorkflowState, WorkflowConfig
from internal.core.workflow.nodes import BaseNode
from internal.core.workflow.utils.helper import extract_variables_from_state
from .loop_entity import LoopNodeData, ConditionOperator

logger = logging.getLogger(__name__)

# 导入数据库模型
from internal.model.workflow import Workflow as WorkflowModel
from internal.entity.workflow_entity import WorkflowStatus


class LoopNode(BaseNode):
    """循环节点"""
    node_data: LoopNodeData
    variable_pool: Dict[str, Any] = {}  # 添加类变量，不作为Pydantic字段
    # 使用PrivateAttr定义不参与验证的私有属性
    _workflow: Any = PrivateAttr(None)

    def __init__(self, node_data: Optional[LoopNodeData] = None, variable_pool: Optional[Dict[str, Any]] = None,
                 **kwargs):
        """初始化循环节点

        Args:
            node_data: 节点数据
            variable_pool: 变量池，用于变量解析
            **kwargs: 其他参数
        """
        super().__init__(node_data=node_data, **kwargs)
        # 将变量池保存为对象属性，但不通过Pydantic字段机制
        object.__setattr__(self, "variable_pool", variable_pool or {})
        # 尝试立即加载子工作流
        try:
            self._load_subworkflow()
        except Exception as e:
            logger.warning(f"循环节点 {self.node_data.id} 初始化时加载子工作流失败: {e}")

    def invoke(self, state: WorkflowState, config: Optional[RunnableConfig] = None) -> WorkflowState:
        """循环节点调用函数"""
        start_at = time.perf_counter()
        node_id = self.node_data.id

        # 每次调用前重新加载子工作流，确保获取最新版本
        try:
            self._load_subworkflow()
        except Exception as e:
            logger.error(f"循环节点 {node_id} 加载子工作流失败: {e}", exc_info=True)
            return self._generate_result(
                NodeStatus.FAILED, [], start_at, inputs={},
                error=f"Failed to load subworkflow: {e}"
            )

        # 1. 提取输入列表 (从第一个输入变量的 value 中提取)
        if not self.node_data.inputs or len(self.node_data.inputs) == 0:
            logger.error(f"循环节点 {node_id} 未配置输入变量。")
            return self._generate_result(NodeStatus.FAILED, [], start_at, inputs={},
                                         error="Input variable 'iterator' not configured")

        # 提取迭代器变量名，固定为'iterator'
        iterator_variable_name = self.node_data.inputs[0].name
        # 提取迭代器变量引用路径或字面量
        iterator_variable_value = self.node_data.inputs[0].value

        try:
            # 构建一个包含单个变量的列表，以符合extract_variables_from_state的参数要求
            single_variable = [self.node_data.inputs[0]]

            try:
                # 尝试从状态中提取变量值
                input_list = extract_variables_from_state(
                    variables=single_variable,
                    state=state
                )
                # 获取结果，以变量名作为键
                input_list = input_list.get(iterator_variable_name, [])
            except TypeError as e:
                # 处理非可迭代类型的情况
                logger.warning(f"循环节点 {node_id} 输入非可迭代类型，错误: {e}")
                # 尝试直接从node_results中获取值
                for node_result in state.get('node_results', []):
                    if iterator_variable_name in node_result.outputs:
                        input_val = node_result.outputs.get(iterator_variable_name)
                        input_list = [input_val]  # 将任何类型的值包装在列表中
                        break
                else:
                    # 如果在node_results中找不到，创建一个默认的空列表
                    logger.warning(f"循环节点 {node_id} 无法从结果中提取输入，使用默认空列表")
                    input_list = []

            # 添加详细日志，记录输入列表信息

            # 处理可能的JSON字符串数据
            if isinstance(input_list, str):
                try:
                    # 检查是否是JSON字符串
                    if input_list.strip().startswith("[") and input_list.strip().endswith("]"):
                        parsed_list = json.loads(input_list)
                        if isinstance(parsed_list, list):
                            input_list = parsed_list
                except json.JSONDecodeError:
                    logger.warning(f"循环节点 {node_id} 尝试解析JSON字符串失败，将按原始值处理")

            # 处理可能是嵌套在对象中的列表
            if isinstance(input_list, dict):
                # 尝试查找outputs字段
                if "outputs" in input_list and isinstance(input_list["outputs"], list):
                    input_list = input_list["outputs"]
                # 如果有其他字段包含列表，也可以在这里添加处理逻辑

            # 如果是单个元素，将其转换为列表
            if not isinstance(input_list, list):
                input_list = [input_list]

            # 确保input_list一定是列表类型，无论源类型是什么
            try:
                iter(input_list)  # 检查是否可迭代
            except TypeError:
                logger.warning(f"循环节点 {node_id} 输入不可迭代，强制转换为列表: [{input_list}]")
                input_list = [input_list]

            # 展开嵌套列表的情况
            # 判断是否是嵌套列表 - 即列表中只有一个元素且该元素也是列表
            if len(input_list) == 1 and isinstance(input_list[0], list):
                input_list = input_list[0]

            # 检查列表中的每个元素是否是JSON字符串，如果是，尝试解析
            for i, item in enumerate(input_list):
                if isinstance(item, str):
                    try:
                        if (item.strip().startswith("{") and item.strip().endswith("}")) or \
                                (item.strip().startswith("[") and item.strip().endswith("]")):
                            parsed_item = json.loads(item)
                            input_list[i] = parsed_item
                    except json.JSONDecodeError:
                        pass  # 保持为字符串

            # 单元素列表自动扩展功能
            # 如果列表只有一个元素，根据最大循环次数和终止条件自动重复该元素，以便执行多次迭代
            if len(input_list) == 1 and self.node_data.max_loops > 1:
                # 获取单个元素
                single_item = input_list[0]
                # 自动扩展到配置的最大循环次数
                expand_times = min(self.node_data.max_loops, 10)  # 限制最大扩展数量，避免过度扩展

                # 创建扩展后的列表
                input_list = [single_item] * expand_times
        except Exception as e:
            logger.error(f"循环节点 {node_id} 提取输入列表时出错: {e}", exc_info=True)
            return self._generate_result(NodeStatus.FAILED, [], start_at, inputs={},
                                         error=f"Error extracting input list: {e}")

        # 2. 校验输入
        if not isinstance(input_list, list):
            try:
                # 再次尝试转换为列表
                input_list = list(input_list) if hasattr(input_list, '__iter__') else [input_list]
            except Exception as e:
                logger.warning(f"循环节点 {node_id} 输入无法转换为列表，跳过执行。输入: {input_list}，错误: {e}")
                # 记录输入用于调试
                inputs_record = {iterator_variable_name: input_list}
                return self._generate_result(NodeStatus.FAILED, [], start_at, inputs=inputs_record,
                                             error="Input cannot be converted to a list")

        if not input_list:
            inputs_record = {iterator_variable_name: []}
            return self._generate_result(NodeStatus.SUCCEEDED, [], start_at, inputs=inputs_record)

        # 记录实际获取的输入列表
        inputs_record = {iterator_variable_name: input_list}

        # 3. 检查子工作流是否可用
        if self._workflow is None:
            logger.error(f"循环节点 {node_id} 未能加载子工作流，请检查配置。")
            return self._generate_result(
                NodeStatus.FAILED, [], start_at, inputs=inputs_record,
                error="No subworkflow available, please check configuration"
            )

        # 4. 循环执行
        iteration_outputs = []  # 存储每次迭代的输出

        # 获取最大循环次数，确保它是有效的正整数
        max_loops = max(1, min(self.node_data.max_loops, 1000))  # 限制在1-1000之间

        for index, item in enumerate(input_list):
            # 检查是否超过最大循环次数
            if index >= max_loops:
                logger.warning(f"循环节点 {node_id} 达到最大循环次数 {max_loops}，提前终止。当前索引: {index}")
                break

            # 准备本次迭代的状态 - 移除 item/index 的直接注入，依赖循环体内部引用
            iteration_state = {
                f"{node_id}.item": item,  # 添加item到状态，使终止条件可以访问
                f"{node_id}.index": index,  # 添加index到状态，使终止条件可以访问
                # 需要传递给子流的上下文信息，可能需要通过 config 传递
                # "__loop_item__": item,
                # "__loop_index__": index
            }

            try:
                # 执行子工作流
                if self._workflow:
                    iteration_result = self._run_loop_body(
                        current_item=item,  # 明确传递 item
                        current_index=index,  # 明确传递 index
                        initial_iteration_state=iteration_state,
                        full_state=state,  # 传递完整状态以供循环体内部引用
                        config=config
                    )
                    iteration_outputs.append(iteration_result)

                    # 将本次子工作流的结果添加到迭代状态中
                    try:
                        # 尝试解析结果为JSON对象
                        if isinstance(iteration_result, str):
                            parsed_result = json.loads(iteration_result)
                            if isinstance(parsed_result, dict):
                                # 将结果对象中的每个属性都添加到迭代状态中，方便终止条件使用
                                for key, value in parsed_result.items():
                                    iteration_state[f"{node_id}.result.{key}"] = value
                        elif isinstance(iteration_result, dict):
                            # 直接添加字典属性
                            for key, value in iteration_result.items():
                                iteration_state[f"{node_id}.result.{key}"] = value
                    except Exception as e:
                        logger.warning(f"循环节点 {node_id} 解析迭代结果失败: {e}, 结果类型: {type(iteration_result)}")
                        logger.error(
                            f"循环节点 {node_id} 迭代结果内容: {iteration_result[:200] if isinstance(iteration_result, str) else str(iteration_result)[:200]}")

                    # 记录迭代状态中的所有result字段
                    result_keys = [k for k in iteration_state.keys() if k.startswith(f"{node_id}.result.")]
                    for key in result_keys:
                        value = iteration_state[key]

                else:
                    # 子工作流不可用，直接用 item 作为模拟输出
                    iteration_outputs.append(item)
                    logger.warning(f"循环节点 {node_id} 未执行循环体 (子工作流不可用)")

                # 检查终止条件（结果执行后检查）
                termination_result = self._check_termination(iteration_state)
                if termination_result:
                    logger.info(f"循环节点 {node_id} 在第 {index + 1} 次迭代结果满足终止条件，停止循环")
                    break

            except Exception as e:
                logger.error(f"循环节点 {node_id} 第 {index + 1} 次迭代失败: {e}", exc_info=True)
                # TODO: 考虑错误处理策略（失败整个节点 vs 跳过当前迭代）
                # 暂时失败整个节点
                return self._generate_result(NodeStatus.FAILED, iteration_outputs, start_at, inputs=inputs_record,
                                             error=f"Iteration {index} failed: {e}")

        # 使用 iteration_outputs 作为最终结果
        return self._generate_result(NodeStatus.SUCCEEDED, iteration_outputs, start_at, inputs=inputs_record)

    def _check_termination(self, iteration_state: Dict[str, Any]) -> bool:
        """检查当前迭代是否满足任何终止条件"""
        node_id = self.node_data.id

        if not self.node_data.termination_conditions:
            return False

        # 记录当前迭代状态中的变量
        result_keys = [k for k in iteration_state.keys() if k.startswith(f"{node_id}.result.")]

        # 记录所有终止条件和组合模式
        operator_mode = self.node_data.termination_operator_mode

        # 用于存储所有条件的满足状态
        condition_results = []

        for i, condition in enumerate(self.node_data.termination_conditions):
            # 构建状态中的变量名，支持result.前缀的变量选择器
            var_selector = condition.variable_selector

            # 对于result.开头的变量，特殊处理
            if var_selector.startswith('result.'):
                # 从 result. 后面提取真正的字段名
                field_name = var_selector[7:]  # 截取'result.'之后的部分
                result_key = f"{node_id}.result.{field_name}"

                # 如果状态中存在这个result变量，直接用状态中的值
                if result_key in iteration_state:
                    var_name_in_state = result_key
                else:
                    # 查找所有result开头的键
                    result_keys = [k for k in iteration_state.keys() if k.startswith(f"{node_id}.result.")]

                    # 找不到该字段，条件检查失败
                    if not result_keys:
                        logger.warning(f"循环节点 {node_id} 终止条件检查：无法找到任何结果字段")
                        condition_results.append(False)
                        continue

                    var_name_in_state = result_key  # 使用默认构造的键
                    logger.warning(f"循环节点 {node_id} 未找到精确匹配的字段 {result_key}，将使用默认键")
            else:
                # 对于非result前缀的变量，使用原有逻辑
                var_name_in_state = f"{node_id}.{var_selector}"

            if var_name_in_state not in iteration_state:
                logger.warning(
                    f"循环节点 {node_id} 终止条件检查：变量 {var_name_in_state} 不在当前迭代状态中。可用的变量: {list(iteration_state.keys())}")
                condition_results.append(False)
                continue  # 变量不存在，跳过这个条件

            # 获取当前值和比较值
            current_value = iteration_state[var_name_in_state]
            compare_value_str = condition.value
            operator = condition.operator

            # 将 current_value 转为字符串进行比较（除了数值比较）
            current_value_str = str(current_value)

            satisfied = False
            try:
                if operator == ConditionOperator.CONTAINS:
                    satisfied = compare_value_str in current_value_str
                elif operator == ConditionOperator.NOT_CONTAINS:
                    satisfied = compare_value_str not in current_value_str
                elif operator == ConditionOperator.START_WITH:
                    satisfied = current_value_str.startswith(compare_value_str)
                elif operator == ConditionOperator.END_WITH:
                    satisfied = current_value_str.endswith(compare_value_str)
                elif operator == ConditionOperator.IS:
                    satisfied = current_value_str == compare_value_str
                elif operator == ConditionOperator.IS_NOT:
                    satisfied = current_value_str != compare_value_str
                elif operator == ConditionOperator.IS_EMPTY:
                    satisfied = not current_value_str
                elif operator == ConditionOperator.IS_NOT_EMPTY:
                    satisfied = bool(current_value_str)
                # 数值比较，需要尝试转换类型
                elif operator in [ConditionOperator.EQUAL, ConditionOperator.NOT_EQUAL,
                                  ConditionOperator.GREATER_THAN, ConditionOperator.LESS_THAN,
                                  ConditionOperator.GREATER_THAN_OR_EQUAL, ConditionOperator.LESS_THAN_OR_EQUAL]:
                    try:
                        # 尝试将两边都转为数值（优先 float，然后 int）
                        current_num = float(current_value) if isinstance(current_value, (int, float)) or str(
                            current_value).replace('.', '', 1).isdigit() else int(current_value)
                        compare_num = float(compare_value_str) if compare_value_str.replace('.', '',
                                                                                            1).isdigit() else int(
                            compare_value_str)

                        if operator == ConditionOperator.EQUAL:
                            satisfied = current_num == compare_num
                        elif operator == ConditionOperator.NOT_EQUAL:
                            satisfied = current_num != compare_num
                        elif operator == ConditionOperator.GREATER_THAN:
                            satisfied = current_num > compare_num
                        elif operator == ConditionOperator.LESS_THAN:
                            satisfied = current_num < compare_num
                        elif operator == ConditionOperator.GREATER_THAN_OR_EQUAL:
                            satisfied = current_num >= compare_num
                        elif operator == ConditionOperator.LESS_THAN_OR_EQUAL:
                            satisfied = current_num <= compare_num
                    except ValueError:
                        logger.warning(
                            f"循环节点 {node_id} 数值比较失败，无法将 '{current_value}' 或 '{compare_value_str}' 转为数值。")
                        satisfied = False  # 类型不匹配，条件不满足

                # 记录条件结果
                condition_results.append(satisfied)

            except Exception as e:
                logger.error(f"循环节点 {node_id} 评估终止条件时出错: {condition} on state {iteration_state} - {e}",
                             exc_info=True)
                # 出错时条件视为不满足
                condition_results.append(False)

        # 根据组合模式计算最终结果
        if not condition_results:
            return False  # 没有有效条件

        if operator_mode == "and":
            # AND模式：所有条件都必须满足
            result = all(condition_results)
            return result
        else:
            # OR模式（默认）：任一条件满足即可
            result = any(condition_results)
            return result

    def _load_subworkflow(self) -> None:
        """加载子工作流"""
        try:
            # 验证是否有配置工作流ID
            if not self.node_data.workflow_ids or len(self.node_data.workflow_ids) != 1:
                logger.warning(f"循环节点 {self.node_data.id} 未配置子工作流ID或配置了多个ID")
                self._workflow = None
                return

            # 导入依赖注入及相关服务
            from app.http.module import injector
            from pkg.sqlalchemy import SQLAlchemy

            db = injector.get(SQLAlchemy)
            workflow_id = self.node_data.workflow_ids[0]
            workflow_record = db.session.query(WorkflowModel).get(workflow_id)

            # 判断工作流是否存在并且已发布
            if not workflow_record or workflow_record.status != WorkflowStatus.PUBLISHED:
                logger.error(f"循环节点 {self.node_data.id} 子工作流不存在或未发布: {workflow_id}")
                self._workflow = None
                return

            # 构建子工作流对象
            from internal.core.workflow import Workflow as WorkflowTool

            # 创建符合规则的工作流名称（使用字母+数字+下划线，以字母开头）
            workflow_name = f"loop_subflow_{re.sub(r'[^a-zA-Z0-9_]', '_', str(self.node_data.id))}"
            # 确保以字母开头
            if not workflow_name[0].isalpha():
                workflow_name = "l_" + workflow_name

            self._workflow = WorkflowTool(
                workflow_config=WorkflowConfig(
                    account_id=workflow_record.account_id,
                    name=workflow_name,
                    description=f"Loop subworkflow for {self.node_data.id}",
                    nodes=workflow_record.graph.get("nodes", []),
                    edges=workflow_record.graph.get("edges", [])
                ),
            )
        except Exception as e:
            logger.error(f"循环节点 {self.node_data.id} 加载子工作流失败: {e}", exc_info=True)
            self._workflow = None

    def _run_loop_body(self, current_item: Any, current_index: int,
                       initial_iteration_state: Dict[str, Any],
                       full_state: WorkflowState, config: Optional[RunnableConfig] = None) -> Any:
        """
        执行循环体子工作流

        Args:
            current_item: 当前迭代的元素
            current_index: 当前迭代的索引
            initial_iteration_state: 初始迭代状态
            full_state: 完整工作流状态
            config: 可选的运行配置

        Returns:
            子工作流的执行结果
        """
        node_id = self.node_data.id
        if not self._workflow:
            logger.warning(f"循环节点 {node_id} 缺少子工作流，无法执行循环体")
            return {"error": "No subworkflow available"}

        try:
            # 检查子工作流的输入参数
            if not self._workflow.args or len(self._workflow.args) != 1:
                logger.error(f"循环节点 {node_id} 子工作流参数必须唯一")
                return {"error": "Subworkflow must have exactly one input parameter"}

            # 获取子工作流的输入参数名称
            param_key = list(self._workflow.args.keys())[0]

            # 记录当前迭代项类型

            # 如果current_item是字符串且看起来像JSON，尝试解析
            if isinstance(current_item, str):
                original_item = current_item
                try:
                    if (current_item.strip().startswith("{") and current_item.strip().endswith("}")) or \
                            (current_item.strip().startswith("[") and current_item.strip().endswith("]")):
                        parsed_item = json.loads(current_item)
                        current_item = parsed_item
                except json.JSONDecodeError:
                    logger.info(f"循环节点 {node_id} 迭代项不是有效的JSON字符串，保持原始值")

            # 子工作流输入的特殊处理
            processed_item = current_item
            # 如果是字典类型，检查是否包含特定字段
            if isinstance(current_item, dict):
                # 查找outputs或其他常见字段
                for key in ['outputs', 'output', 'result', 'value']:
                    if key in current_item and current_item[key] is not None:
                        processed_item = current_item[key]
                        break

            # 构建子工作流输入
            subworkflow_input = {
                param_key: processed_item,
                '__loop_index__': current_index,  # 额外传递索引，供子工作流使用
            }

            # 在执行前记录当前状态，用于调试
            if logger.isEnabledFor(logging.DEBUG):
                workflow_args = getattr(self._workflow, 'args', {})

            # 记录子工作流开始执行时间，用于性能分析
            subworkflow_start = time.perf_counter()
            iteration_result = self._workflow.invoke(subworkflow_input)
            subworkflow_duration = time.perf_counter() - subworkflow_start

            # 将结果JSON序列化以确保一致性，与迭代节点保持一致
            if not isinstance(iteration_result, str):
                result_json = json.dumps(iteration_result, ensure_ascii=False)
            else:
                # 如果已经是字符串，可能已经是JSON格式，保持原样
                result_json = iteration_result

            return result_json
        except Exception as e:
            logger.error(f"循环节点 {node_id} 执行子工作流时出错: {e}", exc_info=True)
            return {"error": str(e)}

    def _generate_result(self, status: NodeStatus, final_outputs: List[Any], start_at: float, inputs: Dict[str, Any],
                         error: Optional[str] = None) -> WorkflowState:
        """生成节点执行结果"""
        end_at = time.perf_counter()
        # 输出字典现在只包含 'outputs'
        output_dict = {"outputs": final_outputs}  # 使用聚合后的列表
        if error:
            output_dict["__error__"] = error

        # 创建 NodeResult 实例
        node_result = NodeResult(
            # node_data 需要从当前实例获取
            node_data=self.node_data,
            status=status,
            inputs=inputs,
            outputs=output_dict,
            latency=end_at - start_at,
            error=error or ""  # 确保error为空字符串而不是None
        )

        # 更新 state 中的节点结果
        # 注意：这里的状态更新方式可能需要根据 LangGraph 或其他引擎调整
        # 假设 state 是一个 TypedDict，不能直接赋值不存在的 key
        # 通常是通过返回一个字典来更新 state
        new_state_update = {"node_results": [node_result]}
        # 将本次循环的聚合结果放入 state，供后续节点使用
        # Key 使用 f"{self.node_data.id}.outputs" 以明确来源
        new_state_update[f"{self.node_data.id}.outputs"] = final_outputs  # 使用聚合结果
        if error:
            new_state_update["__error__"] = error

            # 返回更新后的状态字典 (LangGraph 会自动合并)
        return new_state_update

    @classmethod
    def node_type(cls) -> str:
        return "loop"

    @classmethod
    def data_cls(cls) -> type[BaseNodeData]:
        return LoopNodeData

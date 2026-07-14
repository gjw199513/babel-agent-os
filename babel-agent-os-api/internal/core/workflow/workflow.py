#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/12/14 10:47
@Author  : Open Source Contributors
@File    : workflow.py
"""
import logging
import time
from typing import Any, Optional, Iterator
from uuid import UUID

from flask import current_app
from pydantic import PrivateAttr, BaseModel, Field, create_model
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import BaseTool
from langgraph.graph import StateGraph
from langgraph.graph.state import CompiledStateGraph

from internal.exception import FailException, ValidateErrorException
from .entities.edge_entity import BaseEdgeData
from .entities.node_entity import BaseNodeData, NodeResult, NodeStatus, NodeType
from .entities.variable_entity import VARIABLE_TYPE_MAP
from .entities.workflow_entity import WorkflowConfig, WorkflowState
from .nodes import (
    StartNode,
    LLMNode,
    TemplateTransformNode,
    DatasetRetrievalNode,
    CodeNode,
    ToolNode,
    HttpRequestNode,
    QuestionClassifierNode,
    QuestionClassifierNodeData,
    ParameterExtractorNode,
    VariableAssignerNode,
    IfElseNode,
    IfElseNodeData,
    IterationNode,
    IterationContainerNode,
    IterationStartNode,
    IterationEndNode,
    EndNode,
    LoopNode,
    LoopContainerNode,
    LoopStartNode,
    LoopEndNode,
    HumanInLoopNode,
    DocumentExtractorNode,
    VariableAggregatorNode,
    FieldExtractorNode,
    ImageComposerNode,
)

# 节点类映射
NodeClasses = {
    NodeType.START: StartNode,
    NodeType.END: EndNode,
    NodeType.LLM: LLMNode,
    NodeType.TEMPLATE_TRANSFORM: TemplateTransformNode,
    NodeType.DATASET_RETRIEVAL: DatasetRetrievalNode,
    NodeType.CODE: CodeNode,
    NodeType.TOOL: ToolNode,
    NodeType.HTTP_REQUEST: HttpRequestNode,
    NodeType.QUESTION_CLASSIFIER: QuestionClassifierNode,
    NodeType.PARAMETER_EXTRACTOR: ParameterExtractorNode,
    NodeType.VARIABLE_ASSIGNER: VariableAssignerNode,
    NodeType.IFELSE: IfElseNode,
    NodeType.ITERATION: IterationNode,
    NodeType.ITERATION_CONTAINER: IterationContainerNode,
    NodeType.ITERATION_START: IterationStartNode,
    NodeType.ITERATION_END: IterationEndNode,
    NodeType.LOOP: LoopNode,
    NodeType.LOOP_CONTAINER: LoopContainerNode,
    NodeType.LOOP_START: LoopStartNode,
    NodeType.LOOP_END: LoopEndNode,
    NodeType.HUMAN_IN_LOOP: HumanInLoopNode,
    NodeType.VARIABLE_AGGREGATOR: VariableAggregatorNode,
    NodeType.DOCUMENT_EXTRACTOR: DocumentExtractorNode,
    NodeType.FIELD_EXTRACTOR: FieldExtractorNode,
    NodeType.IMAGE_COMPOSER: ImageComposerNode,
}


class Workflow(BaseTool):
    """工作流LangChain工具类"""
    _workflow_config: Any = PrivateAttr(default=None)
    _workflow: Any = PrivateAttr(default=None)
    _node_scope: Optional[set[UUID]] = PrivateAttr(default=None)

    def __init__(self, workflow_config: WorkflowConfig, **kwargs: Any):
        """构造函数，完成工作流函数的初始化"""
        # 导入必要的模块
        import logging
        logger = logging.getLogger(__name__)

        logger.info(f"初始化工作流: {workflow_config.name}")

        # 1.调用父类构造函数完成基础数据初始化
        super().__init__(
            name=workflow_config.name,
            description=workflow_config.description,
            args_schema=self._build_args_schema(workflow_config),
            **kwargs
        )

        # 2.完善工作流配置与工作流图结构程序的初始化
        self._workflow_config = workflow_config
        self._workflow = self._build_workflow()

        logger.info(f"工作流 {workflow_config.name} 初始化完成，含有 {len(workflow_config.nodes)} 个节点")

    @classmethod
    def _build_args_schema(cls, workflow_config: WorkflowConfig) -> type[BaseModel]:
        """构建输入参数结构体"""
        # 1.提取开始节点的输入参数信息
        fields = {}
        inputs = next(
            (getattr(node, "inputs", []) for node in workflow_config.nodes if node.node_type == NodeType.START),
            []
        )

        # 2.循环遍历所有输入信息并创建字段映射
        for input in inputs:
            field_name = input.name
            field_type = VARIABLE_TYPE_MAP.get(input.type, str)
            field_required = input.required
            field_description = input.description
            field_default = ... if field_required else None

            fields[field_name] = (
                field_type if field_required else Optional[field_type],
                Field(default=field_default, description=field_description),
            )

        # 3.调用create_model创建一个BaseModel类，并使用上述分析好的字段
        return create_model("DynamicModel", **fields)

    @staticmethod
    def _wrap_runtime_node(node_data: BaseNodeData, runnable: Any):
        """包装真实执行节点，让节点异常也能以调试结果形式输出到前端。"""

        def invoke_node(state: WorkflowState, config: Optional[RunnableConfig] = None) -> dict[str, Any]:
            start_at = time.perf_counter()
            try:
                return runnable.invoke(state, config=config)
            except Exception as error:
                log_context = {"node_id": node_data.id, "error": error}
                if isinstance(error, (FailException, ValidateErrorException)):
                    logging.warning("工作流节点运行失败, node_id=%(node_id)s, error=%(error)s", log_context)
                else:
                    logging.exception("工作流节点运行失败, node_id=%(node_id)s, error=%(error)s", log_context)
                message = getattr(error, "message", None) or str(error) or "节点运行失败"
                return {
                    "node_results": [
                        NodeResult(
                            node_data=node_data,
                            status=NodeStatus.FAILED,
                            inputs=state.get("inputs", {}),
                            outputs={},
                            latency=(time.perf_counter() - start_at),
                            error=message,
                        )
                    ]
                }

        return invoke_node

    def _build_workflow(self) -> CompiledStateGraph:
        """构建编译后的工作流图程序"""
        # 1.创建graph图程序结构
        graph = StateGraph(WorkflowState)

        # 2.提取nodes和edges信息
        if self._node_scope is None:
            nodes = [node for node in self._workflow_config.nodes if node.parent_id is None]
            edges = [
                edge for edge in self._workflow_config.edges
                if edge.source in {node.id for node in nodes} and edge.target in {node.id for node in nodes}
            ]
        else:
            nodes = [node for node in self._workflow_config.nodes if node.id in self._node_scope]
            edges = [
                edge for edge in self._workflow_config.edges
                if edge.source in self._node_scope and edge.target in self._node_scope
            ]

        # 3.循环遍历nodes节点信息添加节点
        for node in nodes:
            node_flag = f"{node.node_type.value}_{node.id}"
            if node.node_type in {NodeType.START, NodeType.LOOP_START, NodeType.ITERATION_START}:
                graph.add_node(
                    node_flag,
                    self._wrap_runtime_node(node, NodeClasses[node.node_type](node_data=node)),
                )
            elif node.node_type == NodeType.LLM:
                graph.add_node(
                    node_flag,
                    self._wrap_runtime_node(node, NodeClasses[NodeType.LLM](node_data=node)),
                )
            elif node.node_type == NodeType.TEMPLATE_TRANSFORM:
                graph.add_node(
                    node_flag,
                    self._wrap_runtime_node(node, NodeClasses[NodeType.TEMPLATE_TRANSFORM](node_data=node)),
                )
            elif node.node_type == NodeType.DATASET_RETRIEVAL:
                graph.add_node(
                    node_flag,
                    self._wrap_runtime_node(
                        node,
                        NodeClasses[NodeType.DATASET_RETRIEVAL](
                            flask_app=getattr(current_app, "_get_current_object", lambda: current_app)(),
                            account_id=self._workflow_config.account_id,
                            node_data=node,
                        ),
                    ),
                )
            elif node.node_type == NodeType.CODE:
                graph.add_node(
                    node_flag,
                    self._wrap_runtime_node(
                        node,
                        NodeClasses[NodeType.CODE](node_data=node, account_id=self._workflow_config.account_id),
                    ),
                )
            elif node.node_type == NodeType.TOOL:
                graph.add_node(
                    node_flag,
                    self._wrap_runtime_node(
                        node,
                        NodeClasses[NodeType.TOOL](
                            node_data=node,
                            account_id=self._workflow_config.account_id,
                        ),
                    ),
                )
            elif node.node_type == NodeType.HTTP_REQUEST:
                graph.add_node(
                    node_flag,
                    self._wrap_runtime_node(node, NodeClasses[NodeType.HTTP_REQUEST](node_data=node)),
                )
            elif node.node_type in {NodeType.END, NodeType.LOOP_END, NodeType.ITERATION_END}:
                graph.add_node(
                    node_flag,
                    self._wrap_runtime_node(node, NodeClasses[node.node_type](node_data=node)),
                )
            elif node.node_type == NodeType.QUESTION_CLASSIFIER:
                # 4.问题分类节点为条件边对应的节点，可以添加一个虚拟起始节点并返回空字典什么都不处理，让条件边可以快速找到起点
                graph.add_node(
                    node_flag,
                    lambda state: {"node_results": []}
                )

                # 4.1[补充更新] 同步获取意图识别节点的数据，添加虚拟终止节点(每个分类一个节点)并返回空字典什么都不处理，让意图节点实现并行运行
                assert isinstance(node, QuestionClassifierNodeData)
                for item in node.classes:
                    graph.add_node(
                        f"qc_source_handle_{str(item.source_handle_id)}",
                        lambda state: {"node_results": []}
                    )

                # 4.2[补充更新] 将虚拟起点和终点使用条件边进行拼接
                graph.add_conditional_edges(
                    node_flag,
                    NodeClasses[NodeType.QUESTION_CLASSIFIER](node_data=node)
                )
            elif node.node_type == NodeType.PARAMETER_EXTRACTOR:
                graph.add_node(
                    node_flag,
                    self._wrap_runtime_node(
                        node,
                        NodeClasses[NodeType.PARAMETER_EXTRACTOR](node_data=node),
                    ),
                )
            elif node.node_type == NodeType.VARIABLE_ASSIGNER:
                graph.add_node(
                    node_flag,
                    self._wrap_runtime_node(
                        node,
                        NodeClasses[NodeType.VARIABLE_ASSIGNER](node_data=node),
                    ),
                )
            # 5.条件分支节点为条件边对应的节点，可以添加一个虚拟起始节点并返回空字典什么都不处理，让条件边可以快速找到起点
            elif node.node_type == NodeType.IFELSE:
                graph.add_node(
                    node_flag,
                    lambda state: {"node_results": []}
                )

                # 5.1 添加虚拟终止节点(IF/ELIF/ELSE分支节点)，使用 handle_id 命名
                assert isinstance(node, IfElseNodeData)

                # IF分支节点
                if_conditions = node.get_if_classes()
                if if_conditions:
                    if_handle_id = if_conditions[0].source_handle_id  # Use first IF condition's handle
                    graph.add_node(
                        f"branch_{str(if_handle_id)}",
                        lambda state: {"node_results": []}
                    )

                # ELIF分支节点(如果有)
                elif_groups = node.get_elif_classes_groups()
                for group in elif_groups:
                    if group:
                        elif_handle_id = group[0].source_handle_id  # Use first condition's handle in group
                        graph.add_node(
                            f"branch_{str(elif_handle_id)}",
                            lambda state: {"node_results": []}
                        )

                # ELSE分支节点
                if node.else_source_handle_id:
                    graph.add_node(
                        f"branch_{str(node.else_source_handle_id)}",
                        lambda state: {"node_results": []}
                    )

                # 5.2 将虚拟起点和终点使用条件边进行拼接
                # Note: IfElseNode.__call__ needs to return the correct "branch_{handle_id}" string
                graph.add_conditional_edges(
                    node_flag,
                    NodeClasses[NodeType.IFELSE](node_data=node)
                )
            elif node.node_type == NodeType.ITERATION:
                graph.add_node(
                    node_flag,
                    self._wrap_runtime_node(node, NodeClasses[NodeType.ITERATION](node_data=node))
                )
            # 6. [新增] 添加循环节点到图中
            elif node.node_type == NodeType.LOOP:
                graph.add_node(
                    node_flag,
                    self._wrap_runtime_node(node, NodeClasses[NodeType.LOOP](node_data=node))
                    # 注意：LoopNode 的具体实现（特别是循环体执行）可能需要额外处理，
                    #       例如定义条件边或特殊的图结构来表示循环体。
                    #       当前只是简单添加节点，具体行为依赖 LoopNode._invoke 实现。
                )
            elif node.node_type == NodeType.LOOP_CONTAINER:
                loop_node = NodeClasses[NodeType.LOOP_CONTAINER](node_data=node)
                body_node_ids = {
                    body_node.id for body_node in self._workflow_config.nodes
                    if body_node.parent_id == node.id
                }
                if body_node_ids:
                    body_workflow, body_output_node_id = self._build_loop_body_workflow(body_node_ids)
                    loop_node.bind_body_workflow(body_workflow, body_output_node_id)
                graph.add_node(
                    node_flag,
                    self._wrap_runtime_node(node, loop_node),
                )
            elif node.node_type == NodeType.ITERATION_CONTAINER:
                iteration_node = NodeClasses[NodeType.ITERATION_CONTAINER](node_data=node)
                body_node_ids = {
                    body_node.id for body_node in self._workflow_config.nodes
                    if body_node.parent_id == node.id
                }
                if body_node_ids:
                    body_workflow, body_output_node_id = self._build_loop_body_workflow(body_node_ids)
                    iteration_node.bind_body_workflow(body_workflow, body_output_node_id)
                graph.add_node(
                    node_flag,
                    self._wrap_runtime_node(node, iteration_node),
                )
            elif node.node_type == NodeType.HUMAN_IN_LOOP:
                graph.add_node(
                    node_flag,
                    self._wrap_runtime_node(node, NodeClasses[NodeType.HUMAN_IN_LOOP](node_data=node)),
                )
            elif node.node_type == NodeType.VARIABLE_AGGREGATOR:
                graph.add_node(
                    node_flag,
                    self._wrap_runtime_node(node, NodeClasses[NodeType.VARIABLE_AGGREGATOR](node_data=node)),
                )
            elif node.node_type == NodeType.DOCUMENT_EXTRACTOR:
                graph.add_node(
                    node_flag,
                    self._wrap_runtime_node(node, NodeClasses[NodeType.DOCUMENT_EXTRACTOR](node_data=node)),
                )
            elif node.node_type == NodeType.FIELD_EXTRACTOR:
                graph.add_node(
                    node_flag,
                    self._wrap_runtime_node(node, NodeClasses[NodeType.FIELD_EXTRACTOR](node_data=node)),
                )
            elif node.node_type == NodeType.IMAGE_COMPOSER:
                graph.add_node(
                    node_flag,
                    self._wrap_runtime_node(node, NodeClasses[NodeType.IMAGE_COMPOSER](node_data=node)),
                )
            else:
                raise ValidateErrorException("工作流节点类型错误，请核实后重试")

        # 7.循环遍历edges信息添加边
        parallel_edges = {}  # key:终点，value:起点列表
        start_node = ""
        end_node = ""
        non_parallel_nodes = []  # 用于存储不能并行执行的节点列表信息(主要用来处理意图节点的虚拟起点和终点)
        human_targets: dict[str, str] = {}
        conditional_branch_targets = {
            edge.target
            for edge in edges
            if edge.source_type in {NodeType.QUESTION_CLASSIFIER, NodeType.IFELSE}
        }
        # A conditional branch can contain more than one node before it
        # reaches a merge node.  Mark the whole reachable path, not only the
        # first branch node, so a merge does not wait for branches that the
        # classifier did not select.
        conditional_path_nodes = set(conditional_branch_targets)
        pending_conditional_nodes = list(conditional_branch_targets)
        edges_by_source: dict[str, list[BaseEdgeData]] = {}
        for candidate_edge in edges:
            edges_by_source.setdefault(candidate_edge.source, []).append(candidate_edge)
        while pending_conditional_nodes:
            conditional_source = pending_conditional_nodes.pop()
            for candidate_edge in edges_by_source.get(conditional_source, []):
                if candidate_edge.target not in conditional_path_nodes:
                    conditional_path_nodes.add(candidate_edge.target)
                    pending_conditional_nodes.append(candidate_edge.target)
        for edge in edges:
            # 7.计算并获取并行边
            source_node = f"{edge.source_type.value}_{edge.source}"
            target_node = f"{edge.target_type.value}_{edge.target}"

            # 8.处理特殊节点类型边信息(意图识别)
            if edge.source_type == NodeType.QUESTION_CLASSIFIER:
                # 9.更新意图识别的起点，使用虚拟节点进行拼接
                source_node = f"qc_source_handle_{str(edge.source_handle_id)}"
                non_parallel_nodes.extend([source_node, target_node])

            # 10.处理特殊节点类型边信息(条件分支)
            if edge.source_type == NodeType.IFELSE:
                # 11.更新条件分支的起点，使用虚拟节点进行拼接 (使用 handle_id)
                source_node = f"branch_{str(edge.source_handle_id)}"
                non_parallel_nodes.extend([source_node, target_node])

            # A conditional branch emits exactly one of its branch nodes.
            # When those branch nodes converge on an aggregator, LangGraph
            # must not treat the convergence as a barrier waiting for every
            # branch that was not selected.  Keep ordinary fan-in barriers for
            # genuinely parallel paths, but connect conditional branch exits
            # individually.
            if edge.source in conditional_path_nodes:
                non_parallel_nodes.append(source_node)

            # 13.检测特殊节点（开始节点、结束节点），需要写成两个if的格式，避免只有一条边的情况识别失败
            if edge.source_type in {NodeType.START, NodeType.LOOP_START, NodeType.ITERATION_START}:
                start_node = f"{edge.source_type.value}_{edge.source}"
            if edge.target_type in {NodeType.END, NodeType.LOOP_END, NodeType.ITERATION_END}:
                end_node = f"{edge.target_type.value}_{edge.target}"

            # 人在回路节点用条件边决定是否允许进入具有副作用的后续节点。
            if edge.source_type == NodeType.HUMAN_IN_LOOP:
                human_targets[source_node] = target_node
                continue

            # 12.处理并行节点
            if target_node not in parallel_edges:
                parallel_edges[target_node] = [source_node]
            else:
                parallel_edges[target_node].append(source_node)

        # 14.循环体/迭代体的新格式不再持久化开始、结束节点。子画布
        # 的唯一入度 0/出度 0 业务节点就是画布左右边界，编译器据此设定入口出口。
        is_implicit_body = self._node_scope is not None and not any(
            node.node_type in {
                NodeType.LOOP_START, NodeType.LOOP_END,
                NodeType.ITERATION_START, NodeType.ITERATION_END,
            }
            for node in nodes
        )
        if is_implicit_body:
            source_ids = {edge.source for edge in edges}
            target_ids = {edge.target for edge in edges}
            entry_nodes = [node for node in nodes if node.id not in target_ids]
            terminal_nodes = [node for node in nodes if node.id not in source_ids]
            if len(entry_nodes) != 1 or len(terminal_nodes) != 1:
                raise ValidateErrorException("循环体或迭代体必须有唯一的画布入口和出口")
            start_node = f"{entry_nodes[0].node_type.value}_{entry_nodes[0].id}"
            end_node = f"{terminal_nodes[0].node_type.value}_{terminal_nodes[0].id}"

        # 15.设置开始和终点
        graph.set_entry_point(start_node)
        graph.set_finish_point(end_node)

        # 16.循环遍历合并边
        for target_node, source_nodes in parallel_edges.items():
            # 15.1[更新升级] 循环遍历意图识别节点和条件分支节点的下一条边并单独添加
            source_nodes_tmp = [*source_nodes]
            for item in non_parallel_nodes:
                if item in source_nodes_tmp:
                    source_nodes_tmp.remove(item)
                    graph.add_edge(item, target_node)

            # 15.2[更新升级] 正常添加其他边
            graph.add_edge(source_nodes_tmp, target_node)

        for human_node, approved_target in human_targets.items():
            def route_human(
                state: WorkflowState,
                approved_target: str = approved_target,
                human_node: str = human_node,
            ) -> str:
                pending = state.get("human_pending")
                decisions = state.get("human_decision", {})
                human_id = (
                    human_node.removeprefix("human_in_loop_")
                    if human_node.startswith("human_in_loop_")
                    else human_node
                )
                approved = decisions.get(human_id) if isinstance(decisions, dict) else None
                if approved is False:
                    return end_node
                return approved_target if not pending else end_node

            graph.add_conditional_edges(
                human_node,
                route_human,
                {approved_target: approved_target, end_node: end_node},
            )

        # 17.构建图程序并编译
        return graph.compile()

    def _build_loop_body_workflow(self, node_ids: set[UUID]) -> tuple[CompiledStateGraph, UUID]:
        """Compile a local body and return its terminal business node.

        Old drafts may still carry loop_start/loop_end. New drafts use the
        child canvas border as the entry/exit, so their terminal normal node is
        the body result consumed by the parent container.
        """
        scoped_nodes = [node for node in self._workflow_config.nodes if node.id in node_ids]
        scoped_edges = [
            edge for edge in self._workflow_config.edges
            if edge.source in node_ids and edge.target in node_ids
        ]
        legacy_end_types = {NodeType.LOOP_END, NodeType.ITERATION_END}
        legacy_end = next((node for node in scoped_nodes if node.node_type in legacy_end_types), None)
        if legacy_end is not None:
            output_node_id = legacy_end.id
        else:
            source_ids = {edge.source for edge in scoped_edges}
            terminals = [node for node in scoped_nodes if node.id not in source_ids]
            if len(terminals) != 1:
                raise ValidateErrorException("循环体或迭代体必须有唯一的画布出口")
            output_node_id = terminals[0].id
        previous_scope = self._node_scope
        self._node_scope = node_ids
        try:
            return self._build_workflow(), output_node_id
        finally:
            self._node_scope = previous_scope

    def _run(self, *args: Any, **kwargs: Any) -> Any:
        """执行工作流函数"""
        import logging
        import gc

        logger = logging.getLogger(__name__)
        logger.info(f"执行工作流: {self.name}")

        try:
            # 执行工作流并返回结果
            result = self._workflow.invoke({"inputs": kwargs})

            failed_results = [
                node_result for node_result in result.get("node_results", [])
                if node_result.status == NodeStatus.FAILED
            ]
            if failed_results:
                # Container nodes prepend their own failure result before the
                # child trace. Prefer it so callers see both the failed body
                # context and the original cause, rather than an unscoped
                # child-node error.
                failed = failed_results[0]
                detail = failed.error or "节点未返回可用输出"
                raise FailException(f"工作流节点[{failed.node_data.title}]执行失败：{detail}")

            if result.get("human_pending"):
                pending = result["human_pending"]
                raise FailException(
                    f"工作流等待人工确认：{pending.get('action_summary') or pending.get('prompt') or '请在确认后继续'}"
                )

            # 提取响应结果的outputs内容作为输出
            logger.info(f"工作流 {self.name} 执行完成")
            return result.get("outputs", {})
        except Exception as e:
            logger.error(f"工作流 {self.name} 执行失败: {str(e)}")
            raise
        finally:
            # 强制执行垃圾回收
            gc.collect()

    def stream(
            self,
            input: object,
            config: Optional[RunnableConfig] = None,
            **kwargs: Optional[Any],
    ) -> Iterator[Any]:
        """执行工作流函数并流式返回结果"""
        import logging
        import gc
        import traceback
        import threading
        import multiprocessing
        from multiprocessing import resource_tracker

        logger = logging.getLogger(__name__)
        logger.info(f"流式执行工作流: {self.name}")
        logger.info(f"当前进程: {multiprocessing.current_process().name}, 当前线程: {threading.current_thread().name}")

        try:
            # 记录资源跟踪器状态（用于调试）
            try:
                tracker_state = getattr(resource_tracker._resource_tracker, "_fd_to_object", None)
                logger.debug(f"资源跟踪器状态前: {tracker_state}")
            except:
                logger.debug("无法访问资源跟踪器状态")

            # 执行工作流并返回流式结果 - 保持原始调用方式
            for chunk in self._workflow.stream({"inputs": input}, config):
                yield chunk

                # 小型垃圾回收以减轻内存压力
                gc.collect()

            logger.info(f"工作流 {self.name} 流式执行完成")
        except Exception as e:
            logger.error(f"工作流 {self.name} 流式执行失败: {str(e)}")
            logger.error(f"异常堆栈: {traceback.format_exc()}")
            raise
        finally:
            # 尝试修复资源跟踪器中可能泄漏的信号量
            try:
                # 记录资源跟踪器状态（用于调试）
                tracker = resource_tracker._resource_tracker
                tracked_objects = getattr(tracker, "_fd_to_object", None)
                if isinstance(tracked_objects, dict):
                    logger.debug(f"资源跟踪器状态后: {tracked_objects}")

                    # 尝试手动关闭未关闭的信号量
                    semaphores = []
                    # 找出资源跟踪器中的信号量
                    for fd, (resource_type, _) in list(tracked_objects.items()):
                        if resource_type == 'semaphore':
                            semaphores.append(fd)

                    # 如果有信号量，记录并尝试手动关闭
                    if semaphores:
                        logger.warning(f"发现未关闭的信号量: {semaphores}")
                        for sem_fd in semaphores:
                            try:
                                # 请求跟踪器释放这个信号量
                                resource_tracker.unregister(sem_fd, "semaphore")
                                logger.info(f"手动释放信号量: {sem_fd}")
                            except Exception as sem_e:
                                logger.error(f"释放信号量 {sem_fd} 失败: {str(sem_e)}")
            except Exception as cleanup_error:
                logger.error(f"清理资源时出错: {str(cleanup_error)}")

            # 强制执行垃圾回收
            gc.collect()
            logger.info(f"工作流 {self.name} 资源清理完成")

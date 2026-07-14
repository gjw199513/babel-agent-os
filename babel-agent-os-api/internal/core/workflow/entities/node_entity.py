#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/11/25 11:54
@Author  : opensource@example.invalid
@File    : node_entity.py
"""
from enum import Enum
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class NodeType(str, Enum):
    """节点类型枚举"""
    START = "start"
    LLM = "llm"
    TOOL = "tool"
    CODE = "code"
    DATASET_RETRIEVAL = "dataset_retrieval"
    HTTP_REQUEST = "http_request"
    TEMPLATE_TRANSFORM = "template_transform"
    # 新增意图识别分类节点
    QUESTION_CLASSIFIER = "question_classifier"
    PARAMETER_EXTRACTOR = "parameter_extractor"
    VARIABLE_ASSIGNER = "variable_assigner"
    # 新增条件分支节点
    IFELSE = "ifelse"
    # 新增迭代节点
    ITERATION = "iteration"
    END = "end"
    # 新增循环节点
    LOOP = "loop"
    # 容器式循环：循环体由当前工作流资产持有，不依赖已发布的外部工作流
    LOOP_CONTAINER = "loop_container"
    # 循环容器内部的隐式入口/出口节点，不能出现在主画布的节点菜单中
    LOOP_START = "loop_start"
    LOOP_END = "loop_end"
    # 迭代体：在当前画布内逐项执行一个局部子图；与调用外部工作流的 ITERATION 区分。
    ITERATION_CONTAINER = "iteration_container"
    ITERATION_START = "iteration_start"
    ITERATION_END = "iteration_end"
    # 人在回路：在执行具有副作用的后续节点前等待明确确认
    HUMAN_IN_LOOP = "human_in_loop"
    # 新增变量聚合节点
    VARIABLE_AGGREGATOR = "variable_aggregator"
    # 新增文档提取器节点
    DOCUMENT_EXTRACTOR = "document_extractor"
    # 新增字段提取器节点
    FIELD_EXTRACTOR = "field_extractor"
    # 新增图片排版画板节点
    IMAGE_COMPOSER = "image_composer"


class BaseNodeData(BaseModel):
    """基础节点数据"""
    model_config = ConfigDict(populate_by_name=True)

    class Position(BaseModel):
        """节点坐标基础模型"""
        x: float = 0
        y: float = 0

    id: UUID  # 节点id，数值必须唯一
    node_type: NodeType  # 节点类型
    title: str = ""  # 节点标题，数据也必须唯一
    description: str = ""  # 节点描述信息
    position: Position = Field(default_factory=Position)  # 节点对应的坐标信息
    # 容器式循环的子节点归属。存储后前端映射为 Vue Flow 的 parentNode。
    parent_id: Optional[UUID] = None


class NodeStatus(str, Enum):
    """节点状态"""
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    WAITING = "waiting"


class NodeResult(BaseModel):
    """节点运行结果"""
    node_data: BaseNodeData  # 节点基础数据
    status: NodeStatus = NodeStatus.RUNNING  # 节点运行状态
    inputs: dict[str, Any] = Field(default_factory=dict)  # 节点的输入数据
    outputs: dict[str, Any] = Field(default_factory=dict)  # 节点的输出数据
    latency: float = 0  # 节点响应耗时
    error: str = ""  # 节点运行错误信息

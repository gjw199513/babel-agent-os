#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/12/14 11:17
@Author  : Open Source Contributors
@File    : __init__.py
"""
from .base_node import BaseNode
from .code.code_node import CodeNode, CodeNodeData
from .dataset_retrieval.dataset_retrieval_node import DatasetRetrievalNode, DatasetRetrievalNodeData
from .document_extractor import DocumentExtractorNode, DocumentExtractorNodeData
from .end.end_node import EndNode, EndNodeData
from .field_extractor import FieldExtractorNode, FieldExtractorNodeData
from .http_request.http_request_node import HttpRequestNode, HttpRequestNodeData
from .image_composer import ImageComposerNode, ImageComposerNodeData
from .ifelse import IfElseNode, IfElseNodeData
from .iteration.iteration_node import IterationNode, IterationNodeData
from .iteration_container import IterationContainerNode, IterationContainerNodeData
from .iteration_start import IterationStartNode, IterationStartNodeData
from .iteration_end import IterationEndNode, IterationEndNodeData
from .llm.llm_node import LLMNode, LLMNodeData
from .loop import LoopNode, LoopNodeData
from .loop_container import LoopContainerNode, LoopContainerNodeData
from .loop_start import LoopStartNode, LoopStartNodeData
from .loop_end import LoopEndNode, LoopEndNodeData
from .human_in_loop import HumanInLoopNode, HumanInLoopNodeData
from .question_classifier import QuestionClassifierNode, QuestionClassifierNodeData
from .parameter_extractor import ParameterConfig, ParameterExtractorNode, ParameterExtractorNodeData
from .variable_assigner import VariableAssignerNode, VariableAssignerNodeData
from .start.start_node import StartNode, StartNodeData
from .template_transform.template_transform_node import TemplateTransformNode, TemplateTransformNodeData
from .tool.tool_node import ToolNode, ToolNodeData
from .variable_aggregator import VariableAggregatorNode, VariableAggregatorNodeData

__all__ = [
    "BaseNode",
    "StartNode", "StartNodeData",
    "LLMNode", "LLMNodeData",
    "TemplateTransformNode", "TemplateTransformNodeData",
    "DatasetRetrievalNode", "DatasetRetrievalNodeData",
    "CodeNode", "CodeNodeData",
    "ToolNode", "ToolNodeData",
    "HttpRequestNode", "HttpRequestNodeData",
    "EndNode", "EndNodeData",
    "QuestionClassifierNode", "QuestionClassifierNodeData",
    "ParameterConfig", "ParameterExtractorNode", "ParameterExtractorNodeData",
    "VariableAssignerNode", "VariableAssignerNodeData",
    # 新增迭代节点
    "IterationNode", "IterationNodeData",
    "IterationContainerNode", "IterationContainerNodeData",
    "IterationStartNode", "IterationStartNodeData",
    "IterationEndNode", "IterationEndNodeData",
    # 新增条件分支节点
    "IfElseNode", "IfElseNodeData",
    # 新增循环节点
    "LoopNode", "LoopNodeData",
    "LoopContainerNode", "LoopContainerNodeData",
    "LoopStartNode", "LoopStartNodeData",
    "LoopEndNode", "LoopEndNodeData",
    "HumanInLoopNode", "HumanInLoopNodeData",
    # 新增变量聚合器节点
    "VariableAggregatorNode", "VariableAggregatorNodeData",
    # 新增文档提取器节点
    "DocumentExtractorNode", "DocumentExtractorNodeData",
    # 新增字段提取器节点
    "FieldExtractorNode", "FieldExtractorNodeData",
    # 新增图片排版画板节点
    "ImageComposerNode", "ImageComposerNodeData",
]

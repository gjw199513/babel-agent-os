#!/usr/bin/env python
# pyright: reportIncompatibleVariableOverride=false, reportIncompatibleMethodOverride=false
# -*- coding: utf-8 -*-
"""
@Time    : 2025/4/14 10:45
@Author  : Open Source Contributors
@File    : question_classifier_node.py
"""
import json
from typing import Optional
from uuid import UUID

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableConfig
from langgraph.constants import END

from internal.core.workflow.entities.workflow_entity import WorkflowState
from internal.core.workflow.nodes import BaseNode
from internal.core.workflow.utils.helper import extract_variables_from_state
from .question_classifier_entity import QuestionClassifierNodeData, QUESTION_CLASSIFIER_SYSTEM_PROMPT


class QuestionClassifierNode(BaseNode):
    """问题分类器节点"""
    node_data: QuestionClassifierNodeData
    account_id: UUID | None = None

    def invoke(self, state: WorkflowState, config: Optional[RunnableConfig] = None) -> str:
        """覆盖重写invoke实现问题分类器节点，执行问题分类后返回节点的名称，如果LLM判断错误默认返回第一个节点名称"""
        # 1.企图节点输入变量字典映射
        inputs_dict = extract_variables_from_state(self.node_data.inputs, state)

        # 2.构建问题分类提示prompt模板
        prompt = ChatPromptTemplate.from_messages([
            ("system", QUESTION_CLASSIFIER_SYSTEM_PROMPT),
            ("human", "{query}"),
        ])

        # 3.通过统一模型服务加载节点配置，允许工作流使用用户选择的 Gemma 4
        from app.http.module import injector
        from internal.service import LanguageModelService

        language_model_service = injector.get(LanguageModelService)
        model_config = self.node_data.language_model_config
        if self.account_id:
            model_config = language_model_service.resolve_model_config_for_account(
                model_config,
                self.account_id,
            )
        llm = language_model_service.load_language_model(model_config)

        # 4.构建分类链
        chain = prompt | llm | StrOutputParser()

        # 5.获取分类调用结果
        node_flag = chain.invoke({
            "preset_classes": json.dumps(
                [
                    {
                        "query": class_config.query,
                        "class": f"qc_source_handle_{str(class_config.source_handle_id)}"
                    } for class_config in self.node_data.classes
                ]
            ),
            "query": inputs_dict.get("query", "用户没有输入任何内容")
        })

        # 6.获取所有分类信息
        all_classes = [f"qc_source_handle_{str(item.source_handle_id)}" for item in self.node_data.classes]

        # 7.检测获取的分类标识是否在规定列表内，并提取节点标识
        if len(all_classes) == 0:
            node_flag = END
        elif node_flag not in all_classes:
            node_flag = all_classes[0]

        return node_flag

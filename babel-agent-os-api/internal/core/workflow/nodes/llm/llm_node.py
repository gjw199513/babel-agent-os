#!/usr/bin/env python
# pyright: reportIncompatibleVariableOverride=false, reportIncompatibleMethodOverride=false, reportReturnType=false
# -*- coding: utf-8 -*-
"""
@Time    : 2024/12/14 12:12
@Author  : Open Source Contributors
@File    : llm_node.py
"""
import time
from typing import Optional
from uuid import UUID

from jinja2 import Template
from langchain_core.runnables import RunnableConfig
from langchain_core.output_parsers import (
    StrOutputParser,
    JsonOutputParser,
    XMLOutputParser,
    CommaSeparatedListOutputParser,
    MarkdownListOutputParser,
)

from internal.core.workflow.entities.node_entity import NodeResult, NodeStatus
from internal.core.workflow.entities.workflow_entity import WorkflowState
from internal.core.workflow.nodes import BaseNode
from internal.core.workflow.utils.helper import extract_variables_from_state
from .llm_entity import LLMNodeData


class LLMNode(BaseNode):
    """大语言模型节点"""
    node_data: LLMNodeData
    account_id: UUID | None = None

    def invoke(self, state: WorkflowState, config: Optional[RunnableConfig] = None) -> WorkflowState:
        """大语言模型节点调用工具，根据输入字段+预设prompt生成对应内容后输出"""
        # 1.提取节点中的输入数据
        start_at = time.perf_counter()
        inputs_dict = extract_variables_from_state(self.node_data.inputs, state)

        # 2.使用jinja2格式模板信息
        template = Template(self.node_data.prompt)
        prompt_value = template.render(**inputs_dict)

        # 3.如果设置了输出解析器，自动添加格式说明到提示词中
        parser = None
        if self.node_data.output_parser and self.node_data.output_parser != "none":
            if self.node_data.output_parser == "json":
                parser = JsonOutputParser()
            elif self.node_data.output_parser == "xml":
                parser = XMLOutputParser()
            elif self.node_data.output_parser == "comma_separated_list":
                parser = CommaSeparatedListOutputParser()
            elif self.node_data.output_parser == "markdown_list":
                parser = MarkdownListOutputParser()

            if parser:
                # 添加格式说明到提示词末尾
                format_instructions = parser.get_format_instructions()
                prompt_value = f"{prompt_value}\n\n{format_instructions}"

        # 4.通过依赖管理器获取language_model_service并加载模型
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

        # 5.使用stream来代替invoke，避免接口长时间未响应超时
        content = ""
        for chunk in llm.stream(prompt_value):
            content += chunk.content

        # 6.根据输出解析器类型解析内容
        parsed_content = content
        if parser:
            try:
                parsed_content = parser.parse(content)
            except Exception as e:
                # 如果解析失败，记录错误并使用原始内容
                parsed_content = {
                    "error": f"输出解析失败: {str(e)}",
                    "original_content": content
                }

        # 7.提取并构建输出数据结构
        outputs = {}
        if self.node_data.outputs:
            outputs[self.node_data.outputs[0].name] = parsed_content
        else:
            outputs["output"] = parsed_content

        # 8.构建响应状态并返回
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

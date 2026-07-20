#!/usr/bin/env python
# pyright: reportIncompatibleVariableOverride=false, reportIncompatibleMethodOverride=false, reportReturnType=false, reportArgumentType=false, reportPossiblyUnboundVariable=false

import json
import re
import time
from typing import Any, Optional
from uuid import UUID

from flask import has_app_context
from jinja2 import Template
from langchain_core.runnables import RunnableConfig

from internal.core.workflow.entities.node_entity import NodeResult, NodeStatus
from internal.core.workflow.entities.workflow_entity import WorkflowState
from internal.core.workflow.nodes import BaseNode
from internal.core.workflow.utils.helper import extract_variables_from_state
from internal.exception import FailException
from .parameter_extractor_entity import ParameterConfig, ParameterExtractorNodeData


class ParameterExtractorNode(BaseNode):
    """Extract declared fields from text with the workflow's configured model."""

    node_data: ParameterExtractorNodeData
    account_id: UUID | None = None

    def invoke(self, state: WorkflowState, config: Optional[RunnableConfig] = None) -> WorkflowState:
        started_at = time.perf_counter()
        inputs = extract_variables_from_state(self.node_data.inputs, state)
        query = "\n".join(self._stringify_input(value) for value in inputs.values()).strip()
        schema = self.node_data.get_parameter_json_schema()
        prompt = self._build_prompt(query, schema, inputs)
        error = ""

        try:
            content = self._invoke_model(prompt)
            extracted = self._parse_json_object(content)
            outputs, error = self._validate_result(extracted)
            status = NodeStatus.SUCCEEDED
        except Exception as exc:
            outputs = {parameter.name: None for parameter in self.node_data.parameters}
            outputs["__is_success"] = 0
            error = str(exc)
            outputs["__reason"] = error
            status = NodeStatus.FAILED

        if status == NodeStatus.SUCCEEDED:
            outputs["__is_success"] = 0 if error else 1
            outputs["__reason"] = error or ""

        return {
            "node_results": [
                NodeResult(
                    node_data=self.node_data,
                    status=status,
                    inputs=inputs,
                    outputs=outputs,
                    latency=time.perf_counter() - started_at,
                    error=error or "",
                )
            ]
        }

    def _invoke_model(self, prompt: str) -> str:
        from app.http.module import injector
        from internal.service import LanguageModelService

        model_config = dict(self.node_data.language_model_config)
        language_model_service = injector.get(LanguageModelService)
        if self.account_id and has_app_context():
            model_config = language_model_service.resolve_model_config_for_account(
                model_config,
                self.account_id,
            )
        llm = language_model_service.load_language_model(model_config)
        chunks: list[str] = []
        for chunk in llm.stream(prompt):
            content = getattr(chunk, "content", chunk)
            if content:
                chunks.append(str(content))
        return "".join(chunks).strip()

    def _build_prompt(
        self,
        query: str,
        schema: dict[str, Any],
        inputs: dict[str, Any],
    ) -> str:
        instruction_template = self.node_data.instruction.strip() or "严格按照字段描述提取信息。"
        instruction = Template(instruction_template).render(**inputs)
        return (
            "你是一个结构化信息提取器。\n"
            "请从<context>中的内容提取字段，只输出一个合法 JSON 对象，不要输出 Markdown、解释或 XML。\n"
            f"<instruction>{instruction}</instruction>\n"
            f"<schema>{json.dumps(schema, ensure_ascii=False)}</schema>\n"
            f"<context>{query}</context>"
        )

    @staticmethod
    def _stringify_input(value: Any) -> str:
        if isinstance(value, (dict, list)):
            return json.dumps(value, ensure_ascii=False)
        return str(value)

    @staticmethod
    def _parse_json_object(content: str) -> dict[str, Any]:
        if not content:
            raise FailException("参数提取器模型未返回内容")
        candidates = [content.strip()]
        fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", content, re.S | re.I)
        if fenced:
            candidates.insert(0, fenced.group(1))
        start, end = content.find("{"), content.rfind("}")
        if start >= 0 and end > start:
            candidates.append(content[start:end + 1])
        for candidate in candidates:
            try:
                result = json.loads(candidate)
            except json.JSONDecodeError:
                continue
            if isinstance(result, dict):
                return result
        raise FailException("参数提取器模型返回的内容不是合法 JSON 对象")

    def _validate_result(self, result: dict[str, Any]) -> tuple[dict[str, Any], str]:
        outputs: dict[str, Any] = {}
        errors: list[str] = []
        for parameter in self.node_data.parameters:
            value = result.get(parameter.name)
            if value is None:
                outputs[parameter.name] = None
                if parameter.required:
                    errors.append(f"缺少必填参数：{parameter.name}")
                continue
            try:
                outputs[parameter.name] = self._coerce_value(parameter, value)
            except ValueError as error:
                outputs[parameter.name] = None
                errors.append(f"参数[{parameter.name}]无效：{error}")
        return outputs, "；".join(errors)

    @staticmethod
    def _coerce_value(parameter: ParameterConfig, value: Any) -> Any:
        if parameter.type in {"string", "select"}:
            if not isinstance(value, (str, int, float, bool)):
                raise ValueError("必须是标量")
            value = str(value)
            if parameter.type == "select" and value not in parameter.options:
                raise ValueError(f"必须是以下选项之一：{', '.join(parameter.options)}")
            return value
        if parameter.type == "number":
            if isinstance(value, bool):
                raise ValueError("不能把布尔值当作数字")
            return float(value)
        if parameter.type == "bool":
            if isinstance(value, bool):
                return value
            if isinstance(value, str) and value.lower() in {"true", "false"}:
                return value.lower() == "true"
            raise ValueError("必须是布尔值")
        if not isinstance(value, list):
            raise ValueError("必须是数组")
        if parameter.type == "array[string]":
            return [str(item) for item in value]
        if parameter.type == "array[number]":
            return [float(item) for item in value]
        if parameter.type == "array[object]":
            if not all(isinstance(item, dict) for item in value):
                raise ValueError("数组元素必须是对象")
            return value
        raise ValueError(f"不支持的参数类型：{parameter.type}")

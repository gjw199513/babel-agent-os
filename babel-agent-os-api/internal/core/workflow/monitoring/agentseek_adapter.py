#!/usr/bin/env python
# -*- coding: utf-8 -*-
from typing import Any


class AgentSeekWorkflowEventAdapter:
    """AgentSeek 风格的 Workflow 运行事件转换器。

    当前版本先接 LangGraph/Workflow 本地调试事件，后续如果接入 AgentSeek
    OTel/AG-UI/tapestore，只需要在这里补充映射，不把采集格式散落到服务层。
    """

    collector = "agentseek"
    source = "workflow_debug"

    @classmethod
    def build_trace_metadata(cls, inputs: dict[str, Any]) -> dict[str, Any]:
        return {
            "collector": cls.collector,
            "source": cls.source,
            "input_keys": sorted((inputs or {}).keys()),
            "agentseek_mode": "local_workflow_trace",
        }

    @classmethod
    def node_result_to_event(cls, node_result: dict[str, Any], position: int) -> dict[str, Any]:
        node_data = node_result.get("node_data") or {}
        status = str(node_result.get("status", "") or "")
        error = str(node_result.get("error", "") or "")
        latency = float(node_result.get("latency") or 0)
        return {
            "position": position,
            "event_type": "node_run",
            "node_id": str(node_data.get("id", "")),
            "node_type": str(node_data.get("node_type", "")),
            "node_title": str(node_data.get("title", "")),
            "status": status,
            "latency": latency,
            "summary": cls.summarize_node_result(node_result),
            "payload": {
                "node_data": node_data,
                "inputs": node_result.get("inputs") or {},
                "outputs": node_result.get("outputs") or {},
                "error": error,
            },
        }

    @staticmethod
    def summarize_node_result(node_result: dict[str, Any]) -> str:
        node_data = node_result.get("node_data") or {}
        title = str(node_data.get("title") or node_data.get("id") or "节点")
        status = str(node_result.get("status") or "")
        latency = float(node_result.get("latency") or 0)
        if status == "failed":
            error = str(node_result.get("error") or "执行失败")
            return f"{title} 执行失败，耗时 {latency:.2f}s：{error}"
        return f"{title} 执行完成，耗时 {latency:.2f}s"

    @staticmethod
    def extract_usage(node_result: dict[str, Any]) -> dict[str, Any]:
        outputs = node_result.get("outputs") or {}
        usage = outputs.get("usage") or outputs.get("token_usage") or {}
        if not isinstance(usage, dict):
            return {}
        return {
            "prompt_tokens": int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0),
            "completion_tokens": int(usage.get("completion_tokens") or usage.get("output_tokens") or 0),
            "total_tokens": int(usage.get("total_tokens") or 0),
            "raw_usage": usage,
        }

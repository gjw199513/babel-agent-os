#!/usr/bin/env python
# -*- coding: utf-8 -*-
from datetime import datetime
from typing import Any


class AgentSeekMultiAgentEventAdapter:
    """把多 Agent 执行过程转换为 AgentSeek 风格的产品事件。"""

    collector = "agentseek"
    source = "multi_agent_orchestration"

    @classmethod
    def run_started(
            cls,
            workflow_result_id: str,
            mode: str,
            graph_version_id: str | None,
            graph_version_number: int | None,
    ) -> dict[str, Any]:
        return {
            "event": "run_started",
            "collector": cls.collector,
            "source": cls.source,
            "workflow_result_id": workflow_result_id,
            "mode": mode,
            "graph_version_id": graph_version_id,
            "graph_version_number": graph_version_number,
            "status": "running",
            "timestamp": cls._timestamp(),
        }

    @classmethod
    def node_started(cls, mode: str, node: dict[str, Any], role_task: str = "") -> dict[str, Any]:
        return {
            "event": "node_started",
            "collector": cls.collector,
            "source": cls.source,
            "mode": mode,
            "node_id": str(node.get("id") or ""),
            "node_title": str(node.get("title") or "Agent"),
            "node_type": str(node.get("node_type") or "agent"),
            "role_task": role_task,
            "status": "running",
            "timestamp": cls._timestamp(),
        }

    @classmethod
    def node_completed(
            cls,
            mode: str,
            node: dict[str, Any],
            output: dict[str, Any],
    ) -> dict[str, Any]:
        status = str(output.get("node_status") or "succeeded")
        return {
            "event": "node_completed",
            "collector": cls.collector,
            "source": cls.source,
            "mode": mode,
            "node_id": str(node.get("id") or ""),
            "node_title": str(node.get("title") or "Agent"),
            "node_type": str(node.get("node_type") or "agent"),
            "status": status,
            "latency": float(output.get("latency") or 0),
            "summary": str(output.get("summary") or output.get("answer") or output.get("error") or ""),
            "error": str(output.get("error") or ""),
            "output": output,
            "timestamp": cls._timestamp(),
        }

    @classmethod
    def agent_progress(
            cls,
            mode: str,
            node: dict[str, Any],
            thought: dict[str, Any],
    ) -> dict[str, Any]:
        """把已绑定对话服务的内部事件映射为可展示的 AgentSeek 过程事件。

        这里不重写 Agent 的思考或工具链，只转发服务本来就会产生的事件。因此编排
        页面能说明“正在等模型、调用了哪个工具、工具是否报错”，同时保持服务本身
        的配置和执行语义不变。
        """
        raw_event = str(thought.get("event") or "agent_thought")
        stage_map = {
            "ping": ("waiting", "仍在执行，正在等待模型或工具返回", "running"),
            "long_term_memory_recall": ("memory", "正在读取长期记忆", "running"),
            "agent_thought": ("planning", "正在分析下一步操作", "running"),
            "agent_action": ("tool", "正在调用工具", "running"),
            "dataset_retrieval": ("retrieval", "正在检索知识库", "running"),
            "agent_message": ("answer", "正在生成交付内容", "running"),
            "agent_end": ("finalizing", "Agent 已完成内部执行，正在整理结果", "running"),
            "error": ("error", "Agent 内部执行报错", "failed"),
            "timeout": ("timeout", "Agent 内部执行超时", "failed"),
            "stop": ("stopped", "Agent 执行已停止", "failed"),
        }
        stage, default_summary, status = stage_map.get(
            raw_event,
            ("processing", "正在处理", "running"),
        )
        tool = str(thought.get("tool") or "").strip()
        observation = str(thought.get("observation") or "").strip()
        answer = str(thought.get("answer") or "").strip()
        if tool:
            summary = f"正在调用工具：{tool}"
        elif raw_event == "error" and observation:
            summary = observation
        elif raw_event == "agent_thought" and observation:
            summary = observation
        elif raw_event == "agent_message" and answer:
            summary = "正在生成交付内容"
        else:
            summary = default_summary
        return {
            "event": "agent_progress",
            "event_type": "agent_progress",
            "collector": cls.collector,
            "source": cls.source,
            "mode": mode,
            "node_id": str(node.get("id") or ""),
            "node_title": str(node.get("title") or "Agent"),
            "node_type": str(node.get("node_type") or "agent"),
            "source_agent": str(node.get("id") or ""),
            "status": status,
            "stage": stage,
            "raw_event": raw_event,
            "latency": float(thought.get("latency") or 0),
            "summary": summary,
            "error": observation if raw_event in {"error", "timeout", "stop"} else "",
            "output": thought,
            "timestamp": cls._timestamp(),
        }

    @classmethod
    def agent_waiting(
            cls,
            mode: str,
            node: dict[str, Any],
    ) -> dict[str, Any]:
        """编排侧的静默兜底心跳，说明 SSE 未丢失但 Agent 暂无新内部事件。"""
        return {
            "event": "agent_progress",
            "event_type": "agent_progress",
            "collector": cls.collector,
            "source": cls.source,
            "mode": mode,
            "node_id": str(node.get("id") or ""),
            "node_title": str(node.get("title") or "Agent"),
            "node_type": str(node.get("node_type") or "agent"),
            "source_agent": str(node.get("id") or ""),
            "status": "running",
            "stage": "waiting",
            "raw_event": "heartbeat",
            "latency": 0,
            "summary": "仍在执行，尚未收到新的内部事件",
            "error": "",
            "output": {"event": "heartbeat"},
            "timestamp": cls._timestamp(),
        }

    @classmethod
    def intent_checked(
            cls,
            mode: str,
            intent_result: dict[str, Any],
    ) -> dict[str, Any]:
        """运行入口的任务适配性检查，不把它伪装为业务 Agent 已执行。"""
        decision = str(intent_result.get("decision") or "rejected")
        return {
            "event": "intent_checked",
            "collector": cls.collector,
            "source": cls.source,
            "mode": mode,
            "status": "succeeded" if decision == "accepted" else "rejected",
            "summary": str(intent_result.get("reason") or "任务意图检查完成"),
            "output": intent_result,
            "timestamp": cls._timestamp(),
        }

    @classmethod
    def intent_check_started(
            cls,
            mode: str,
            description: str,
            agent_id: str = "",
            agent_title: str = "",
    ) -> dict[str, Any]:
        """通知前端当前等待的是入口适配检查，不是业务 Agent 卡住。"""
        scope = str(description or "当前编排的可处理范围")
        return {
            "event": "intent_check_started",
            "collector": cls.collector,
            "source": cls.source,
            "mode": mode,
            "status": "running",
            "summary": f"正在检查任务是否适配当前编排：{scope}",
            "output": {
                "agent_id": agent_id,
                "agent_title": agent_title,
                "description": scope,
            },
            "timestamp": cls._timestamp(),
        }

    @classmethod
    def run_completed(cls, trace: dict[str, Any]) -> dict[str, Any]:
        return {
            "event": "run_completed",
            "collector": cls.collector,
            "source": cls.source,
            "status": str(trace.get("status") or "succeeded"),
            "trace": trace,
            "timestamp": cls._timestamp(),
        }

    @classmethod
    def run_failed(
            cls,
            workflow_result_id: str,
            mode: str,
            error: str,
            trace: dict[str, Any],
    ) -> dict[str, Any]:
        return {
            "event": "run_failed",
            "collector": cls.collector,
            "source": cls.source,
            "workflow_result_id": workflow_result_id,
            "mode": mode,
            "status": "failed",
            "error": error,
            "trace": trace,
            "timestamp": cls._timestamp(),
        }

    @staticmethod
    def _timestamp() -> int:
        return int(datetime.now().timestamp())

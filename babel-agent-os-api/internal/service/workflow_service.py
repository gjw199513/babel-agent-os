#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/12/21 09:29
@Author  : Open Source Contributors
@File    : workflow_service.py
"""
import json
import logging
import hashlib
import operator
import queue
import re
import threading
import time
import traceback
import uuid
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Annotated, Any, Callable, Generator, TypedDict, cast
from uuid import UUID

import yaml
from flask import current_app
from injector import inject
from jinja2 import Template
from langgraph.graph import END, START, StateGraph
from sqlalchemy import desc, func, not_

from internal.core.file_extractor.file_extractor import FileExtractor
from internal.core.tools.builtin_tools.providers import BuiltinProviderManager
from internal.core.workflow import Workflow as WorkflowTool
from internal.core.workflow.entities.edge_entity import BaseEdgeData
from internal.core.workflow.entities.node_entity import NodeStatus, NodeType, BaseNodeData
from internal.core.workflow.entities.workflow_entity import WorkflowConfig
from internal.core.workflow.monitoring import AgentSeekMultiAgentEventAdapter, AgentSeekWorkflowEventAdapter
from internal.core.workflow.nodes import (
    CodeNodeData,
    DatasetRetrievalNodeData,
    EndNodeData,
    HttpRequestNodeData,
    LLMNodeData,
    StartNodeData,
    TemplateTransformNodeData,
    ToolNodeData,
    QuestionClassifierNodeData,
    ParameterExtractorNodeData,
    VariableAssignerNodeData,
    IterationNodeData,
    IterationContainerNodeData,
    IterationStartNodeData,
    IterationEndNodeData,
    IfElseNodeData,
    LoopNodeData,
    LoopContainerNodeData,
    LoopStartNodeData,
    LoopEndNodeData,
    VariableAggregatorNodeData,
    DocumentExtractorNodeData,
    FieldExtractorNodeData,
    ImageComposerNodeData,
)
from internal.entity.workflow_entity import (
    WorkflowStatus,
    DEFAULT_WORKFLOW_CONFIG,
    WorkflowResultStatus,
    build_default_workflow_draft_graph,
    needs_default_workflow_draft_graph,
)
from internal.exception import ValidateErrorException, NotFoundException, ForbiddenException, FailException
from internal.lib.helper import convert_model_to_dict, sanitize_string_for_json
from internal.model import (
    Account,
    Workflow,
    MultiAgentOrchestration,
    MultiAgentChatServiceReference,
    Dataset,
    ApiTool,
    WorkflowResult,
    WorkflowNodeDebugRecord,
    WorkflowGraphVersion,
    WorkflowModelComparison,
    WorkflowRunTrace,
    WorkflowRunTraceEvent,
    WorkflowRunTraceUsage,
    McpTool,
    Tool,
    UserRuntimeConfig,
    UploadFile,
)
from internal.schema.workflow_schema import CreateWorkflowReq, GetWorkflowsWithPageReq
from pkg.paginator import Paginator
from pkg.sqlalchemy import SQLAlchemy
from .base_service import BaseService
from .chat_service_service import ChatServiceService
from .language_model_service import LanguageModelService
from .prompt_service import PromptService

MULTI_AGENT_STREAM_HEARTBEAT_SECONDS = 10.0
MULTI_AGENT_STREAM_SILENCE_TIMEOUT_SECONDS = 600.0


class WorkflowRunCancelled(Exception):
    """用户主动中断工作流执行。"""


def json_dumps_safe(obj, **kwargs):
    """安全地进行JSON序列化，确保不含有空字符"""
    if isinstance(obj, str):
        obj = sanitize_string_for_json(obj)
    elif isinstance(obj, dict):
        obj = {k: sanitize_string_for_json(v) if isinstance(v, str) else v for k, v in obj.items()}
    elif isinstance(obj, list):
        obj = [sanitize_string_for_json(item) if isinstance(item, str) else item for item in obj]
    return json.dumps(obj, **kwargs)


def clone_json(value: Any) -> Any:
    """克隆仅包含 JSON 结构的数据。"""
    return json.loads(json.dumps(value or {}, default=str))


def merge_multi_agent_outputs(
        left: dict[str, dict[str, Any]],
        right: dict[str, dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """合并并行 LangGraph 节点的 Agent 输出。"""
    merged = dict(left or {})
    merged.update(right or {})
    return merged


class MultiAgentRunState(TypedDict, total=False):
    """LangGraph 多 Agent 运行状态。"""

    task: str
    mode: str
    outputs: Annotated[dict[str, dict[str, Any]], merge_multi_agent_outputs]
    events: Annotated[list[dict[str, Any]], operator.add]
    execution_order: Annotated[list[str], operator.add]
    selected_agent_ids: list[str]
    active_agent_id: str
    rounds: int
    termination_reason: str
    final_output: dict[str, Any]


@inject
@dataclass
class WorkflowService(BaseService):
    """工作流服务"""
    db: SQLAlchemy
    builtin_provider_manager: BuiltinProviderManager
    prompt_service: PromptService
    language_model_service: LanguageModelService
    chat_service_service: ChatServiceService
    file_extractor: FileExtractor

    def create_workflow(self, req: CreateWorkflowReq, account: Account) -> Workflow:
        """根据传递的请求信息创建工作流"""
        # 1.根据传递的工作流工具名称查询工作流信息
        check_workflow = self.db.session.query(Workflow).filter(
            Workflow.tool_call_name == req.tool_call_name.data.strip(),
            Workflow.account_id == account.id,
        ).one_or_none()
        if check_workflow:
            raise ValidateErrorException(f"在当前账号下已创建[{req.tool_call_name.data}]工作流，不支持重名")

        # 2.调用数据库服务创建工作流
        workflow = self.create(Workflow, **{
            **req.data,
            **DEFAULT_WORKFLOW_CONFIG,
            "draft_graph": build_default_workflow_draft_graph(),
            "account_id": account.id,
            "is_debug_passed": False,
            "status": WorkflowStatus.DRAFT,
            "tool_call_name": req.tool_call_name.data.strip(),
        })
        self.commit_graph_version(
            workflow,
            account,
            source="manual_edit",
            commit_message="创建工作流草稿",
            previous_graph={},
            next_graph=workflow.draft_graph,
            tags=[],
        )
        return workflow

    def get_multi_agent_templates(self) -> list[dict[str, Any]]:
        """获取当前开放的 AgentOS 多 Agent 官方模板。"""
        return [
            {
                "mode": "workflow",
                "name": "销售数据报告流水线",
                "description": "顺序/并行 Agent 处理销售数据、分析洞察，并由评估者汇总。",
                "agent_count": 3,
            },
            {
                "mode": "supervisor",
                "name": "多人研究协作",
                "description": "主管 Agent 拆解研究任务，调度研究与总结 Agent 完成输出。",
                "agent_count": 3,
            },
            {
                "mode": "hierarchical",
                "name": "软件交付团队",
                "description": "多层主管/执行 Agent 协作，模拟软件需求、实现与验收链路。",
                "agent_count": 4,
            },
            {
                "mode": "swarm",
                "name": "协作分诊与移交",
                "description": "入口 Agent 处理清晰任务；确有必要时在已选专员之间受限移交。",
                "agent_count": 3,
            },
        ]

    def get_multi_agent_orchestrations_with_page(
            self, req: GetWorkflowsWithPageReq, account: Account
    ) -> tuple[list[MultiAgentOrchestration], Paginator]:
        """获取当前账号下的多 Agent 编排分页列表。"""
        paginator = Paginator(db=self.db, req=req)
        filters = [MultiAgentOrchestration.account_id == account.id]
        if req.search_word.data:
            filters.append(MultiAgentOrchestration.name.ilike(f"%{req.search_word.data}%"))
        if req.status.data:
            filters.append(MultiAgentOrchestration.status == req.status.data)

        orchestrations = paginator.paginate(
            self.db.session.query(MultiAgentOrchestration).filter(*filters).order_by(desc("created_at"))
        )
        return orchestrations, paginator

    def create_multi_agent_orchestration_from_template(
            self,
            mode: str,
            account: Account,
            name: str | None = None,
    ) -> MultiAgentOrchestration:
        """用官方模板创建多 Agent 编排草稿。"""
        template = next((item for item in self.get_multi_agent_templates() if item["mode"] == mode), None)
        if not template:
            raise ValidateErrorException("多 Agent 模板不存在")

        graph = self._build_multi_agent_template_graph(mode)
        orchestration = self.create(MultiAgentOrchestration, **{
            "account_id": account.id,
            "name": name or template["name"],
            "mode": mode,
            "icon": "https://cdn.imooc.com/icon.png",
            "description": template["description"],
            "draft_graph": self._validate_multi_agent_graph(mode, graph),
            "status": WorkflowStatus.DRAFT,
        })
        version = self.commit_graph_version(
            orchestration,
            account,
            source="manual_edit",
            commit_message="创建多 Agent 编排草稿",
            previous_graph={},
            next_graph=orchestration.draft_graph,
            related_context={"resource_type": "multi_agent_orchestration", "mode": mode},
        )
        self._sync_multi_agent_chat_service_references(orchestration, account, version.id)
        return orchestration

    def get_multi_agent_orchestration(self, orchestration_id: UUID, account: Account) -> MultiAgentOrchestration:
        """获取指定多 Agent 编排。"""
        orchestration = self.get(MultiAgentOrchestration, orchestration_id)
        if not orchestration:
            raise NotFoundException("该多 Agent 编排不存在，请核实后重试")
        if orchestration.account_id != account.id:
            raise ForbiddenException("当前账号无权限访问该多 Agent 编排，请核实后尝试")
        return orchestration

    def get_multi_agent_graph_versions_with_page(
            self,
            orchestration_id: UUID,
            account: Account,
            req,
    ) -> tuple[list[WorkflowGraphVersion], Paginator]:
        self.get_multi_agent_orchestration(orchestration_id, account)
        paginator = Paginator(db=self.db, req=req)
        versions = paginator.paginate(
            self.db.session.query(WorkflowGraphVersion).filter(
                WorkflowGraphVersion.workflow_id == orchestration_id,
                WorkflowGraphVersion.account_id == account.id,
            ).order_by(desc(WorkflowGraphVersion.version_number))
        )
        return versions, paginator

    def get_multi_agent_graph_version(
            self,
            orchestration_id: UUID,
            version_id: UUID,
            account: Account,
    ) -> WorkflowGraphVersion:
        self.get_multi_agent_orchestration(orchestration_id, account)
        version = self.db.session.query(WorkflowGraphVersion).filter(
            WorkflowGraphVersion.id == version_id,
            WorkflowGraphVersion.workflow_id == orchestration_id,
            WorkflowGraphVersion.account_id == account.id,
        ).one_or_none()
        if not version:
            raise NotFoundException("多 Agent Graph 版本不存在")
        return version

    def rollback_multi_agent_graph_version(
            self,
            orchestration_id: UUID,
            version_id: UUID,
            account: Account,
            commit_message: str = "",
    ) -> WorkflowGraphVersion:
        """恢复历史快照，并以新版本记录这次恢复操作。"""
        orchestration = self.get_multi_agent_orchestration(orchestration_id, account)
        target_version = self.get_multi_agent_graph_version(orchestration_id, version_id, account)
        previous_graph = cast(dict[str, Any], orchestration.draft_graph or {"nodes": [], "edges": []})
        validated_graph = self._validate_multi_agent_graph(
            cast(str, orchestration.mode),
            cast(dict[str, Any], target_version.graph or {}),
        )
        validated_graph = self._validate_multi_agent_bindings(
            validated_graph,
            account,
            allow_unbound=True,
        )
        self.update(orchestration, **{
            "draft_graph": validated_graph,
            "status": WorkflowStatus.DRAFT,
        })
        version = self.commit_graph_version(
            orchestration,
            account,
            source="rollback",
            commit_message=commit_message or f"恢复到版本 {target_version.version_number}",
            previous_graph=previous_graph,
            next_graph=validated_graph,
            related_context={
                "resource_type": "multi_agent_orchestration",
                "mode": orchestration.mode,
                "rollback_from_version_id": str(target_version.id),
                "rollback_from_version_number": target_version.version_number,
            },
        )
        self._sync_multi_agent_chat_service_references(orchestration, account, cast(UUID, version.id))
        return version

    def delete_multi_agent_orchestration(self, orchestration_id: UUID, account: Account) -> MultiAgentOrchestration:
        """删除指定多 Agent 编排。"""
        orchestration = self.get_multi_agent_orchestration(orchestration_id, account)
        with self.db.auto_commit():
            self.db.session.query(MultiAgentChatServiceReference).filter(
                MultiAgentChatServiceReference.orchestration_id == orchestration.id,
            ).delete()
        self.delete(orchestration)
        return orchestration

    def preview_multi_agent_orchestration_draft_graph(
            self,
            orchestration_id: UUID,
            draft_graph: dict[str, Any],
            account: Account,
    ) -> dict[str, Any]:
        """预览多 Agent 图变更，绑定替换必须在保存前显式确认。"""
        orchestration = self.get_multi_agent_orchestration(orchestration_id, account)
        validated_graph = self._validate_multi_agent_graph(orchestration.mode, draft_graph)
        validated_graph = self._validate_multi_agent_bindings(validated_graph, account, allow_unbound=True)
        previous_graph = orchestration.draft_graph or {"nodes": [], "edges": []}
        diff = self.diff_graphs(previous_graph, validated_graph)
        binding_changes = self._build_multi_agent_binding_changes(previous_graph, validated_graph)
        replacements = [
            change
            for change in binding_changes
            if change["previous_chat_service_id"] and change["next_chat_service_id"]
        ]
        return {
            "proposed_graph": validated_graph,
            "diff": diff,
            "change_summary": self._summarize_diff(diff),
            "binding_changes": binding_changes,
            "requires_confirmation": bool(replacements),
        }

    def update_multi_agent_orchestration_draft_graph(
            self,
            orchestration_id: UUID,
            draft_graph: dict[str, Any],
            account: Account,
            confirm_binding_replacement: bool = False,
    ) -> tuple[MultiAgentOrchestration, WorkflowGraphVersion | None, dict[str, Any]]:
        """保存多 Agent 编排草稿图，并按模式执行结构约束。"""
        orchestration = self.get_multi_agent_orchestration(orchestration_id, account)
        preview = self.preview_multi_agent_orchestration_draft_graph(
            orchestration_id,
            draft_graph,
            account,
        )
        if preview["requires_confirmation"] and not confirm_binding_replacement:
            raise ValidateErrorException(
                "替换 Agent 绑定的对话服务前必须确认 Graph Diff",
                data={
                    "error_type": "multi_agent_binding_replacement_confirmation_required",
                    **preview,
                },
            )
        validated_graph = preview["proposed_graph"]
        previous_graph = orchestration.draft_graph or {"nodes": [], "edges": []}
        changed = self._normalize_graph_for_debug(previous_graph) != self._normalize_graph_for_debug(validated_graph)
        self.update(orchestration, **{
            "draft_graph": validated_graph,
            "status": WorkflowStatus.DRAFT,
        })
        version = None
        if changed:
            version = self.commit_graph_version(
                orchestration,
                account,
                source="manual_edit",
                commit_message=(
                    "替换 Agent 绑定的对话服务"
                    if preview["binding_changes"]
                    else "更新多 Agent 编排草稿"
                ),
                previous_graph=previous_graph,
                next_graph=validated_graph,
                related_context={
                    "resource_type": "multi_agent_orchestration",
                    "mode": orchestration.mode,
                    "binding_changes": preview["binding_changes"],
                },
            )
        self._sync_multi_agent_chat_service_references(
            orchestration,
            account,
            version.id if version else None,
        )
        return orchestration, version, preview

    def run_multi_agent_orchestration(
            self,
            orchestration_id: UUID,
            account: Account,
            inputs: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """用 LangGraph 执行多 Agent 编排的最小可运行版本。"""
        orchestration = self.get_multi_agent_orchestration(orchestration_id, account)
        graph = self._validate_multi_agent_graph(orchestration.mode, orchestration.draft_graph or {})
        task, run_inputs = self._prepare_multi_agent_run_input(graph, inputs or {}, account)
        self._assert_multi_agent_binding_snapshot_integrity(graph, account)
        graph = self._validate_multi_agent_bindings(graph, account, allow_unbound=False)

        graph_version = self._get_latest_graph_version(cast(UUID, orchestration.id), account)
        graph_version_meta = {
            "graph_version_id": str(graph_version.id) if graph_version else None,
            "graph_version_number": graph_version.version_number if graph_version else None,
        }
        runtime_by_node = self._prepare_multi_agent_agent_runtimes(graph, account)

        workflow_result = self.create(WorkflowResult, **{
            "chat_service_id": None,
            "account_id": account.id,
            "workflow_id": orchestration.id,
            "graph": graph,
            "state": {},
            "latency": 0,
            "status": WorkflowResultStatus.RUNNING,
        })

        started_at = time.perf_counter()
        try:
            intent_result = self._evaluate_multi_agent_task_intent(
                orchestration.mode,
                graph,
                task,
                account,
                runtime_by_node=runtime_by_node,
            )
            run_inputs["intent_recognition"] = intent_result
            if intent_result["decision"] == "rejected":
                run_payload = self._build_multi_agent_intent_rejected_payload(
                    orchestration.mode, task, intent_result,
                )
            else:
                run_payload = self._execute_multi_agent_langgraph(
                    orchestration.mode,
                    graph,
                    task,
                    account,
                    runtime_by_node=runtime_by_node,
                )
                run_payload["events"] = [
                    self._multi_agent_intent_trace_event(intent_result),
                    *(run_payload.get("events") or []),
                ]
            latency = time.perf_counter() - started_at
            node_results = run_payload["node_results"]
            result_status = (
                WorkflowResultStatus.REJECTED
                if intent_result["decision"] == "rejected"
                else WorkflowResultStatus.FAILED
                if any(node_result.get("status") == NodeStatus.FAILED.value for node_result in node_results)
                else WorkflowResultStatus.SUCCEEDED
            )
            for position, node_result in enumerate(node_results, start=1):
                self._create_multi_agent_node_debug_record(
                    orchestration=orchestration,
                    account=account,
                    workflow_result_id=workflow_result.id,
                    node_result=node_result,
                    run_inputs=run_inputs,
                    position=position,
                )

            self.update(workflow_result, **{
                "state": {**run_payload, **graph_version_meta, "run_inputs": run_inputs},
                "latency": latency,
                "status": result_status,
            })
            return self._build_multi_agent_trace_payload(
                orchestration=orchestration,
                workflow_result=workflow_result,
                records=None,
                execution_state={**run_payload, **graph_version_meta, "run_inputs": run_inputs},
                latency=latency,
            )
        except Exception as exc:
            latency = time.perf_counter() - started_at
            error = str(exc).strip() or exc.__class__.__name__
            logging.exception(
                "执行多 Agent 编排发生错误, workflow_id=%(workflow_id)s, error=%(error)s",
                {"workflow_id": str(orchestration.id), "error": error},
            )
            self.update(workflow_result, **{
                "state": {"error": error, "events": [], "run_inputs": run_inputs, **graph_version_meta},
                "latency": latency,
                "status": WorkflowResultStatus.FAILED,
            })
            return {
                "workflow_id": str(orchestration.id),
                "workflow_result_id": str(workflow_result.id),
                "mode": orchestration.mode,
                **graph_version_meta,
                "executed_at": self._workflow_result_created_timestamp(workflow_result),
                "status": WorkflowResultStatus.FAILED.value,
                "termination_reason": "error",
                "latency": latency,
                "data_flow": [],
                "agents": [],
                "events": [{
                    "event_type": "error",
                    "status": "failed",
                    "summary": error,
                    "timestamp": int(datetime.now().timestamp()),
                }],
                "final_result": {"error": error},
            }

    def run_multi_agent_orchestration_stream(
            self,
            orchestration_id: UUID,
            account: Account,
            inputs: dict[str, Any] | None = None,
    ) -> Generator[str, None, None]:
        """以 AgentSeek 产品事件实时输出多 Agent 节点状态和中间结果。"""
        orchestration = self.get_multi_agent_orchestration(orchestration_id, account)
        graph = self._validate_multi_agent_graph(orchestration.mode, orchestration.draft_graph or {})
        task, run_inputs = self._prepare_multi_agent_run_input(graph, inputs or {}, account)
        self._assert_multi_agent_binding_snapshot_integrity(graph, account)
        graph = self._validate_multi_agent_bindings(graph, account, allow_unbound=False)

        graph_version = self._get_latest_graph_version(cast(UUID, orchestration.id), account)
        graph_version_meta = {
            "graph_version_id": str(graph_version.id) if graph_version else None,
            "graph_version_number": graph_version.version_number if graph_version else None,
        }
        runtime_by_node = self._prepare_multi_agent_agent_runtimes(graph, account)
        flask_app = current_app._get_current_object()
        account_id = cast(UUID, account.id)
        orchestration_id_value = cast(UUID, orchestration.id)
        mode = str(orchestration.mode)

        def handle_stream() -> Generator[str, None, None]:
            workflow_result = self.create(WorkflowResult, **{
                "chat_service_id": None,
                "account_id": account_id,
                "workflow_id": orchestration_id_value,
                "graph": graph,
                "state": {},
                "latency": 0,
                "status": WorkflowResultStatus.RUNNING,
            })
            started_at = time.perf_counter()
            workflow_result_id = cast(UUID, workflow_result.id)
            event_channel: queue.Queue[tuple[str, Any]] = queue.Queue()
            streamed_events: list[dict[str, Any]] = []
            active_nodes: dict[str, dict[str, Any]] = {}
            last_worker_event_at = started_at

            started_event = AgentSeekMultiAgentEventAdapter.run_started(
                str(workflow_result_id),
                mode,
                graph_version_meta["graph_version_id"],
                graph_version_meta["graph_version_number"],
            )
            yield self._multi_agent_sse(started_event)

            input_config = self._normalize_multi_agent_input_config(graph.get("input_config"))
            if input_config["intent_enabled"]:
                intent_gate_node = self._select_multi_agent_intent_gate_node(mode, graph)
                yield self._multi_agent_sse(
                    AgentSeekMultiAgentEventAdapter.intent_check_started(
                        mode,
                        input_config["intent_description"],
                        str((intent_gate_node or {}).get("id") or ""),
                        str((intent_gate_node or {}).get("title") or "入口 Agent"),
                    )
                )

            intent_result = self._evaluate_multi_agent_task_intent(
                mode,
                graph,
                task,
                account,
                runtime_by_node=runtime_by_node,
            )
            run_inputs["intent_recognition"] = intent_result
            intent_event = AgentSeekMultiAgentEventAdapter.intent_checked(mode, intent_result)
            yield self._multi_agent_sse(intent_event)
            if intent_result["decision"] == "rejected":
                latency = time.perf_counter() - started_at
                run_payload = self._build_multi_agent_intent_rejected_payload(
                    mode, task, intent_result,
                )
                execution_state = {**run_payload, **graph_version_meta, "run_inputs": run_inputs}
                self.update(workflow_result, **{
                    "state": execution_state,
                    "latency": latency,
                    "status": WorkflowResultStatus.REJECTED,
                })
                trace = self._build_multi_agent_trace_payload(
                    orchestration=orchestration,
                    workflow_result=workflow_result,
                    records=None,
                    execution_state=execution_state,
                    latency=latency,
                )
                yield self._multi_agent_sse(AgentSeekMultiAgentEventAdapter.run_completed(trace))
                return

            def emit_event(event: dict[str, Any]) -> None:
                event_channel.put(("event", event))

            def execute() -> None:
                try:
                    with flask_app.app_context():
                        payload = self._execute_multi_agent_langgraph(
                            mode,
                            graph,
                            task,
                            account,
                            runtime_by_node=runtime_by_node,
                            event_sink=emit_event,
                        )
                        payload["events"] = [
                            self._multi_agent_intent_trace_event(intent_result),
                            *(payload.get("events") or []),
                        ]
                    event_channel.put(("result", payload))
                except Exception as exc:
                    event_channel.put(("error", {
                        "exception": exc,
                        "traceback": traceback.format_exc(),
                    }))

            threading.Thread(
                target=execute,
                name=f"multi-agent-run-{workflow_result_id}",
                daemon=True,
            ).start()

            while True:
                try:
                    item_type, payload = event_channel.get(timeout=MULTI_AGENT_STREAM_HEARTBEAT_SECONDS)
                except queue.Empty:
                    silence_seconds = time.perf_counter() - last_worker_event_at
                    if silence_seconds < MULTI_AGENT_STREAM_SILENCE_TIMEOUT_SECONDS:
                        for active_node in active_nodes.values():
                            waiting_event = AgentSeekMultiAgentEventAdapter.agent_waiting(mode, active_node)
                            streamed_events.append(waiting_event)
                            yield self._multi_agent_sse(waiting_event)
                        continue

                    latency = time.perf_counter() - started_at
                    error = "Agent 连续 600 秒未返回任何内部事件，已终止本次编排运行"
                    timeout_events = [
                        *streamed_events,
                        *[
                            AgentSeekMultiAgentEventAdapter.agent_waiting(mode, node)
                            for node in active_nodes.values()
                        ],
                    ]
                    self.update(workflow_result, **{
                        "state": {
                            "error": error,
                            "events": timeout_events,
                            "run_inputs": run_inputs,
                            **graph_version_meta,
                        },
                        "latency": latency,
                        "status": WorkflowResultStatus.FAILED,
                    })
                    trace = {
                        "workflow_id": str(orchestration_id_value),
                        "workflow_result_id": str(workflow_result_id),
                        "mode": mode,
                        **graph_version_meta,
                        "executed_at": self._workflow_result_created_timestamp(workflow_result),
                        "status": WorkflowResultStatus.FAILED.value,
                        "termination_reason": "stream_silence_timeout",
                        "latency": latency,
                        "data_flow": [],
                        "agents": [],
                        "events": timeout_events,
                        "final_result": {"error": error},
                    }
                    yield self._multi_agent_sse(
                        AgentSeekMultiAgentEventAdapter.run_failed(
                            str(workflow_result_id), mode, error, trace,
                        )
                    )
                    break

                last_worker_event_at = time.perf_counter()
                if item_type == "event":
                    event = cast(dict[str, Any], payload)
                    node_id = str(event.get("node_id") or "")
                    if event.get("event") == "node_started" and node_id:
                        active_nodes[node_id] = {
                            "id": node_id,
                            "title": str(event.get("node_title") or "Agent"),
                            "node_type": str(event.get("node_type") or "agent"),
                        }
                    elif event.get("event") == "node_completed" and node_id:
                        active_nodes.pop(node_id, None)
                    streamed_events.append(event)
                    yield self._multi_agent_sse(event)
                    continue

                latency = time.perf_counter() - started_at
                if item_type == "result":
                    run_payload = cast(dict[str, Any], payload)
                    # 过程事件需与最终结果一起持久化：刷新页面后仍能解释 Agent 当时是
                    # 在等模型、调用工具，还是已在内部报错，不能只留下“运行中”。
                    run_payload["events"] = [
                        *streamed_events,
                        *(run_payload.get("events") or []),
                    ]
                    node_results = run_payload["node_results"]
                    result_status = (
                        WorkflowResultStatus.FAILED
                        if any(item.get("status") == NodeStatus.FAILED.value for item in node_results)
                        else WorkflowResultStatus.SUCCEEDED
                    )
                    for position, node_result in enumerate(node_results, start=1):
                        self._create_multi_agent_node_debug_record(
                            orchestration=orchestration,
                            account=account,
                            workflow_result_id=workflow_result_id,
                            node_result=node_result,
                            run_inputs=run_inputs,
                            position=position,
                        )
                    execution_state = {**run_payload, **graph_version_meta, "run_inputs": run_inputs}
                    self.update(workflow_result, **{
                        "state": execution_state,
                        "latency": latency,
                        "status": result_status,
                    })
                    trace = self._build_multi_agent_trace_payload(
                        orchestration=orchestration,
                        workflow_result=workflow_result,
                        records=None,
                        execution_state=execution_state,
                        latency=latency,
                    )
                    yield self._multi_agent_sse(
                        AgentSeekMultiAgentEventAdapter.run_completed(trace)
                    )
                    break

                error_payload = cast(dict[str, Any], payload)
                exc = cast(Exception, error_payload["exception"])
                error = str(exc).strip() or exc.__class__.__name__
                logging.error(
                    "执行多 Agent 流式编排发生错误, workflow_id=%(workflow_id)s, error=%(error)s\n%(traceback)s",
                    {
                        "workflow_id": str(orchestration_id_value),
                        "error": error,
                        "traceback": error_payload.get("traceback") or "",
                    },
                )
                self.update(workflow_result, **{
                    "state": {"error": error, "events": streamed_events, "run_inputs": run_inputs, **graph_version_meta},
                    "latency": latency,
                    "status": WorkflowResultStatus.FAILED,
                })
                trace = {
                    "workflow_id": str(orchestration_id_value),
                    "workflow_result_id": str(workflow_result_id),
                    "mode": mode,
                    **graph_version_meta,
                    "executed_at": self._workflow_result_created_timestamp(workflow_result),
                    "status": WorkflowResultStatus.FAILED.value,
                    "termination_reason": "error",
                    "latency": latency,
                    "data_flow": [],
                    "agents": [],
                    "events": streamed_events,
                    "final_result": {"error": error},
                }
                yield self._multi_agent_sse(
                    AgentSeekMultiAgentEventAdapter.run_failed(
                        str(workflow_result_id), mode, error, trace,
                    )
                )
                break

        return handle_stream()

    @staticmethod
    def _multi_agent_sse(event: dict[str, Any]) -> str:
        return f"event: multi_agent\ndata:{json_dumps_safe(event, ensure_ascii=False)}\n\n"

    @staticmethod
    def _extract_multi_agent_task(run_inputs: dict[str, Any]) -> str:
        """读取用户提交的文本任务；不再以演示文案兜底。"""
        for field in ("task", "query", "topic"):
            value = run_inputs.get(field)
            if value is None:
                continue
            task = str(value).strip()
            if task:
                return task
        return ""

    @staticmethod
    def _normalize_multi_agent_input_config(input_config: Any) -> dict[str, Any]:
        """把编排保存的唯一任务入口配置收敛成稳定运行契约。"""
        raw = input_config if isinstance(input_config, dict) else {}
        normalized = {
            "title": str(raw.get("title") or "任务目标 / Topic").strip(),
            "description": str(raw.get("description") or "").strip(),
            "placeholder": str(raw.get("placeholder") or "").strip(),
            "instruction": str(raw.get("instruction") or "").strip(),
            "task_required": bool(raw.get("task_required", True)),
            "document_enabled": bool(raw.get("document_enabled", True)),
            "document_required": bool(raw.get("document_required", False)),
            # 多 Agent 编排默认必须先确认任务范围；只有用户显式保存 false
            # 时才允许跳过。这样历史草稿中缺少该字段不会退化成通用 Agent。
            "intent_enabled": bool(raw.get("intent_enabled", True)),
            "intent_description": str(raw.get("intent_description") or "").strip(),
            "intent_rejection_message": str(
                raw.get("intent_rejection_message")
                or "本次任务与当前多 Agent 编排的适用范围不匹配，未启动任何 Agent。"
            ).strip(),
        }
        if normalized["document_required"]:
            normalized["document_enabled"] = True
        if not normalized["task_required"] and not normalized["instruction"]:
            raise ValidateErrorException("任务入口未要求文本时，必须配置附件处理说明")
        if normalized["intent_enabled"] and not normalized["intent_description"]:
            raise ValidateErrorException("启用意图识别时，必须填写该编排可处理任务的描述")
        return normalized

    def _prepare_multi_agent_run_input(
            self,
            graph: dict[str, Any],
            raw_inputs: dict[str, Any],
            account: Account,
    ) -> tuple[str, dict[str, Any]]:
        """解析文本和已上传文档，作为所有 Agent 共用的初始运行状态。"""
        if not isinstance(raw_inputs, dict):
            raise ValidateErrorException("运行输入格式错误")
        mode = str(graph.get("mode") or "workflow")
        raw_input_config = graph.get("input_config")
        input_config = self._normalize_multi_agent_input_config({
            **self._template_multi_agent_input_config(mode),
            **(raw_input_config if isinstance(raw_input_config, dict) else {}),
        })
        task = self._extract_multi_agent_task(raw_inputs)
        raw_attachments = raw_inputs.get("attachments") or []
        if not isinstance(raw_attachments, list):
            raise ValidateErrorException("附件格式错误")
        if raw_attachments and not input_config["document_enabled"]:
            raise ValidateErrorException("当前任务入口未开启文档上传")
        if input_config["document_required"] and not raw_attachments:
            raise ValidateErrorException("请上传任务所需的文档附件")
        if input_config["task_required"] and not task:
            raise ValidateErrorException("运行输入不能为空，请提供 task、query 或 topic")

        attachments: list[dict[str, Any]] = []
        for index, raw_attachment in enumerate(raw_attachments, start=1):
            if not isinstance(raw_attachment, dict):
                raise ValidateErrorException("附件格式错误")
            file_key = str(raw_attachment.get("file_key") or raw_attachment.get("key") or "").strip()
            if not file_key:
                raise ValidateErrorException("附件缺少 file_key")
            upload_file = self.db.session.query(UploadFile).filter(
                UploadFile.key == file_key,
                UploadFile.account_id == account.id,
            ).one_or_none()
            if not upload_file:
                raise NotFoundException("上传文件不存在或无权访问")
            try:
                text = self.file_extractor.load(upload_file, return_text=True, is_unstructured=False)
            except Exception:
                logging.warning("多 Agent 文档首次解析失败，改用通用解析器", exc_info=True)
                text = self.file_extractor.load(upload_file, return_text=True, is_unstructured=True)
            text = str(text or "").strip()
            if not text:
                raise ValidateErrorException(f"附件[{upload_file.name}]未识别到可用文本")
            attachments.append({
                "id": str(upload_file.id),
                "file_key": upload_file.key,
                "name": upload_file.name,
                "extension": upload_file.extension,
                "mime_type": upload_file.mime_type,
                "text": text,
                "position": index,
            })

        if not task:
            task = input_config["instruction"]
        if not task:
            raise ValidateErrorException("运行输入不能为空，请提供任务说明或已配置的附件处理说明")
        attachment_context = "\n\n".join(
            f"【附件 {item['position']}：{item['name']}】\n{item['text']}"
            for item in attachments
        )
        effective_task = task if not attachment_context else f"{task}\n\n以下是本次任务的已解析附件全文：\n{attachment_context}"
        return effective_task, {
            "task": self._extract_multi_agent_task(raw_inputs),
            "attachments": attachments,
            "input_config": input_config,
        }

    @staticmethod
    def _select_multi_agent_intent_gate_node(mode: str, graph: dict[str, Any]) -> dict[str, Any] | None:
        """选择模式的入口责任 Agent 来做一次轻量任务适配检查。

        这是一次对已绑定服务的只读调用，不复制或修改任何对话服务配置；业务图中的
        Agent 只有在检查通过后才会开始执行。
        """
        agent_nodes = [
            node for node in graph.get("nodes", [])
            if isinstance(node, dict) and node.get("node_type") == "agent"
        ]
        if not agent_nodes:
            return None
        expected_role = {
            "supervisor": "supervisor",
            "hierarchical": "supervisor",
            "swarm": "entry",
        }.get(mode)
        if expected_role:
            return next(
                (
                    node for node in agent_nodes
                    if str(node.get("agent_role") or node.get("agent_kind") or "") == expected_role
                ),
                agent_nodes[0],
            )
        return agent_nodes[0]

    @staticmethod
    def _describe_multi_agent_intent_capability_chain(graph: dict[str, Any]) -> str:
        """提取当前图中已定义角色的交付职责，作为任务范围文本的交叉校验。"""
        responsibilities: list[str] = []
        for node in graph.get("nodes", []):
            if not isinstance(node, dict) or node.get("node_type") != "agent":
                continue
            title = str(node.get("title") or "Agent").strip()
            role = str(node.get("agent_role") or node.get("agent_kind") or "agent").strip()
            responsibility = str(node.get("agent_goal") or node.get("description") or "").strip()
            if responsibility:
                responsibilities.append(f"- {title}（{role}）：{responsibility[:500]}")
        return "\n".join(responsibilities) or "- 未配置可用于交叉校验的 Agent 职责。"

    @staticmethod
    def _parse_multi_agent_intent_decision(answer: str) -> tuple[str, str]:
        """只接受明确的通过/拒绝结论，避免将模糊闲聊误认为适合执行。"""
        text = str(answer or "").strip()
        decision_match = re.search(
            r"(?:INTENT_DECISION|意图结论|任务结论)\s*[:：]\s*"
            r"(ACCEPT|REJECT|通过|拒绝)",
            text,
            flags=re.IGNORECASE,
        )
        if not decision_match:
            return "rejected", "意图识别未返回明确的 ACCEPT 或 REJECT 结论，为避免无效等待，本次未启动 Agent。"
        decision_value = decision_match.group(1).upper()
        decision = "accepted" if decision_value in {"ACCEPT", "通过"} else "rejected"
        reason_match = re.search(r"(?:REASON|原因|理由)\s*[:：]\s*(.+)", text, flags=re.IGNORECASE)
        reason = reason_match.group(1).strip() if reason_match else ""
        if not reason:
            reason = "任务符合当前编排的适用范围。" if decision == "accepted" else "任务与当前编排的适用范围不匹配。"
        return decision, reason

    def _evaluate_multi_agent_task_intent(
            self,
            mode: str,
            graph: dict[str, Any],
            task: str,
            account: Account,
            *,
            runtime_by_node: dict[str, dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """在业务 Agent 派发前判断任务是否适配当前编排。

        配置来自编排的任务入口，而非 Agent 内部的提示词。检查使用该模式的入口
        已绑定服务，结果会写入运行输入与事件轨迹，方便人工回看。
        """
        raw_input_config = graph.get("input_config")
        input_config = self._normalize_multi_agent_input_config({
            **self._template_multi_agent_input_config(mode),
            **(raw_input_config if isinstance(raw_input_config, dict) else {}),
        })
        if not input_config["intent_enabled"]:
            return {
                "enabled": False,
                "decision": "skipped",
                "reason": "当前编排未启用任务意图识别。",
                "description": "",
                "agent_id": "",
                "agent_title": "",
                "answer": "",
                "latency": 0,
            }

        node = self._select_multi_agent_intent_gate_node(mode, graph)
        if not node:
            return {
                "enabled": True,
                "decision": "rejected",
                "reason": "当前编排没有可用于意图识别的入口 Agent，未启动业务执行。",
                "description": input_config["intent_description"],
                "agent_id": "",
                "agent_title": "",
                "answer": "",
                "latency": 0,
            }

        node_id = str(node.get("id") or "")
        title = str(node.get("title") or "入口 Agent")
        capability_chain = self._describe_multi_agent_intent_capability_chain(graph)
        query = (
            "你现在只负责本次多 Agent 编排的任务适配性检查，不要执行用户任务、不要调用工具、"
            "不要生成业务交付物。\n\n"
            f"当前编排可处理任务的描述：\n{input_config['intent_description']}\n\n"
            f"当前编排中各 Agent 的实际职责链：\n{capability_chain}\n\n"
            f"用户本次任务：\n<task>\n{task}\n</task>\n\n"
            "判断规则：\n"
            "1. 可处理任务描述是用户可编辑的主要约束；任务必须与其业务目标和交付目标一致。\n"
            "2. 同时核对任务能否由上述职责链完整交付，不能因为只有某一个 Agent 可做就通过。\n"
            "3. 若任务范围文本与职责链存在明显冲突（例如范围写事件演练，但职责链是上市调研和试点决策），"
            "而用户任务完整匹配职责链，则 ACCEPT，并在原因中明确提示“职责链与任务范围描述不一致，需要复核配置”。\n"
            "4. 不得因为任务中出现泛化词（例如 AI、调研、报告）就接受不相关任务。\n\n"
            "请严格使用以下两行格式返回：\n"
            "INTENT_DECISION: ACCEPT 或 REJECT\n"
            "REASON: 一句具体原因"
        )
        started_at = time.perf_counter()
        try:
            prepared_runtime = (runtime_by_node or {}).get(node_id)
            if prepared_runtime:
                result = self.chat_service_service.run_prepared_chat_service_agent_once(
                    prepared_runtime, query,
                )
            else:
                result = self.chat_service_service.run_chat_service_agent_once(
                    node.get("chat_service_id"),
                    account,
                    query,
                    use_debug_memory=False,
                    require_published=True,
                )
            answer = str(result.get("answer") or "").strip()
            error = str(result.get("error") or "").strip()
            if error:
                raise FailException(error)
            decision, reason = self._parse_multi_agent_intent_decision(answer)
        except Exception as exc:
            answer = ""
            decision = "rejected"
            reason = f"任务意图识别服务暂不可用，未启动业务 Agent：{str(exc).strip() or exc.__class__.__name__}"
        latency = time.perf_counter() - started_at
        if decision == "rejected" and input_config["intent_rejection_message"]:
            reason = f"{input_config['intent_rejection_message']} 原因：{reason}"
        return {
            "enabled": True,
            "decision": decision,
            "reason": reason,
            "description": input_config["intent_description"],
            "agent_id": node_id,
            "agent_title": title,
            "capability_chain": capability_chain,
            "answer": answer,
            "latency": latency,
        }

    @staticmethod
    def _multi_agent_intent_trace_event(intent_result: dict[str, Any]) -> dict[str, Any]:
        """把入口判断作为独立事件沉淀，不把它当作某个业务节点的交付物。"""
        decision = str(intent_result.get("decision") or "skipped")
        return {
            "event_type": "intent_checked",
            "status": "succeeded" if decision in {"accepted", "skipped"} else "rejected",
            "source_agent": str(intent_result.get("agent_id") or ""),
            "target_agent": "",
            "summary": str(intent_result.get("reason") or "任务意图检查完成"),
            "latency": float(intent_result.get("latency") or 0),
            "timestamp": int(datetime.now().timestamp()),
            "intent": intent_result,
        }

    def _build_multi_agent_intent_rejected_payload(
            self,
            mode: str,
            task: str,
            intent_result: dict[str, Any],
    ) -> dict[str, Any]:
        """拒绝时保留完整溯源，但不调度任何业务 Agent。"""
        reason = str(intent_result.get("reason") or "任务不适合当前多 Agent 编排。")
        summary = f"未执行本次编排。\n\n{reason}"
        intent_event = self._multi_agent_intent_trace_event(intent_result)
        timestamp = int(datetime.now().timestamp())
        final_output = {
            "mode": mode,
            "task": task,
            "final_agent_id": "",
            "summary": summary,
            "delivery_status": "rejected",
            "delivery_reason": reason,
            "agent_summaries": [],
        }
        return {
            "task": task,
            "mode": mode,
            "events": [
                intent_event,
                {
                    "event_type": "final_output",
                    "status": "rejected",
                    "source_agent": "",
                    "target_agent": "",
                    "summary": summary,
                    "timestamp": timestamp,
                },
                {
                    "event_type": "terminated",
                    "status": "rejected",
                    "source_agent": "",
                    "target_agent": "",
                    "summary": "任务意图不匹配，业务 Agent 未启动。",
                    "timestamp": timestamp,
                },
            ],
            "agent_outputs": {},
            "final_output": final_output,
            "node_results": [],
            "termination_reason": "intent_rejected",
            "active_agent_id": "",
        }

    def get_multi_agent_run_trace(self, orchestration_id: UUID, account: Account) -> dict[str, Any]:
        """聚合最近一次多 Agent 运行轨迹，供运行详情/监控快照展示。"""
        orchestration = self.get_multi_agent_orchestration(orchestration_id, account)
        workflow_result = self.db.session.query(WorkflowResult).filter(
            WorkflowResult.workflow_id == orchestration.id,
            WorkflowResult.account_id == account.id,
        ).order_by(desc(WorkflowResult.created_at)).first()
        if not workflow_result:
            return {
                "workflow_id": str(orchestration.id),
                "mode": orchestration.mode,
                "graph_version_id": None,
                "graph_version_number": None,
                "executed_at": None,
                "status": "not_run",
                "data_flow": [],
                "agents": [],
                "events": [],
                "final_result": {},
            }

        records = self.db.session.query(WorkflowNodeDebugRecord).filter(
            WorkflowNodeDebugRecord.workflow_result_id == workflow_result.id,
            WorkflowNodeDebugRecord.account_id == account.id,
        ).order_by(WorkflowNodeDebugRecord.created_at).all()
        agent_records = [
            record for record in records
            if cast(str, record.node_type) == "agent"
        ]

        execution_state = workflow_result.state if isinstance(workflow_result.state, dict) else {}
        if not execution_state.get("graph_version_id"):
            matched_version = self._find_multi_agent_result_graph_version(
                cast(UUID, orchestration.id),
                account,
                workflow_result,
            )
            if matched_version:
                execution_state = {
                    **execution_state,
                    "graph_version_id": str(matched_version.id),
                    "graph_version_number": matched_version.version_number,
                }
        return self._build_multi_agent_trace_payload(
            orchestration=orchestration,
            workflow_result=workflow_result,
            records=agent_records,
            execution_state=execution_state,
            latency=float(cast(Any, workflow_result.latency) or 0),
        )

    def get_workflow(self, workflow_id: UUID, account: Account) -> Workflow:
        """根据传递的工作流id，获取指定的工作流基础信息"""
        # 1.查询数据库获取工作流基础信息
        workflow = self.get(Workflow, workflow_id)

        # 2.判断工作流是否存在
        if not workflow:
            raise NotFoundException("该工作流不存在，请核实后重试")

        # 3.判断当前账号是否有权限访问该对话式服务
        if workflow.account_id != account.id:
            raise ForbiddenException("当前账号无权限访问该对话式服务，请核实后尝试")

        return workflow

    def delete_workflow(self, workflow_id: UUID, account: Account) -> Workflow:
        """根据传递的工作流id+账号信息，删除指定的工作流"""
        # 1.获取工作流基础信息并校验权限
        workflow = self.get_workflow(workflow_id, account)

        # 2.删除工作流
        self.delete(workflow)

        return workflow

    def update_workflow(self, workflow_id: UUID, account: Account, **kwargs) -> Workflow:
        """根据传递的工作流id+请求更新工作流基础信息"""
        # 1.获取工作流基础信息并校验权限
        workflow = self.get_workflow(workflow_id, account)

        # 2.根据传递的工具调用名字查询是否存在重名工作流
        check_workflow = self.db.session.query(Workflow).filter(
            Workflow.tool_call_name == kwargs.get("tool_call_name", "").strip(),
            Workflow.account_id == account.id,
            Workflow.id != workflow.id,
        ).one_or_none()
        if check_workflow:
            raise ValidateErrorException(f"在当前账号下已创建[{kwargs.get('tool_call_name', '')}]工作流，不支持重名")

        # 3.更新工作流基础信息
        self.update(workflow, **kwargs)

        return workflow

    def get_workflows_with_page(
            self, req: GetWorkflowsWithPageReq, account: Account
    ) -> tuple[list[Workflow], Paginator]:
        """根据传递的信息获取工作流分页列表数据"""
        # 1.构建分页器
        paginator = Paginator(db=self.db, req=req)

        # 2.构建筛选器
        filters = [
            Workflow.account_id == account.id,
            not_(Workflow.tool_call_name.ilike("multi_agent_%")),
        ]
        if req.search_word.data:
            filters.append(Workflow.name.ilike(f"%{req.search_word.data}%"))
        if req.status.data:
            filters.append(Workflow.status == req.status.data)

        # 3.分页查询数据
        workflows = paginator.paginate(
            self.db.session.query(Workflow).filter(*filters).order_by(desc("created_at"))
        )

        return workflows, paginator

    def update_draft_graph(self, workflow_id: UUID, draft_graph: dict[str, Any], account: Account) -> Workflow:
        """根据传递的工作流id+草稿图配置+账号更新工作流的草稿图"""
        # 1.根据传递的id获取工作流并校验权限
        workflow = self.get_workflow(workflow_id, account)

        # 2.Vue Flow 在父子节点拖动、重测量时可能短暂提交缺少容器节点的快照。
        # 子节点仍指向该容器，说明这不是一次完整删除；先从上一次草稿（或已发布图）
        # 恢复容器和它的外层连线，再进入常规校验，避免损坏草稿覆盖正确数据。
        next_graph = deepcopy(draft_graph) if isinstance(draft_graph, dict) else {
            "nodes": [],
            "edges": [],
        }
        self._restore_missing_container_hierarchy(
            next_graph,
            workflow.draft_graph or {},
            workflow.graph or {},
        )

        # 3.校验传递的草稿图配置，因为有可能边有可能还未建立，所以需要校验关联的数据
        # 草稿保存只负责保存当前画布快照。节点可以尚未连线，连线也可能仍处于
        # 编辑中的中间态；完整性、可达性和工具绑定统一在运行/发布时校验。
        validate_draft_graph = self._validate_graph(workflow_id, next_graph, account)

        # 4.更新工作流草稿图配置；仅布局位置变化不影响运行逻辑，因此保留调试通过状态
        previous_graph = workflow.draft_graph or {"nodes": [], "edges": []}
        self._preserve_container_child_ownership(previous_graph, validate_draft_graph)
        is_debug_sensitive_changed = self._is_debug_sensitive_graph_changed(
            previous_graph,
            validate_draft_graph,
        )
        self.update(workflow, **{
            "draft_graph": validate_draft_graph,
            "is_debug_passed": bool(workflow.is_debug_passed) and not is_debug_sensitive_changed,
        })
        if is_debug_sensitive_changed:
            self.commit_graph_version(
                workflow,
                account,
                source="manual_edit",
                commit_message="更新工作流草稿图",
                previous_graph=previous_graph,
                next_graph=validate_draft_graph,
            )

        return workflow

    @staticmethod
    def _restore_missing_container_hierarchy(
            target_graph: dict[str, Any],
            *fallback_graphs: dict[str, Any],
    ) -> set[str]:
        """Restore omitted loop/iteration owners that still have referenced children.

        A container is considered omitted rather than deleted only when at least one
        submitted child still references its id. The owner and its persisted outer
        edges are copied from the newest available fallback graph. Complete deletes,
        where the owner and all of its children disappear together, remain untouched.
        """
        container_types = {NodeType.LOOP_CONTAINER, NodeType.ITERATION_CONTAINER}
        target_nodes = target_graph.setdefault("nodes", [])
        target_edges = target_graph.setdefault("edges", [])
        if not isinstance(target_nodes, list) or not isinstance(target_edges, list):
            return set()

        target_node_ids = {
            str(node.get("id"))
            for node in target_nodes
            if isinstance(node, dict) and node.get("id")
        }
        fallback_nodes: dict[str, dict[str, Any]] = {}
        fallback_parent_by_child_id: dict[str, str] = {}
        fallback_edges: list[dict[str, Any]] = []
        for graph in fallback_graphs:
            if not isinstance(graph, dict):
                continue
            for node in graph.get("nodes", []):
                if not isinstance(node, dict) or not node.get("id"):
                    continue
                node_id = str(node["id"])
                if node_id not in fallback_nodes and node.get("node_type") in container_types:
                    fallback_nodes[node_id] = node
                if node_id not in fallback_parent_by_child_id and node.get("parent_id"):
                    fallback_parent_by_child_id[node_id] = str(node["parent_id"])
            fallback_edges.extend(
                edge for edge in graph.get("edges", []) if isinstance(edge, dict)
            )

        referenced_parent_ids = {
            str(node.get("parent_id"))
            for node in target_nodes
            if isinstance(node, dict) and node.get("parent_id")
        }
        # 同一个瞬时快照也可能同时漏掉 body/owner，并把 child.parent_id 清空。
        # 只对仍存在的同一子节点采用上一版归属，完整删除父子节点不会命中。
        referenced_parent_ids.update(
            fallback_parent_by_child_id[str(node["id"])]
            for node in target_nodes
            if isinstance(node, dict)
            and node.get("id")
            and not node.get("parent_id")
            and str(node["id"]) in fallback_parent_by_child_id
        )
        missing_parent_ids = referenced_parent_ids - target_node_ids
        if not missing_parent_ids:
            return set()

        restored_ids = set(missing_parent_ids & fallback_nodes.keys())
        if not restored_ids:
            return set()

        target_nodes.extend(deepcopy(fallback_nodes[node_id]) for node_id in restored_ids)
        target_node_ids.update(restored_ids)

        target_edge_ids = {
            str(edge.get("id"))
            for edge in target_edges
            if isinstance(edge, dict) and edge.get("id")
        }
        target_edge_connections = {
            (str(edge.get("source")), str(edge.get("source_handle_id") or ""), str(edge.get("target")))
            for edge in target_edges
            if isinstance(edge, dict)
        }
        for edge in fallback_edges:
            source = str(edge.get("source") or "")
            target = str(edge.get("target") or "")
            connection = (source, str(edge.get("source_handle_id") or ""), target)
            if (
                    not ({source, target} & restored_ids)
                    or source not in target_node_ids
                    or target not in target_node_ids
                    or (edge.get("id") and str(edge["id"]) in target_edge_ids)
                    or connection in target_edge_connections
            ):
                continue
            target_edges.append(deepcopy(edge))
            if edge.get("id"):
                target_edge_ids.add(str(edge["id"]))
            target_edge_connections.add(connection)

        return restored_ids

    @staticmethod
    def _preserve_container_child_ownership(
            previous_graph: dict[str, Any],
            next_graph: dict[str, Any],
    ) -> None:
        """Prevent a transient canvas update from flattening loop/iteration children.

        The editor projects each persisted container into an additional local body
        node. During Vue Flow remounts a short-lived update can omit that body and
        therefore send an existing child with ``parent_id=None``. A child is not
        allowed to leave a container by this transient state, so retain its prior
        ownership when the same container still exists in the submitted graph.
        """
        previous_nodes = {
            str(node.get("id")): node
            for node in previous_graph.get("nodes", [])
            if isinstance(node, dict) and node.get("id")
        }
        current_container_ids = {
            str(node.get("id"))
            for node in next_graph.get("nodes", [])
            if isinstance(node, dict)
            and node.get("id")
            and node.get("node_type") in {NodeType.LOOP_CONTAINER, NodeType.ITERATION_CONTAINER}
        }
        for node in next_graph.get("nodes", []):
            if not isinstance(node, dict) or node.get("parent_id"):
                continue
            previous_node = previous_nodes.get(str(node.get("id")))
            previous_parent_id = str((previous_node or {}).get("parent_id") or "")
            if previous_parent_id and previous_parent_id in current_container_ids:
                node["parent_id"] = previous_parent_id

    def get_graph(self, workflow_id: UUID, account: Account) -> dict[str, Any]:
        """根据传递的工作流id+账号信息，获取指定工作流的已发布配置信息"""
        # 1.根据传递的id获取工作流并校验权限
        workflow = self.get_workflow(workflow_id, account)

        # 2.检查工作流是否已发布，未发布则抛出错误
        if workflow.status != WorkflowStatus.PUBLISHED or not workflow.graph:
            raise FailException("该工作流尚未发布，无法获取已发布的图配置")

        # 3.获取已发布的图配置
        graph = workflow.graph

        # 4.校验并扩展图配置
        validate_graph = self._validate_graph(workflow_id, graph, account)
        logging.info(f"[get_graph] Validated graph for workflow {workflow_id}")

        # 5.循环遍历节点信息，为工具节点/知识库节点附加元数据
        for node in validate_graph["nodes"]:
            if node.get("node_type") == NodeType.TOOL:
                # 判断工具的类型执行不同的操作
                if node.get("tool_type") == "builtin_tool":
                    # 节点类型为工具，则附加工具的名称、图标、参数等额外信息
                    provider = self.builtin_provider_manager.get_provider(node.get("provider_id"))
                    if not provider:
                        continue

                    # 获取提供者下的工具实体，并检测是否存在
                    tool_entity = provider.get_tool_entity(node.get("tool_id"))
                    if not tool_entity:
                        continue

                    # 判断工具的params和草稿中的params是否一致，如果不一致则全部重置为默认值
                    param_keys = set([param.name for param in tool_entity.params])
                    params = node.get("params")
                    if not params or not isinstance(params, dict) or set(params.keys()) != param_keys:
                        params = {
                            param.name: param.default
                            for param in tool_entity.params
                            if param.default is not None
                        }

                    # 数据校验成功附加展示信息
                    provider_entity = provider.provider_entity
                    node["meta"] = {
                        "type": "builtin_tool",
                        "provider": {
                            "id": provider_entity.name,
                            "name": provider_entity.name,
                            "label": provider_entity.label,
                            "icon": "",
                            "description": provider_entity.description,
                        },
                        "tool": {
                            "id": tool_entity.name,
                            "name": tool_entity.name,
                            "label": tool_entity.label,
                            "description": tool_entity.description,
                            "params": params,
                        }
                    }
                elif node.get("tool_type") == "provider_tool":
                    provider_id = node.get("provider_id")
                    tool_id = node.get("tool_id")
                    # 草稿允许工具节点先落画布、后绑定工具。空字符串或未完成的
                    # UUID 不能直接交给 SQLAlchemy 的 UUID 类型处理，否则读取草稿
                    # 会在数据库绑定参数阶段抛出 500。
                    if not self._is_valid_uuid(provider_id) or not self._is_valid_uuid(tool_id):
                        node["meta"] = self._empty_tool_meta("provider_tool")
                        continue

                    tool_record = self.db.session.query(Tool).filter(
                        Tool.id == tool_id,
                        Tool.provider_id == provider_id,
                        Tool.account_id == account.id,
                        Tool.enabled.is_(True),
                        Tool.status == "active",
                    ).one_or_none()
                    if not tool_record:
                        continue

                    provider = tool_record.provider
                    node["meta"] = {
                        "type": "provider_tool",
                        "provider": {
                            "id": str(provider.id),
                            "name": provider.name,
                            "label": provider.name,
                            "icon": "",
                            "description": provider.description,
                            "source_type": provider.source_type,
                        },
                        "tool": {
                            "id": str(tool_record.id),
                            "name": tool_record.name,
                            "label": tool_record.name,
                            "description": tool_record.description,
                            "params": {},
                        },
                    }
                else:
                    node["meta"] = {
                        "type": "provider_tool",
                        "provider": {
                            "id": "",
                            "name": "",
                            "label": "",
                            "icon": "",
                            "description": "",
                        },
                        "tool": {
                            "id": "",
                            "name": "",
                            "label": "",
                            "description": "",
                            "params": {},
                        },
                    }
            elif node.get("node_type") == NodeType.DATASET_RETRIEVAL:
                # 节点类型为知识库检索，需要附加知识库的名称、图标等信息
                datasets = self.db.session.query(Dataset).filter(
                    Dataset.id.in_(node.get("dataset_ids", [])),
                    Dataset.account_id == account.id,
                ).all()
                datasets = datasets[:5]
                node["dataset_ids"] = [str(dataset.id) for dataset in datasets]
                node["meta"] = {
                    "datasets": [{
                        "id": dataset.id,
                        "name": dataset.name,
                        "icon": dataset.icon,
                        "description": dataset.description,
                    } for dataset in datasets]
                }
            # 检查迭代节点工作流配置
            elif node.get("node_type") == NodeType.ITERATION:
                workflows = self.db.session.query(Workflow).filter(
                    Workflow.id.in_(node.get("workflow_ids", [])),
                    Workflow.account_id == account.id,
                    Workflow.status == WorkflowStatus.PUBLISHED,
                ).all()
                workflows = workflows[:1]
                node["workflow_ids"] = [str(workflow.id) for workflow in workflows]
                node["meta"] = {
                    "workflows": [{
                        "id": workflow.id,
                        "name": workflow.name,
                        "icon": workflow.icon,
                        "description": workflow.description,
                    } for workflow in workflows]
                }
            # 检查循环节点工作流配置
            elif node.get("node_type") == NodeType.LOOP:
                workflows = self.db.session.query(Workflow).filter(
                    Workflow.id.in_(node.get("workflow_ids", [])),
                    Workflow.account_id == account.id,
                    Workflow.status == WorkflowStatus.PUBLISHED,
                ).all()
                workflows = workflows[:1]
                node["workflow_ids"] = [str(workflow.id) for workflow in workflows]
                node["meta"] = {
                    "workflows": [{
                        "id": workflow.id,
                        "name": workflow.name,
                        "icon": workflow.icon,
                        "description": workflow.description,
                    } for workflow in workflows]
                }
                # 确保基本字段存在
                if "termination_conditions" not in node:
                    node["termination_conditions"] = []
                if "max_loops" not in node:
                    node["max_loops"] = 100

        return validate_graph

    def get_draft_graph(self, workflow_id: UUID, account: Account) -> dict[str, Any]:
        """根据传递的工作流id+账号信息，获取指定工作流的草稿配置信息"""
        # 1.根据传递的id获取工作流并校验权限
        workflow = self.get_workflow(workflow_id, account)

        # 2.补齐历史空草稿。开始/结束是工作流的必备边界，空画布会让用户
        # 误以为已有编排丢失；只处理完全没有节点的记录，不触碰已有节点。
        draft_graph = deepcopy(workflow.draft_graph)
        restored_container_ids: set[str] = set()
        if needs_default_workflow_draft_graph(draft_graph):
            draft_graph = build_default_workflow_draft_graph()
            self.update(workflow, **{
                "draft_graph": draft_graph,
                "is_debug_passed": False,
            })
        else:
            # 修复已经被历史瞬时快照破坏的草稿：发布图仍保留相同容器 id 时，
            # 按子节点 parent_id 恢复容器与外层连线，并将修复结果写回草稿。
            restored_container_ids = self._restore_missing_container_hierarchy(
                draft_graph,
                workflow.graph or {},
            )
            if restored_container_ids:
                logging.warning(
                    "[get_draft_graph] Restored missing container nodes for workflow %s: %s",
                    workflow_id,
                    sorted(restored_container_ids),
                )
        logging.info(f"[get_draft_graph] Raw draft_graph from DB for workflow {workflow_id}: {draft_graph}")
        validate_draft_graph = self._validate_graph(workflow_id, draft_graph, account)
        logging.info(f"[get_draft_graph] Validated draft_graph for workflow {workflow_id}: {validate_draft_graph}")
        if restored_container_ids:
            self.update(workflow, **{"draft_graph": validate_draft_graph})

        # 3.循环遍历节点信息，为工具节点/知识库节点附加元数据
        for node in validate_draft_graph["nodes"]:
            if node.get("node_type") == NodeType.TOOL:
                # 4.判断工具的类型执行不同的操作
                if node.get("tool_type") == "builtin_tool":
                    # 5.节点类型为工具，则附加工具的名称、图标、参数等额外信息
                    provider = self.builtin_provider_manager.get_provider(node.get("provider_id"))
                    if not provider:
                        continue

                    # 6.获取提供者下的工具实体，并检测是否存在
                    tool_entity = provider.get_tool_entity(node.get("tool_id"))
                    if not tool_entity:
                        continue

                    # 7.判断工具的params和草稿中的params是否一致，如果不一致则全部重置为默认值（或者考虑删除这个工具的引用）
                    param_keys = set([param.name for param in tool_entity.params])
                    params = node.get("params")
                    if set(params.keys()) - param_keys:
                        params = {
                            param.name: param.default
                            for param in tool_entity.params
                            if param.default is not None
                        }

                    # 8.数据校验成功附加展示信息
                    provider_entity = provider.provider_entity
                    node["meta"] = {
                        "type": "builtin_tool",
                        "provider": {
                            "id": provider_entity.name,
                            "name": provider_entity.name,
                            "label": provider_entity.label,
                            "icon": "",
                            "description": provider_entity.description,
                        },
                        "tool": {
                            "id": tool_entity.name,
                            "name": tool_entity.name,
                            "label": tool_entity.label,
                            "description": tool_entity.description,
                            "params": params,
                        }
                    }
                elif node.get("tool_type") == "provider_tool":
                    provider_id = node.get("provider_id")
                    tool_id = node.get("tool_id")
                    if not self._is_valid_uuid(provider_id) or not self._is_valid_uuid(tool_id):
                        node["meta"] = self._empty_tool_meta("provider_tool")
                        continue

                    tool_record = self.db.session.query(Tool).filter(
                        Tool.id == tool_id,
                        Tool.provider_id == provider_id,
                        Tool.account_id == account.id,
                        Tool.enabled.is_(True),
                        Tool.status == "active",
                    ).one_or_none()
                    if not tool_record:
                        continue

                    provider = tool_record.provider
                    node["meta"] = {
                        "type": "provider_tool",
                        "provider": {
                            "id": str(provider.id),
                            "name": provider.name,
                            "label": provider.name,
                            "icon": "",
                            "description": provider.description,
                            "source_type": provider.source_type,
                        },
                        "tool": {
                            "id": str(tool_record.id),
                            "name": tool_record.name,
                            "label": tool_record.name,
                            "description": tool_record.description,
                            "params": {},
                        },
                    }
                else:
                    node["meta"] = {
                        "type": "provider_tool",
                        "provider": {
                            "id": "",
                            "name": "",
                            "label": "",
                            "icon": "",
                            "description": "",
                        },
                        "tool": {
                            "id": "",
                            "name": "",
                            "label": "",
                            "description": "",
                            "params": {},
                        },
                    }
            elif node.get("node_type") == NodeType.DATASET_RETRIEVAL:
                # 5.节点类型为知识库检索，需要附加知识库的名称、图标等信息
                datasets = self.db.session.query(Dataset).filter(
                    Dataset.id.in_(node.get("dataset_ids", [])),
                    Dataset.account_id == account.id,
                ).all()
                datasets = datasets[:5]
                node["dataset_ids"] = [str(dataset.id) for dataset in datasets]
                node["meta"] = {
                    "datasets": [{
                        "id": dataset.id,
                        "name": dataset.name,
                        "icon": dataset.icon,
                        "description": dataset.description,
                    } for dataset in datasets]
                }
                # 6.[功能升级] 检查迭代节点工作流配置
            elif node.get("node_type") == NodeType.ITERATION:
                workflows = self.db.session.query(Workflow).filter(
                    Workflow.id.in_(node.get("workflow_ids", [])),
                    Workflow.account_id == account.id,
                    Workflow.status == WorkflowStatus.PUBLISHED,
                ).all()
                workflows = workflows[:1]
                node["workflow_ids"] = [str(workflow.id) for workflow in workflows]
                node["meta"] = {
                    "workflows": [{
                        "id": workflow.id,
                        "name": workflow.name,
                        "icon": workflow.icon,
                        "description": workflow.description,
                    } for workflow in workflows]
                }
            # 7.[功能升级] 检查循环节点工作流配置
            elif node.get("node_type") == NodeType.LOOP:
                workflows = self.db.session.query(Workflow).filter(
                    Workflow.id.in_(node.get("workflow_ids", [])),
                    Workflow.account_id == account.id,
                    Workflow.status == WorkflowStatus.PUBLISHED,
                ).all()
                workflows = workflows[:1]
                node["workflow_ids"] = [str(workflow.id) for workflow in workflows]
                node["meta"] = {
                    "workflows": [{
                        "id": workflow.id,
                        "name": workflow.name,
                        "icon": workflow.icon,
                        "description": workflow.description,
                    } for workflow in workflows]
                }
                # 确保基本字段存在
                if "termination_conditions" not in node:
                    node["termination_conditions"] = []
                if "max_loops" not in node:
                    node["max_loops"] = 100

        return validate_draft_graph

    def debug_workflow(self, workflow_id: UUID, inputs: dict[str, Any], account: Account) -> Generator:
        """调试指定的工作流API接口，该接口为流式事件输出"""
        # 1.根据传递的id获取工作流并校验权限
        workflow = self.get_workflow(workflow_id, account)
        validated_graph = self._validate_workflow_for_execution(workflow, account)

        # 2.创建工作流工具
        workflow_tool = WorkflowTool(workflow_config=WorkflowConfig(
            account_id=account.id,
            name=workflow.tool_call_name,
            description=workflow.description,
            nodes=validated_graph["nodes"],
            edges=validated_graph["edges"],
        ))

        def handle_stream() -> Generator:
            # 3.定义变量存储所有节点运行结果
            node_results = []

            def update_workflow_debug_status(is_debug_passed: bool) -> None:
                workflow_record = self.db.session.get(Workflow, workflow.id)
                if workflow_record:
                    self.update(workflow_record, **{
                        "is_debug_passed": is_debug_passed,
                    })

            # 4.添加数据库工作流运行结果记录
            workflow_result = self.create(WorkflowResult, **{
                "chat_service_id": None,
                "account_id": account.id,
                "workflow_id": workflow.id,
                "graph": workflow.draft_graph,
                "state": [],
                "latency": 0,
                "status": WorkflowResultStatus.RUNNING,
            })
            run_trace = self._create_workflow_run_trace(
                workflow=workflow,
                account=account,
                workflow_result_id=workflow_result.id,
                inputs=inputs,
                run_scope="workflow",
            )

            start_at = time.perf_counter()

            def raise_if_cancelled() -> None:
                if self._is_workflow_run_cancelled(workflow_result.id):
                    raise WorkflowRunCancelled()

            def cancelled_event() -> str:
                return f"event: workflow\ndata: {json_dumps_safe({
                    'event': 'workflow_cancelled',
                    'run_trace_id': str(run_trace.id),
                    'message': '工作流已中断',
                })}\n\n"

            # 先把本次运行的 trace id 发给前端，确保运行刚开始还没有节点结果时
            # 也可以点击中断按钮并取消服务端执行。
            yield f"event: workflow\ndata: {json_dumps_safe({
                'event': 'run_started',
                'run_trace_id': str(run_trace.id),
                'workflow_result_id': str(workflow_result.id),
            })}\n\n"

            try:
                raise_if_cancelled()
                for chunk in workflow_tool.stream(inputs):
                    raise_if_cancelled()
                    # 5.chunk的格式为:{"node_name": WorkflowState}，所以需要取出节点响应结构的第1个key
                    first_key = next(iter(chunk))

                    # 6.取出各个节点的运行结果
                    chunk_state = chunk[first_key]

                    # 6.1 因为存在虚拟节点，所以需要判断是否有node_results
                    if "node_results" not in chunk_state or len(chunk_state["node_results"]) == 0:
                        continue

                    # 6.2 处理node_results数组，可能包含多个结果
                    for node_result in chunk_state["node_results"]:
                        raise_if_cancelled()
                        if node_result.status == NodeStatus.FAILED and not node_result.error:
                            node_result.error = f"工作流节点[{node_result.node_data.title}]运行失败"
                        node_result_dict = cast(dict[str, Any], convert_model_to_dict(node_result))
                        node_results.append(node_result_dict)
                        debug_record = self._create_node_debug_record(
                            workflow=workflow,
                            account=account,
                            node_result=node_result_dict,
                            workflow_result_id=workflow_result.id,
                            run_scope="workflow",
                            run_inputs=inputs,
                        )
                        self._create_workflow_run_trace_event(
                            trace=run_trace,
                            workflow=workflow,
                            workflow_result_id=workflow_result.id,
                            debug_record_id=debug_record.id,
                            node_result=node_result_dict,
                            position=len(node_results),
                        )

                        # 7.组装响应数据并流式事件输出
                        data = {
                            "id": str(uuid.uuid4()),
                            "debug_record_id": str(debug_record.id),
                            "run_trace_id": str(run_trace.id),
                            **node_result_dict,
                        }
                        yield f"event: workflow\ndata: {json_dumps_safe(data)}\n\n"

                        if node_result.status == NodeStatus.FAILED:
                            error = node_result.error or f"工作流节点[{node_result.node_data.title}]运行失败"
                            raise FailException(error)
                raise_if_cancelled()
                # 8.流式输出完毕后，将结果存储到数据库中
                self.update(workflow_result, **{
                    "status": WorkflowResultStatus.SUCCEEDED,
                    "state": node_results,
                    "latency": (time.perf_counter() - start_at),
                })
                self._finish_workflow_run_trace(
                    run_trace,
                    status=WorkflowResultStatus.SUCCEEDED,
                    node_results=node_results,
                    total_latency=(time.perf_counter() - start_at),
                )
                update_workflow_debug_status(True)
            except WorkflowRunCancelled:
                self._finish_cancelled_workflow_run(
                    workflow_result,
                    run_trace,
                    node_results,
                    start_at,
                )
                yield cancelled_event()
                return
            except Exception as e:
                if self._is_workflow_run_cancelled(workflow_result.id):
                    self._finish_cancelled_workflow_run(
                        workflow_result,
                        run_trace,
                        node_results,
                        start_at,
                    )
                    yield cancelled_event()
                    return
                logging.exception("执行工作流发生错误, 错误信息: %(error)s", {"error": e})
                # 确保结果中不包含空字符
                self.update(workflow_result, **{
                    "status": WorkflowResultStatus.FAILED,
                    "state": node_results,
                    "latency": (time.perf_counter() - start_at)
                })
                self._finish_workflow_run_trace(
                    run_trace,
                    status=WorkflowResultStatus.FAILED,
                    node_results=node_results,
                    total_latency=(time.perf_counter() - start_at),
                    error=str(e),
                )
                update_workflow_debug_status(False)
                raise

        return handle_stream()

    def debug_workflow_node(
            self,
            workflow_id: UUID,
            node_id: str,
            inputs: dict[str, Any],
            account: Account,
    ) -> WorkflowNodeDebugRecord:
        """从入口运行工作流到指定节点，并返回目标节点调试记录。"""
        workflow = self.get_workflow(workflow_id, account)
        validated_graph = self._validate_workflow_for_execution(workflow, account)
        self._get_draft_node(workflow, node_id)

        workflow_tool = WorkflowTool(workflow_config=WorkflowConfig(
            account_id=account.id,
            name=workflow.tool_call_name,
            description=workflow.description,
            nodes=validated_graph["nodes"],
            edges=validated_graph["edges"],
        ))

        node_results = []
        target_record = None
        start_at = time.perf_counter()
        workflow_result = self.create(WorkflowResult, **{
            "chat_service_id": None,
            "account_id": account.id,
            "workflow_id": workflow.id,
            "graph": workflow.draft_graph,
            "state": [],
            "latency": 0,
            "status": WorkflowResultStatus.RUNNING.value,
        })
        run_trace = self._create_workflow_run_trace(
            workflow=workflow,
            account=account,
            workflow_result_id=workflow_result.id,
            inputs=inputs,
            run_scope="node",
        )

        try:
            for chunk in workflow_tool.stream(inputs):
                first_key = next(iter(chunk))
                chunk_state = chunk[first_key]
                if "node_results" not in chunk_state or len(chunk_state["node_results"]) == 0:
                    continue

                for node_result in chunk_state["node_results"]:
                    if node_result.status == NodeStatus.FAILED and not node_result.error:
                        node_result.error = f"工作流节点[{node_result.node_data.title}]运行失败"
                    node_result_dict = cast(dict[str, Any], convert_model_to_dict(node_result))
                    node_results.append(node_result_dict)
                    record = self._create_node_debug_record(
                        workflow=workflow,
                        account=account,
                        node_result=node_result_dict,
                        workflow_result_id=workflow_result.id,
                        run_scope="node",
                        run_inputs=inputs,
                    )
                    self._create_workflow_run_trace_event(
                        trace=run_trace,
                        workflow=workflow,
                        workflow_result_id=workflow_result.id,
                        debug_record_id=record.id,
                        node_result=node_result_dict,
                        position=len(node_results),
                    )

                    if node_result.status == NodeStatus.FAILED:
                        error = node_result.error or f"工作流节点[{node_result.node_data.title}]运行失败"
                        raise FailException(error)

                    if str(node_result.node_data.id) == node_id:
                        target_record = record
                        break

                if target_record:
                    break

            if not target_record:
                raise FailException("指定节点未产生调试结果，请检查节点是否可从开始节点到达")

            self.update(workflow_result, **{
                "status": WorkflowResultStatus.SUCCEEDED,
                "state": node_results,
                "latency": (time.perf_counter() - start_at),
            })
            self._finish_workflow_run_trace(
                run_trace,
                status=WorkflowResultStatus.SUCCEEDED,
                node_results=node_results,
                total_latency=(time.perf_counter() - start_at),
            )
            return target_record
        except Exception:
            total_latency = time.perf_counter() - start_at
            self.update(workflow_result, **{
                "status": WorkflowResultStatus.FAILED,
                "state": node_results,
                "latency": total_latency,
            })
            self._finish_workflow_run_trace(
                run_trace,
                status=WorkflowResultStatus.FAILED,
                node_results=node_results,
                total_latency=total_latency,
            )
            raise

    def get_node_debug_histories(
            self,
            workflow_id: UUID,
            node_id: str,
            account: Account,
            limit: int = 10,
    ) -> list[WorkflowNodeDebugRecord]:
        """获取指定节点最近调试记录。"""
        self.get_workflow(workflow_id, account)
        return self.db.session.query(WorkflowNodeDebugRecord).filter(
            WorkflowNodeDebugRecord.account_id == account.id,
            WorkflowNodeDebugRecord.workflow_id == workflow_id,
            WorkflowNodeDebugRecord.node_id == node_id,
        ).order_by(desc(WorkflowNodeDebugRecord.created_at)).limit(limit).all()

    def get_pinned_node_debug_records(
            self,
            workflow_id: UUID,
            account: Account,
    ) -> list[WorkflowNodeDebugRecord]:
        """获取当前工作流已固定的节点调试结果。"""
        self.get_workflow(workflow_id, account)
        return self.db.session.query(WorkflowNodeDebugRecord).filter(
            WorkflowNodeDebugRecord.account_id == account.id,
            WorkflowNodeDebugRecord.workflow_id == workflow_id,
            WorkflowNodeDebugRecord.is_pinned.is_(True),
        ).order_by(desc(WorkflowNodeDebugRecord.updated_at)).all()

    def pin_node_debug_record(
            self,
            workflow_id: UUID,
            node_id: str,
            account: Account,
            debug_record_id: UUID | None = None,
    ) -> WorkflowNodeDebugRecord:
        """固定指定节点的一条调试记录，未传记录 ID 时固定最近一条。"""
        self.get_workflow(workflow_id, account)
        query = self.db.session.query(WorkflowNodeDebugRecord).filter(
            WorkflowNodeDebugRecord.account_id == account.id,
            WorkflowNodeDebugRecord.workflow_id == workflow_id,
            WorkflowNodeDebugRecord.node_id == node_id,
        )
        if debug_record_id:
            query = query.filter(WorkflowNodeDebugRecord.id == debug_record_id)

        record = query.order_by(desc(WorkflowNodeDebugRecord.created_at)).first()
        if not record:
            raise NotFoundException("该节点暂无可固定的调试记录，请先运行调试")

        pinned_records = self.db.session.query(WorkflowNodeDebugRecord).filter(
            WorkflowNodeDebugRecord.account_id == account.id,
            WorkflowNodeDebugRecord.workflow_id == workflow_id,
            WorkflowNodeDebugRecord.node_id == node_id,
            WorkflowNodeDebugRecord.is_pinned.is_(True),
        ).all()
        with self.db.auto_commit():
            for pinned_record in pinned_records:
                pinned_record.is_pinned = False
            record.is_pinned = True
        return record

    def unpin_node_debug_record(self, workflow_id: UUID, node_id: str, account: Account) -> None:
        """取消指定节点固定的调试结果。"""
        self.get_workflow(workflow_id, account)
        pinned_records = self.db.session.query(WorkflowNodeDebugRecord).filter(
            WorkflowNodeDebugRecord.account_id == account.id,
            WorkflowNodeDebugRecord.workflow_id == workflow_id,
            WorkflowNodeDebugRecord.node_id == node_id,
            WorkflowNodeDebugRecord.is_pinned.is_(True),
        ).all()
        with self.db.auto_commit():
            for pinned_record in pinned_records:
                pinned_record.is_pinned = False

    def run_model_comparison(
            self,
            workflow_id: UUID,
            node_id: str,
            payload: dict[str, Any],
            account: Account,
    ) -> WorkflowModelComparison:
        """在同一输入/提示词下对比一个 LLM 节点的多个运行模型配置。"""
        workflow = self.get_workflow(workflow_id, account)
        node = self._get_draft_node(workflow, node_id)
        node_data = self._get_graph_node_data(node)
        if str(node.get("type") or node.get("node_type") or node_data.get("node_type") or "") != NodeType.LLM:
            raise ValidateErrorException("当前仅支持大语言模型节点进行多模型对比")

        input_context = payload.get("input_context")
        if input_context is None:
            input_context = payload.get("inputs") or {}
        if not isinstance(input_context, dict):
            raise ValidateErrorException("对比输入必须是对象结构")

        runtime_config_ids = payload.get("runtime_config_ids") or payload.get("model_config_ids") or []
        runtime_configs = self._validate_model_comparison_runtime_configs(runtime_config_ids, account)
        prompt = str(node_data.get("prompt") or "")
        prompt_reference = node_data.get("prompt_reference") or {}
        if prompt_reference.get("enabled"):
            normalized_reference, referenced_prompt = self.prompt_service.normalize_reference(prompt_reference, account)
            prompt_reference = normalized_reference
            prompt = referenced_prompt

        try:
            prompt_value = Template(prompt).render(**input_context)
        except Exception as e:
            raise ValidateErrorException(f"提示词渲染失败: {str(e)}")

        base_model_config = node_data.get("language_model_config") or node_data.get("model_config") or {}
        parameters = payload.get("parameters")
        if not isinstance(parameters, dict):
            parameters = base_model_config.get("parameters") or {}

        model_configs = []
        results = []
        for runtime_config in runtime_configs:
            runtime_model_config = {
                **base_model_config,
                "runtime_config_id": str(runtime_config.id),
                "account_id": str(account.id),
                "parameters": parameters or {},
            }
            model_configs.append({
                "runtime_config_id": str(runtime_config.id),
                "display_name": runtime_config.display_name,
                "model_name": runtime_config.model_name,
                "provider_style": (runtime_config.extra or {}).get("provider_style", "openai"),
                "parameters": runtime_model_config.get("parameters") or {},
            })
            results.append(self._run_single_model_comparison(prompt_value, runtime_model_config, runtime_config))

        condition_hash = self._build_model_comparison_hash(prompt, input_context, parameters or {})
        condition_changed, change_warning = self._compare_model_comparison_condition(
            payload.get("baseline_comparison_id"),
            condition_hash,
            account,
        )
        latest_version = self._get_latest_graph_version(workflow.id, account)
        status = "succeeded" if all(result["status"] == "succeeded" for result in results) else "partial_failed"

        return self.create(WorkflowModelComparison, **{
            "account_id": account.id,
            "workflow_id": workflow.id,
            "chat_service_id": self._optional_uuid(payload.get("chat_service_id")),
            "graph_version_id": latest_version.id if latest_version else None,
            "node_id": node_id,
            "node_title": str(node_data.get("title") or ""),
            "prompt": prompt,
            "prompt_reference": prompt_reference,
            "input_context": input_context,
            "model_configs": model_configs,
            "results": results,
            "condition_hash": condition_hash,
            "status": status,
            "condition_changed": condition_changed,
            "change_warning": change_warning,
            "is_pinned": False,
        })

    def get_model_comparisons(
            self,
            workflow_id: UUID,
            account: Account,
            node_id: str = "",
            pinned_only: bool = False,
            limit: int = 20,
    ) -> list[WorkflowModelComparison]:
        """获取工作流多模型对比记录。"""
        self.get_workflow(workflow_id, account)
        query = self.db.session.query(WorkflowModelComparison).filter(
            WorkflowModelComparison.account_id == account.id,
            WorkflowModelComparison.workflow_id == workflow_id,
        )
        if node_id:
            query = query.filter(WorkflowModelComparison.node_id == node_id)
        if pinned_only:
            query = query.filter(WorkflowModelComparison.is_pinned.is_(True))
        return query.order_by(desc(WorkflowModelComparison.created_at)).limit(limit).all()

    def pin_model_comparison(
            self,
            workflow_id: UUID,
            comparison_id: UUID,
            account: Account,
    ) -> WorkflowModelComparison:
        """固定一条多模型对比记录。"""
        comparison = self._get_model_comparison(workflow_id, comparison_id, account)
        with self.db.auto_commit():
            comparison.is_pinned = True
        return comparison

    def apply_model_comparison_default(
            self,
            workflow_id: UUID,
            comparison_id: UUID,
            payload: dict[str, Any],
            account: Account,
    ) -> dict[str, Any]:
        """将对比记录中的模型设为节点默认模型，并生成 Graph 版本。"""
        if payload.get("confirm") is not True:
            raise ValidateErrorException("请确认后再应用对比模型为默认模型")

        comparison = self._get_model_comparison(workflow_id, comparison_id, account)
        runtime_config_id = str(payload.get("runtime_config_id") or "")
        if not runtime_config_id:
            raise ValidateErrorException("请选择要对话式服务的模型配置")
        runtime_config = self._get_model_comparison_runtime_config(runtime_config_id, account)
        chosen = next(
            (
                result for result in comparison.results or []
                if str(result.get("runtime_config_id")) == str(runtime_config.id)
            ),
            None,
        )
        if not chosen:
            raise ValidateErrorException("该模型不在当前对比记录中")

        workflow = self.get_workflow(workflow_id, account)
        previous_graph = workflow.draft_graph or {"nodes": [], "edges": []}
        next_graph = clone_json(previous_graph)
        node = self._get_graph_node(next_graph, comparison.node_id)
        node_data = self._get_graph_node_data(node)
        base_model_config = node_data.get("language_model_config") or node_data.get("model_config") or {}
        new_model_config = {
            **base_model_config,
            "runtime_config_id": str(runtime_config.id),
            "account_id": str(account.id),
            "parameters": payload.get("parameters") or chosen.get("parameters") or base_model_config.get("parameters") or {},
        }
        node_data["language_model_config"] = new_model_config
        node_data["model_config"] = new_model_config
        validated_graph = self._validate_graph(workflow_id, next_graph, account)
        self._assert_required_boundary_nodes(validated_graph)
        self.update(workflow, **{
            "draft_graph": validated_graph,
            "is_debug_passed": False,
        })
        version = self.commit_graph_version(
            workflow,
            account,
            source="model_comparison_default",
            commit_message=f"将节点 {comparison.node_title or comparison.node_id} 默认模型切换为 {runtime_config.display_name}",
            previous_graph=previous_graph,
            next_graph=validated_graph,
            related_context={
                "comparison_id": str(comparison.id),
                "node_id": comparison.node_id,
                "runtime_config_id": str(runtime_config.id),
            },
        )
        return {
            "comparison": self._dump_model_comparison(comparison),
            "version": self._dump_graph_version(version, include_graph=True),
            "draft_graph": validated_graph,
        }

    def get_workflow_run_traces(
            self,
            workflow_id: UUID,
            account: Account,
            limit: int = 20,
    ) -> list[WorkflowRunTrace]:
        """获取 Workflow 最近运行监控历史。"""
        self.get_workflow(workflow_id, account)
        return self.db.session.query(WorkflowRunTrace).filter(
            WorkflowRunTrace.account_id == account.id,
            WorkflowRunTrace.workflow_id == workflow_id,
        ).order_by(desc(WorkflowRunTrace.created_at)).limit(limit).all()

    def get_workflow_run_trace_detail(
            self,
            workflow_id: UUID,
            trace_id: UUID,
            account: Account,
    ) -> dict[str, Any]:
        """获取单次 Workflow 运行监控详情，返回树形/摘要式页面可直接消费的数据。"""
        trace = self.db.session.query(WorkflowRunTrace).filter(
            WorkflowRunTrace.id == trace_id,
            WorkflowRunTrace.workflow_id == workflow_id,
            WorkflowRunTrace.account_id == account.id,
        ).one_or_none()
        if not trace:
            raise NotFoundException("工作流运行监控记录不存在")

        events = self.db.session.query(WorkflowRunTraceEvent).filter(
            WorkflowRunTraceEvent.trace_id == trace.id,
        ).order_by(WorkflowRunTraceEvent.position).all()
        usages = self.db.session.query(WorkflowRunTraceUsage).filter(
            WorkflowRunTraceUsage.trace_id == trace.id,
        ).all()
        usage_by_event_id: dict[str, list[WorkflowRunTraceUsage]] = {}
        for usage in usages:
            usage_by_event_id.setdefault(str(usage.event_id or ""), []).append(usage)

        return {
            **self._dump_workflow_run_trace(trace),
            "nodes": [
                self._dump_workflow_run_trace_event(
                    event,
                    usage_by_event_id.get(str(event.id), []),
                    include_payload=True,
                )
                for event in events
            ],
            "usage_summary": self._summarize_trace_usages(usages),
        }

    def cancel_workflow_run(
            self,
            workflow_id: UUID,
            trace_id: UUID,
            account: Account,
    ) -> dict[str, Any]:
        """标记一次工作流运行已被用户中断。"""
        self.get_workflow(workflow_id, account)
        trace = self.db.session.query(WorkflowRunTrace).filter(
            WorkflowRunTrace.id == trace_id,
            WorkflowRunTrace.workflow_id == workflow_id,
            WorkflowRunTrace.account_id == account.id,
        ).one_or_none()
        if not trace:
            raise NotFoundException("工作流运行监控记录不存在")

        status_value = trace.status.value if isinstance(trace.status, Enum) else str(trace.status)
        if status_value == WorkflowResultStatus.RUNNING.value:
            now = datetime.now()
            total_latency = max(0.0, (now - trace.started_at).total_seconds()) if trace.started_at else 0.0
            workflow_result = self.db.session.query(WorkflowResult).filter(
                WorkflowResult.id == trace.workflow_result_id,
                WorkflowResult.workflow_id == workflow_id,
                WorkflowResult.account_id == account.id,
            ).one_or_none()
            if workflow_result:
                result_status = workflow_result.status.value if isinstance(workflow_result.status, Enum) else str(workflow_result.status)
                if result_status == WorkflowResultStatus.RUNNING.value:
                    self.update(workflow_result, **{
                        "status": WorkflowResultStatus.CANCELLED.value,
                        "latency": total_latency,
                    })
            self.update(trace, **{
                "status": WorkflowResultStatus.CANCELLED.value,
                "summary": "工作流已中断",
                "error": "用户主动中断工作流",
                "total_latency": total_latency,
                "finished_at": now,
            })

        return self._dump_workflow_run_trace(trace)

    def _is_workflow_run_cancelled(self, workflow_result_id: UUID) -> bool:
        """从数据库读取取消状态，支持取消请求与流式执行跨请求协作。"""
        status = self.db.session.query(WorkflowResult.status).filter(
            WorkflowResult.id == workflow_result_id,
        ).scalar()
        status_value = status.value if isinstance(status, Enum) else str(status or "")
        return status_value == WorkflowResultStatus.CANCELLED.value

    def _finish_cancelled_workflow_run(
            self,
            workflow_result: WorkflowResult,
            trace: WorkflowRunTrace,
            node_results: list[dict[str, Any]],
            start_at: float,
    ) -> None:
        """保存中断后的部分结果，并结束运行轨迹。"""
        total_latency = time.perf_counter() - start_at
        self.update(workflow_result, **{
            "status": WorkflowResultStatus.CANCELLED.value,
            "state": node_results,
            "latency": total_latency,
        })
        self._finish_workflow_run_trace(
            trace,
            status=WorkflowResultStatus.CANCELLED.value,
            node_results=node_results,
            total_latency=total_latency,
            error="用户主动中断工作流",
        )

    def _create_workflow_run_trace(
            self,
            workflow: Workflow,
            account: Account,
            workflow_result_id: UUID,
            inputs: dict[str, Any],
            run_scope: str,
    ) -> WorkflowRunTrace:
        """创建 Workflow 运行监控主记录。"""
        latest_version = self._get_latest_graph_version(workflow.id, account)
        return self.create(WorkflowRunTrace, **{
            "account_id": account.id,
            "workflow_id": workflow.id,
            "workflow_result_id": workflow_result_id,
            "chat_service_id": None,
            "graph_version_id": latest_version.id if latest_version else None,
            "run_scope": run_scope,
            "collector": AgentSeekWorkflowEventAdapter.collector,
            "source": AgentSeekWorkflowEventAdapter.source,
            "status": WorkflowResultStatus.RUNNING.value,
            "inputs": inputs or {},
            "outputs": {},
            "summary": "工作流运行中",
            "error": "",
            "node_count": 0,
            "failed_node_count": 0,
            "total_latency": 0,
            "slowest_node": {},
            "trace_metadata": AgentSeekWorkflowEventAdapter.build_trace_metadata(inputs or {}),
            "started_at": datetime.now(),
        })

    def _create_workflow_run_trace_event(
            self,
            trace: WorkflowRunTrace,
            workflow: Workflow,
            workflow_result_id: UUID,
            debug_record_id: UUID,
            node_result: dict[str, Any],
            position: int,
    ) -> WorkflowRunTraceEvent:
        """创建 Workflow 运行监控节点事件。"""
        event_data = AgentSeekWorkflowEventAdapter.node_result_to_event(node_result, position)
        event = self.create(WorkflowRunTraceEvent, **{
            "trace_id": trace.id,
            "workflow_id": workflow.id,
            "workflow_result_id": workflow_result_id,
            "debug_record_id": debug_record_id,
            "position": event_data["position"],
            "event_type": event_data["event_type"],
            "node_id": event_data["node_id"],
            "node_type": event_data["node_type"],
            "node_title": event_data["node_title"],
            "status": event_data["status"],
            "latency": event_data["latency"],
            "summary": event_data["summary"],
            "payload": event_data["payload"],
        })
        self._create_workflow_run_trace_usage(trace, event, workflow, node_result)
        return event

    def _create_workflow_run_trace_usage(
            self,
            trace: WorkflowRunTrace,
            event: WorkflowRunTraceEvent,
            workflow: Workflow,
            node_result: dict[str, Any],
    ) -> WorkflowRunTraceUsage | None:
        """从节点结果中提取模型用量，首版没有用量时不写空记录。"""
        usage = AgentSeekWorkflowEventAdapter.extract_usage(node_result)
        if not usage:
            return None
        node_data = node_result.get("node_data") or {}
        model_config = node_data.get("model_config") or node_data.get("language_model_config") or {}
        provider = str(model_config.get("provider") or model_config.get("provider_style") or "")
        model_name = str(model_config.get("model") or model_config.get("model_name") or "")
        return self.create(WorkflowRunTraceUsage, **{
            "trace_id": trace.id,
            "event_id": event.id,
            "workflow_id": workflow.id,
            "node_id": event.node_id,
            "provider": provider,
            "model_name": model_name,
            "prompt_tokens": usage["prompt_tokens"],
            "completion_tokens": usage["completion_tokens"],
            "total_tokens": usage["total_tokens"],
            "total_price": float((usage["raw_usage"] or {}).get("total_price") or 0),
            "usage_metadata": usage["raw_usage"] or {},
        })

    def _finish_workflow_run_trace(
            self,
            trace: WorkflowRunTrace,
            status: str,
            node_results: list[dict[str, Any]],
            total_latency: float,
            error: str = "",
    ) -> WorkflowRunTrace:
        status_value = status.value if isinstance(status, Enum) else str(status)
        failed_nodes = [
            node_result
            for node_result in node_results
            if str(node_result.get("status", "")) == NodeStatus.FAILED.value
        ]
        slowest_node = self._find_slowest_node(node_results)
        outputs = (node_results[-1].get("outputs") if node_results else {}) or {}
        summary = self._summarize_workflow_trace(status, node_results, total_latency, slowest_node, error)
        self.update(trace, **{
            "status": status_value,
            "outputs": outputs,
            "summary": summary,
            "error": error,
            "node_count": len(node_results),
            "failed_node_count": len(failed_nodes),
            "total_latency": total_latency,
            "slowest_node": slowest_node,
            "finished_at": datetime.now(),
        })
        return trace

    @staticmethod
    def _find_slowest_node(node_results: list[dict[str, Any]]) -> dict[str, Any]:
        if not node_results:
            return {}
        slowest = max(node_results, key=lambda item: float(item.get("latency") or 0))
        node_data = slowest.get("node_data") or {}
        return {
            "node_id": str(node_data.get("id", "")),
            "node_type": str(node_data.get("node_type", "")),
            "node_title": str(node_data.get("title", "")),
            "latency": float(slowest.get("latency") or 0),
        }

    @staticmethod
    def _summarize_workflow_trace(
            status: str,
            node_results: list[dict[str, Any]],
            total_latency: float,
            slowest_node: dict[str, Any],
            error: str = "",
    ) -> str:
        status_value = status.value if isinstance(status, Enum) else str(status)
        node_count = len(node_results)
        if status_value == WorkflowResultStatus.CANCELLED.value:
            return f"工作流已中断，共运行 {node_count} 个节点，耗时 {total_latency:.2f}s"
        if status_value == WorkflowResultStatus.FAILED.value:
            suffix = f"，错误：{error}" if error else ""
            return f"工作流执行失败，共运行 {node_count} 个节点，耗时 {total_latency:.2f}s{suffix}"
        if slowest_node:
            return (
                f"工作流执行完成，共运行 {node_count} 个节点，耗时 {total_latency:.2f}s；"
                f"最慢节点是 {slowest_node.get('node_title') or slowest_node.get('node_id')}，"
                f"耗时 {float(slowest_node.get('latency') or 0):.2f}s"
            )
        return f"工作流执行完成，共运行 {node_count} 个节点，耗时 {total_latency:.2f}s"

    def _dump_workflow_run_trace(self, trace: WorkflowRunTrace) -> dict[str, Any]:
        return {
            "id": str(trace.id),
            "workflow_id": str(trace.workflow_id),
            "workflow_result_id": str(trace.workflow_result_id) if trace.workflow_result_id else None,
            "chat_service_id": str(trace.chat_service_id) if trace.chat_service_id else None,
            "graph_version_id": str(trace.graph_version_id) if trace.graph_version_id else None,
            "run_scope": trace.run_scope,
            "collector": trace.collector,
            "source": trace.source,
            "status": trace.status,
            "inputs": trace.inputs or {},
            "outputs": trace.outputs or {},
            "summary": trace.summary,
            "error": trace.error,
            "node_count": trace.node_count,
            "failed_node_count": trace.failed_node_count,
            "total_latency": trace.total_latency,
            "slowest_node": trace.slowest_node or {},
            "metadata": trace.trace_metadata or {},
            "started_at": int(trace.started_at.timestamp()) if trace.started_at else 0,
            "finished_at": int(trace.finished_at.timestamp()) if trace.finished_at else 0,
            "updated_at": int(trace.updated_at.timestamp()) if trace.updated_at else 0,
            "created_at": int(trace.created_at.timestamp()) if trace.created_at else 0,
        }

    def _dump_workflow_run_trace_event(
            self,
            event: WorkflowRunTraceEvent,
            usages: list[WorkflowRunTraceUsage] | None = None,
            include_payload: bool = False,
    ) -> dict[str, Any]:
        data = {
            "id": str(event.id),
            "trace_id": str(event.trace_id),
            "workflow_result_id": str(event.workflow_result_id) if event.workflow_result_id else None,
            "debug_record_id": str(event.debug_record_id) if event.debug_record_id else None,
            "position": event.position,
            "event_type": event.event_type,
            "node_id": event.node_id,
            "node_type": event.node_type,
            "node_title": event.node_title,
            "status": event.status,
            "latency": event.latency,
            "summary": event.summary,
            "usages": [self._dump_workflow_run_trace_usage(usage) for usage in (usages or [])],
            "created_at": int(event.created_at.timestamp()) if event.created_at else 0,
        }
        if include_payload:
            data["payload"] = event.payload or {}
        return data

    @staticmethod
    def _dump_workflow_run_trace_usage(usage: WorkflowRunTraceUsage) -> dict[str, Any]:
        return {
            "id": str(usage.id),
            "event_id": str(usage.event_id) if usage.event_id else None,
            "node_id": usage.node_id,
            "provider": usage.provider,
            "model": usage.model_name,
            "prompt_tokens": usage.prompt_tokens,
            "completion_tokens": usage.completion_tokens,
            "total_tokens": usage.total_tokens,
            "total_price": usage.total_price,
            "usage_metadata": usage.usage_metadata or {},
        }

    @staticmethod
    def _summarize_trace_usages(usages: list[WorkflowRunTraceUsage]) -> dict[str, Any]:
        return {
            "prompt_tokens": sum(usage.prompt_tokens for usage in usages),
            "completion_tokens": sum(usage.completion_tokens for usage in usages),
            "total_tokens": sum(usage.total_tokens for usage in usages),
            "total_price": sum(float(usage.total_price or 0) for usage in usages),
        }

    def _create_node_debug_record(
            self,
            workflow: Workflow,
            account: Account,
            node_result: dict[str, Any],
            workflow_result_id: UUID,
            run_scope: str,
            run_inputs: dict[str, Any],
    ) -> WorkflowNodeDebugRecord:
        """创建节点调试记录。"""
        node_data = node_result.get("node_data") or {}
        return self.create(WorkflowNodeDebugRecord, **{
            "account_id": account.id,
            "workflow_id": workflow.id,
            "workflow_result_id": workflow_result_id,
            "node_id": str(node_data.get("id", "")),
            "node_type": str(node_data.get("node_type", "")),
            "node_title": str(node_data.get("title", "")),
            "inputs": node_result.get("inputs") or {},
            "outputs": node_result.get("outputs") or {},
            "status": str(node_result.get("status", "")),
            "error": str(node_result.get("error", "") or ""),
            "latency": float(node_result.get("latency") or 0),
            "run_scope": run_scope,
            "run_inputs": run_inputs or {},
        })

    def _run_single_model_comparison(
            self,
            prompt_value: str,
            model_config: dict[str, Any],
            runtime_config: UserRuntimeConfig,
    ) -> dict[str, Any]:
        """运行单个模型候选并返回结构化结果。"""
        start_at = time.perf_counter()
        content = ""
        status = "succeeded"
        error = ""
        try:
            llm = self.language_model_service.load_language_model(model_config)
            for chunk in llm.stream(prompt_value):
                content += str(getattr(chunk, "content", chunk) or "")
        except Exception as e:
            status = "failed"
            error = str(e)
        return {
            "runtime_config_id": str(runtime_config.id),
            "display_name": runtime_config.display_name,
            "model_name": runtime_config.model_name,
            "provider_style": (runtime_config.extra or {}).get("provider_style", "openai"),
            "parameters": model_config.get("parameters") or {},
            "prompt": prompt_value,
            "output": content,
            "status": status,
            "error": error,
            "latency": time.perf_counter() - start_at,
            "usage": {
                "prompt_chars": len(prompt_value),
                "output_chars": len(content),
            },
        }

    def _validate_model_comparison_runtime_configs(
            self,
            runtime_config_ids: list[Any],
            account: Account,
    ) -> list[UserRuntimeConfig]:
        """校验多模型对比候选模型配置。"""
        if not isinstance(runtime_config_ids, list):
            raise ValidateErrorException("模型配置列表格式错误")
        ordered_ids = [str(item) for item in runtime_config_ids if item]
        if len(set(ordered_ids)) != len(ordered_ids):
            raise ValidateErrorException("候选模型不能重复")
        if len(ordered_ids) < 2 or len(ordered_ids) > 3:
            raise ValidateErrorException("请选择 2-3 个模型进行对比")

        configs_by_id = {}
        for runtime_config_id in ordered_ids:
            runtime_config = self._get_model_comparison_runtime_config(runtime_config_id, account)
            configs_by_id[str(runtime_config.id)] = runtime_config
        return [configs_by_id[runtime_config_id] for runtime_config_id in ordered_ids]

    def _get_model_comparison_runtime_config(self, runtime_config_id: str, account: Account) -> UserRuntimeConfig:
        try:
            config_uuid = UUID(str(runtime_config_id))
        except Exception:
            raise ValidateErrorException("模型配置 ID 格式错误")
        runtime_config = self.db.session.query(UserRuntimeConfig).filter(
            UserRuntimeConfig.id == config_uuid,
            UserRuntimeConfig.account_id == account.id,
            UserRuntimeConfig.config_type == "chat_model",
        ).one_or_none()
        if not runtime_config:
            raise ValidateErrorException("模型配置不存在或无权限")
        return runtime_config

    def _get_model_comparison(
            self,
            workflow_id: UUID,
            comparison_id: UUID,
            account: Account,
    ) -> WorkflowModelComparison:
        comparison = self.db.session.query(WorkflowModelComparison).filter(
            WorkflowModelComparison.id == comparison_id,
            WorkflowModelComparison.workflow_id == workflow_id,
            WorkflowModelComparison.account_id == account.id,
        ).one_or_none()
        if not comparison:
            raise NotFoundException("多模型对比记录不存在")
        return comparison

    def _compare_model_comparison_condition(
            self,
            baseline_comparison_id: Any,
            condition_hash: str,
            account: Account,
    ) -> tuple[bool, str]:
        if not baseline_comparison_id:
            return False, ""
        try:
            baseline_uuid = UUID(str(baseline_comparison_id))
        except Exception:
            raise ValidateErrorException("基准对比记录 ID 格式错误")
        baseline = self.db.session.query(WorkflowModelComparison).filter(
            WorkflowModelComparison.id == baseline_uuid,
            WorkflowModelComparison.account_id == account.id,
        ).one_or_none()
        if not baseline:
            raise NotFoundException("基准对比记录不存在")
        if baseline.condition_hash == condition_hash:
            return False, ""
        return True, "当前提示词、输入上下文或参数已变化，请保存为新的对比记录后再判断"

    def _get_latest_graph_version(self, workflow_id: UUID, account: Account) -> WorkflowGraphVersion | None:
        return self.db.session.query(WorkflowGraphVersion).filter(
            WorkflowGraphVersion.workflow_id == workflow_id,
            WorkflowGraphVersion.account_id == account.id,
        ).order_by(desc(WorkflowGraphVersion.version_number)).first()

    @staticmethod
    def _build_model_comparison_hash(prompt: str, input_context: dict[str, Any], parameters: dict[str, Any]) -> str:
        payload = {
            "prompt": prompt,
            "input_context": input_context or {},
            "parameters": parameters or {},
        }
        return hashlib.sha256(
            json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
        ).hexdigest()

    @staticmethod
    def _get_graph_node(graph: dict[str, Any], node_id: str) -> dict[str, Any]:
        for node in graph.get("nodes", []):
            if str(node.get("id")) == node_id:
                return node
        raise NotFoundException("指定节点不存在，请刷新工作流后重试")

    @staticmethod
    def _get_graph_node_data(node: dict[str, Any]) -> dict[str, Any]:
        if isinstance(node.get("data"), dict):
            return node["data"]
        return node

    @staticmethod
    def _optional_uuid(value: Any) -> UUID | None:
        if not value:
            return None
        try:
            return UUID(str(value))
        except Exception:
            raise ValidateErrorException("应用 ID 格式错误")

    @staticmethod
    def _dump_model_comparison(comparison: WorkflowModelComparison) -> dict[str, Any]:
        return {
            "id": str(comparison.id),
            "workflow_id": str(comparison.workflow_id),
            "chat_service_id": str(comparison.chat_service_id) if comparison.chat_service_id else None,
            "graph_version_id": str(comparison.graph_version_id) if comparison.graph_version_id else None,
            "node_id": comparison.node_id,
            "node_title": comparison.node_title,
            "prompt": comparison.prompt,
            "prompt_reference": comparison.prompt_reference or {},
            "input_context": comparison.input_context or {},
            "model_configs": comparison.model_configs or [],
            "results": comparison.results or [],
            "condition_hash": comparison.condition_hash,
            "status": comparison.status,
            "condition_changed": comparison.condition_changed,
            "change_warning": comparison.change_warning,
            "is_pinned": comparison.is_pinned,
        }

    @staticmethod
    def _get_draft_node(workflow: Workflow, node_id: str) -> dict[str, Any]:
        """从工作流草稿图中获取节点。"""
        for node in workflow.draft_graph.get("nodes", []):
            if str(node.get("id")) == node_id:
                return node
        raise NotFoundException("指定节点不存在，请刷新工作流后重试")

    @classmethod
    def _is_debug_sensitive_graph_changed(
            cls,
            previous_graph: dict[str, Any],
            next_graph: dict[str, Any],
    ) -> bool:
        """判断草稿图中会影响运行结果的配置是否发生变化。"""
        return cls._normalize_graph_for_debug(previous_graph) != cls._normalize_graph_for_debug(next_graph)

    @classmethod
    def _normalize_graph_for_debug(cls, graph: dict[str, Any]) -> dict[str, Any]:
        """归一化工作流图，忽略不影响执行结果的节点坐标和展示元数据。"""

        def normalize_value(value: Any) -> Any:
            if isinstance(value, dict):
                return {key: normalize_value(value[key]) for key in sorted(value) if key != "meta"}
            if isinstance(value, list):
                return [normalize_value(item) for item in value]
            return str(value) if isinstance(value, UUID) else value

        def normalize_node(node: dict[str, Any]) -> dict[str, Any]:
            normalized_node = dict(node)
            normalized_node.pop("position", None)
            normalized_node.pop("meta", None)
            return normalize_value(normalized_node)

        nodes = graph.get("nodes", []) if isinstance(graph, dict) else []
        edges = graph.get("edges", []) if isinstance(graph, dict) else []

        return {
            "nodes": sorted(
                [normalize_node(node) for node in nodes if isinstance(node, dict)],
                key=lambda node: str(node.get("id", "")),
            ),
            "edges": sorted(
                [normalize_value(edge) for edge in edges if isinstance(edge, dict)],
                key=lambda edge: (
                    str(edge.get("source", "")),
                    str(edge.get("target", "")),
                    str(edge.get("source_handle_id", "")),
                    str(edge.get("id", "")),
                ),
            ),
        }

    def commit_graph_version(
            self,
            workflow: Workflow | MultiAgentOrchestration,
            account: Account,
            source: str,
            commit_message: str,
            previous_graph: dict[str, Any] | None = None,
            next_graph: dict[str, Any] | None = None,
            tags: list[str] | None = None,
            related_context: dict[str, Any] | None = None,
    ) -> WorkflowGraphVersion:
        """提交 Workflow / Graph 版本快照。"""
        graph = next_graph if next_graph is not None else workflow.draft_graph
        diff = self.diff_graphs(previous_graph or {}, graph or {})
        version_number = (
            self.db.session.query(func.max(WorkflowGraphVersion.version_number))
            .filter(
                WorkflowGraphVersion.workflow_id == workflow.id,
                WorkflowGraphVersion.account_id == account.id,
            )
            .scalar()
            or 0
        ) + 1
        return self.create(WorkflowGraphVersion, **{
            "account_id": account.id,
            "workflow_id": workflow.id,
            "version_number": version_number,
            "source": source,
            "commit_message": commit_message,
            "change_summary": self._summarize_diff(diff),
            "diff": diff,
            "graph": graph or {"nodes": [], "edges": []},
            "tags": tags or [],
            "related_context": related_context or {},
            "created_by": account.id,
        })

    def get_graph_versions_with_page(
            self,
            workflow_id: UUID,
            account: Account,
            req,
    ) -> tuple[list[WorkflowGraphVersion], Paginator]:
        self.get_workflow(workflow_id, account)
        paginator = Paginator(db=self.db, req=req)
        versions = paginator.paginate(
            self.db.session.query(WorkflowGraphVersion).filter(
                WorkflowGraphVersion.workflow_id == workflow_id,
                WorkflowGraphVersion.account_id == account.id,
            ).order_by(desc(WorkflowGraphVersion.version_number))
        )
        return versions, paginator

    def get_graph_version(self, workflow_id: UUID, version_id: UUID, account: Account) -> WorkflowGraphVersion:
        self.get_workflow(workflow_id, account)
        version = self.db.session.query(WorkflowGraphVersion).filter(
            WorkflowGraphVersion.id == version_id,
            WorkflowGraphVersion.workflow_id == workflow_id,
            WorkflowGraphVersion.account_id == account.id,
        ).one_or_none()
        if not version:
            raise NotFoundException("工作流图版本不存在")
        return version

    def diff_graph_versions(
            self,
            workflow_id: UUID,
            from_version_id: UUID,
            to_version_id: UUID,
        account: Account,
    ) -> dict[str, Any]:
        from_version = self.get_graph_version(workflow_id, from_version_id, account)
        to_version = self.get_graph_version(workflow_id, to_version_id, account)
        from_graph = self._validate_graph(workflow_id, from_version.graph or {}, account)
        to_graph = self._validate_graph(workflow_id, to_version.graph or {}, account)
        diff = self.diff_graphs(from_graph, to_graph)
        return {
            "from_version_id": str(from_version.id),
            "to_version_id": str(to_version.id),
            "diff": diff,
            "change_summary": self._summarize_diff(diff),
        }

    def rollback_graph_version(
            self,
            workflow_id: UUID,
            version_id: UUID,
            account: Account,
            commit_message: str = "",
    ) -> WorkflowGraphVersion:
        workflow = self.get_workflow(workflow_id, account)
        target_version = self.get_graph_version(workflow_id, version_id, account)
        previous_graph = workflow.draft_graph or {"nodes": [], "edges": []}
        validated_graph = self._validate_graph(workflow_id, target_version.graph or {}, account)
        self._assert_required_boundary_nodes(validated_graph)
        self.update(workflow, **{
            "draft_graph": validated_graph,
            "is_debug_passed": False,
        })
        return self.commit_graph_version(
            workflow,
            account,
            source="rollback",
            commit_message=commit_message or f"回滚到版本 {target_version.version_number}",
            previous_graph=previous_graph,
            next_graph=validated_graph,
            related_context={"rollback_from_version_id": str(target_version.id)},
        )

    def preview_graph_patch(self, workflow_id: UUID, payload: dict[str, Any], account: Account) -> dict[str, Any]:
        workflow = self.get_workflow(workflow_id, account)
        patch = self._normalize_patch(payload)
        current_graph = self._validate_graph(workflow_id, workflow.draft_graph or {}, account)
        proposed_graph = self._apply_patch_to_graph(current_graph, patch)
        validated_graph = self._validate_graph(workflow_id, proposed_graph, account)
        self._assert_required_boundary_nodes(validated_graph)
        diff = self.diff_graphs(current_graph, validated_graph)
        return {
            "intent": str(payload.get("intent", "") or ""),
            "patch": patch,
            "risk_flags": self._detect_patch_risks(patch),
            "impact": self._build_patch_impact(current_graph, diff),
            "diff": diff,
            "change_summary": self._summarize_diff(diff),
            "proposed_graph": validated_graph,
        }

    def apply_graph_patch(self, workflow_id: UUID, payload: dict[str, Any], account: Account) -> dict[str, Any]:
        workflow = self.get_workflow(workflow_id, account)
        preview = self.preview_graph_patch(workflow_id, payload, account)
        previous_graph = self._validate_graph(workflow_id, workflow.draft_graph or {}, account)
        next_graph = preview["proposed_graph"]
        self.update(workflow, **{
            "draft_graph": next_graph,
            "is_debug_passed": False,
        })
        version = self.commit_graph_version(
            workflow,
            account,
            source="ai_patch",
            commit_message=str(payload.get("commit_message") or payload.get("intent") or "应用 Graph Patch"),
            previous_graph=previous_graph,
            next_graph=next_graph,
            related_context={
                "patch": preview["patch"],
                "risk_flags": preview["risk_flags"],
                "intent": preview["intent"],
            },
        )
        return {
            "version": self._dump_graph_version(version, include_graph=True),
            "draft_graph": next_graph,
            "diff": preview["diff"],
            "change_summary": preview["change_summary"],
            "risk_flags": preview["risk_flags"],
        }

    @classmethod
    def diff_graphs(cls, previous_graph: dict[str, Any], next_graph: dict[str, Any]) -> dict[str, Any]:
        previous_nodes = cls._graph_items_by_id(previous_graph, "nodes")
        next_nodes = cls._graph_items_by_id(next_graph, "nodes")
        previous_edges = cls._graph_items_by_id(previous_graph, "edges")
        next_edges = cls._graph_items_by_id(next_graph, "edges")
        return {
            "added_nodes": [next_nodes[node_id] for node_id in sorted(set(next_nodes) - set(previous_nodes))],
            "deleted_nodes": [previous_nodes[node_id] for node_id in sorted(set(previous_nodes) - set(next_nodes))],
            "updated_nodes": cls._updated_items(previous_nodes, next_nodes),
            "added_edges": [next_edges[edge_id] for edge_id in sorted(set(next_edges) - set(previous_edges))],
            "deleted_edges": [previous_edges[edge_id] for edge_id in sorted(set(previous_edges) - set(next_edges))],
            "updated_edges": cls._updated_items(previous_edges, next_edges),
        }

    @classmethod
    def _graph_items_by_id(cls, graph: dict[str, Any], key: str) -> dict[str, dict[str, Any]]:
        items = graph.get(key, []) if isinstance(graph, dict) else []
        return {
            str(item.get("id")): item
            for item in items
            if isinstance(item, dict) and item.get("id") is not None
        }

    @classmethod
    def _updated_items(
            cls,
            previous_items: dict[str, dict[str, Any]],
            next_items: dict[str, dict[str, Any]],
    ) -> list[dict[str, Any]]:
        updates = []
        for item_id in sorted(set(previous_items) & set(next_items)):
            previous_item = cls._normalize_graph_item(previous_items[item_id])
            next_item = cls._normalize_graph_item(next_items[item_id])
            if previous_item != next_item:
                updates.append({
                    "id": item_id,
                    "before": previous_items[item_id],
                    "after": next_items[item_id],
                })
        return updates

    @staticmethod
    def _normalize_graph_item(item: dict[str, Any]) -> dict[str, Any]:
        def normalize(value: Any) -> Any:
            if isinstance(value, dict):
                return {key: normalize(value[key]) for key in sorted(value) if key not in {"position", "meta"}}
            if isinstance(value, list):
                return [normalize(child) for child in value]
            return str(value) if isinstance(value, UUID) else value

        return normalize(item)

    @staticmethod
    def _summarize_diff(diff: dict[str, Any]) -> list[str]:
        labels = [
            ("added_nodes", "新增节点"),
            ("deleted_nodes", "删除节点"),
            ("updated_nodes", "修改节点"),
            ("added_edges", "新增连线"),
            ("deleted_edges", "删除连线"),
            ("updated_edges", "修改连线"),
        ]
        summary = [f"{label} {len(diff.get(key, []))} 个" for key, label in labels if diff.get(key)]
        return summary or ["图结构无变化"]

    @staticmethod
    def _normalize_patch(payload: dict[str, Any]) -> dict[str, Any]:
        patch = payload.get("patch") if isinstance(payload.get("patch"), dict) else payload
        operations = patch.get("operations", []) if isinstance(patch, dict) else []
        if not isinstance(operations, list):
            raise ValidateErrorException("Graph Patch operations 必须是数组")
        normalized_operations = []
        for operation in operations:
            if not isinstance(operation, dict):
                raise ValidateErrorException("Graph Patch operation 必须是对象")
            op = str(operation.get("op") or operation.get("type") or "").strip()
            if op not in {"add_node", "delete_node", "update_node", "add_edge", "delete_edge", "update_edge"}:
                raise ValidateErrorException("Graph Patch operation 类型不支持")
            normalized_operations.append({**operation, "op": op})
        return {
            "summary": str(patch.get("summary") or payload.get("intent") or ""),
            "operations": normalized_operations,
        }

    def _apply_patch_to_graph(self, graph: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
        next_graph = {
            "nodes": [dict(node) for node in graph.get("nodes", []) if isinstance(node, dict)],
            "edges": [dict(edge) for edge in graph.get("edges", []) if isinstance(edge, dict)],
        }
        for operation in patch["operations"]:
            op = operation["op"]
            if op == "add_node":
                node = operation.get("node")
                if not isinstance(node, dict) or not node.get("id"):
                    raise ValidateErrorException("新增节点必须包含 node 和 node.id")
                if any(str(item.get("id")) == str(node["id"]) for item in next_graph["nodes"]):
                    raise ValidateErrorException("新增节点 id 已存在")
                next_graph["nodes"].append(node)
            elif op == "delete_node":
                node_id = str(operation.get("node_id") or "")
                next_graph["nodes"] = [node for node in next_graph["nodes"] if str(node.get("id")) != node_id]
                next_graph["edges"] = [
                    edge for edge in next_graph["edges"]
                    if str(edge.get("source")) != node_id and str(edge.get("target")) != node_id
                ]
            elif op == "update_node":
                node_id = str(operation.get("node_id") or "")
                updates = operation.get("updates")
                if not isinstance(updates, dict):
                    raise ValidateErrorException("修改节点必须包含 updates")
                self._update_graph_item(next_graph["nodes"], node_id, updates, "节点")
            elif op == "add_edge":
                edge = operation.get("edge")
                if not isinstance(edge, dict) or not edge.get("id"):
                    raise ValidateErrorException("新增连线必须包含 edge 和 edge.id")
                if any(str(item.get("id")) == str(edge["id"]) for item in next_graph["edges"]):
                    raise ValidateErrorException("新增连线 id 已存在")
                next_graph["edges"].append(edge)
            elif op == "delete_edge":
                edge_id = str(operation.get("edge_id") or "")
                next_graph["edges"] = [edge for edge in next_graph["edges"] if str(edge.get("id")) != edge_id]
            elif op == "update_edge":
                edge_id = str(operation.get("edge_id") or "")
                updates = operation.get("updates")
                if not isinstance(updates, dict):
                    raise ValidateErrorException("修改连线必须包含 updates")
                self._update_graph_item(next_graph["edges"], edge_id, updates, "连线")
        return next_graph

    @staticmethod
    def _update_graph_item(items: list[dict[str, Any]], item_id: str, updates: dict[str, Any], label: str) -> None:
        for item in items:
            if str(item.get("id")) == item_id:
                item.update(updates)
                return
        raise NotFoundException(f"指定{label}不存在，请刷新后重试")

    @staticmethod
    def _detect_patch_risks(patch: dict[str, Any]) -> list[dict[str, str]]:
        risks = []
        risky_words = ("delete", "删除", "write", "发送", "付费", "payment", "http", "webhook")
        for operation in patch.get("operations", []):
            payload = json.dumps(operation, ensure_ascii=False).lower()
            if any(word in payload for word in risky_words):
                risks.append({
                    "operation": operation["op"],
                    "level": "high",
                    "reason": "可能涉及外部副作用、删除数据、付费工具或权限变化",
                })
        return risks

    @staticmethod
    def _build_patch_impact(graph: dict[str, Any], diff: dict[str, Any]) -> dict[str, Any]:
        changed_node_ids = {
            str(item.get("id"))
            for item in diff.get("added_nodes", []) + diff.get("deleted_nodes", [])
            if isinstance(item, dict)
        }
        changed_node_ids.update(str(item.get("id")) for item in diff.get("updated_nodes", []))
        downstream = set()
        frontier = set(changed_node_ids)
        edges = graph.get("edges", []) if isinstance(graph, dict) else []
        while frontier:
            current = frontier.pop()
            for edge in edges:
                if str(edge.get("source")) == current:
                    target = str(edge.get("target"))
                    if target not in downstream:
                        downstream.add(target)
                        frontier.add(target)
        return {
            "changed_node_ids": sorted(changed_node_ids),
            "downstream_node_ids": sorted(downstream),
            "cache_invalidated_node_ids": sorted(changed_node_ids | downstream),
            "requires_rerun": bool(changed_node_ids or diff.get("added_edges") or diff.get("deleted_edges") or diff.get("updated_edges")),
        }

    @staticmethod
    def _dump_graph_version(version: WorkflowGraphVersion, include_graph: bool = False) -> dict[str, Any]:
        data = {
            "id": str(version.id),
            "workflow_id": str(version.workflow_id),
            "version_number": version.version_number,
            "source": version.source,
            "commit_message": version.commit_message,
            "change_summary": version.change_summary or [],
            "diff": version.diff or {},
            "tags": version.tags or [],
            "related_context": version.related_context or {},
            "created_by": str(version.created_by),
            "created_at": int(version.created_at.timestamp()) if version.created_at else 0,
        }
        if include_graph:
            data["graph"] = version.graph or {}
        return data

    def publish_workflow(self, workflow_id: UUID, account: Account) -> Workflow:
        """根据传递的工作流id，发布指定的工作流"""
        # 1.根据传递的id获取工作流并校验权限
        workflow = self.get_workflow(workflow_id, account)

        # 2.发布前使用运行时同等级别的完整校验。保存草稿不要求通过该校验，
        # 但发布绝不能把断线、非法连线或未绑定工具带入已发布图。
        try:
            validated_graph = self._validate_workflow_for_execution(workflow, account)
        except ValidateErrorException:
            self.update(workflow, **{
                "is_debug_passed": False,
            })
            raise

        # 3.校验工作流是否调试通过
        if workflow.is_debug_passed is False:
            raise FailException("该工作流未调试通过，请调试通过后发布")

        previous_graph = workflow.graph or {}
        self.commit_graph_version(
            workflow,
            account,
            source="publish_snapshot",
            commit_message="发布前快照",
            previous_graph=previous_graph,
            next_graph=validated_graph,
            tags=["发布版"],
        )

        # 4.更新工作流的发布状态
        self.update(workflow, **{
            "graph": validated_graph,
            "status": WorkflowStatus.PUBLISHED,
            "is_debug_passed": False,
        })

        return workflow

    def cancel_publish_workflow(self, workflow_id: UUID, account: Account) -> Workflow:
        """取消发布指定的工作流"""
        # 1.根据传递的id获取工作流并校验权限
        workflow = self.get_workflow(workflow_id, account)

        # 2.校验工作流是否为已发布的状态
        if workflow.status != WorkflowStatus.PUBLISHED:
            raise FailException("该工作流未发布无法取消发布")

        # 3.更新发布状态并删除运行图草稿配置
        self.update(workflow, **{
            "graph": {},
            "status": WorkflowStatus.DRAFT,
            "is_debug_passed": False,
        })

        return workflow

    @staticmethod
    def _assert_required_boundary_nodes(graph: dict[str, Any]) -> None:
        """确保运行或发布的工作流包含唯一的系统边界。"""
        nodes = graph.get("nodes", []) if isinstance(graph, dict) else []
        start_count = sum(
            1 for node in nodes
            if isinstance(node, dict) and node.get("node_type") == NodeType.START
        )
        end_count = sum(
            1 for node in nodes
            if isinstance(node, dict) and node.get("node_type") == NodeType.END
        )
        if start_count != 1 or end_count != 1:
            raise ValidateErrorException("工作流必须保留且只能保留一个开始节点和一个结束节点")

    @staticmethod
    def _is_valid_uuid(value: Any) -> bool:
        """判断值是否为可安全绑定到 SQLAlchemy UUID 字段的 UUID。"""
        if value is None or str(value).strip() == "":
            return False
        try:
            UUID(str(value))
        except (AttributeError, TypeError, ValueError):
            return False
        return True

    @staticmethod
    def _empty_tool_meta(tool_type: str = "provider_tool") -> dict[str, Any]:
        """返回未完成工具节点仍可展示所需的空元数据。"""
        return {
            "type": tool_type,
            "provider": {
                "id": "",
                "name": "",
                "label": "",
                "icon": "",
                "description": "",
            },
            "tool": {
                "id": "",
                "name": "",
                "label": "",
                "description": "",
                "params": {},
            },
        }

    def _validate_runtime_tool_bindings(self, graph: dict[str, Any], account: Account) -> None:
        """运行前确认每个工具节点已经绑定了当前账号可用的具体工具。"""
        for node in graph.get("nodes", []):
            if not isinstance(node, dict) or node.get("node_type") != NodeType.TOOL:
                continue

            node_label = str(node.get("title") or node.get("id") or "未命名工具节点")
            tool_type = str(node.get("tool_type") or "").strip()
            provider_id = node.get("provider_id")
            tool_id = node.get("tool_id")

            if tool_type == "builtin_tool":
                if not provider_id or not tool_id or not self.builtin_provider_manager.get_tool(
                        str(provider_id), str(tool_id)
                ):
                    raise ValidateErrorException(
                        f"工具节点[{node_label}]尚未绑定有效的内置工具，无法运行"
                    )
                continue

            if tool_type == "provider_tool":
                if not self._is_valid_uuid(provider_id) or not self._is_valid_uuid(tool_id):
                    raise ValidateErrorException(
                        f"工具节点[{node_label}]尚未完成工具绑定，无法运行"
                    )

                tool_record = self.db.session.query(Tool).filter(
                    Tool.id == tool_id,
                    Tool.provider_id == provider_id,
                    Tool.account_id == account.id,
                    Tool.enabled.is_(True),
                    Tool.status == "active",
                ).one_or_none()
                if not tool_record or not tool_record.provider or tool_record.provider.status != "active":
                    raise ValidateErrorException(
                        f"工具节点[{node_label}]绑定的协议工具不存在、已失效或已禁用，无法运行"
                    )
                continue

            raise ValidateErrorException(
                f"工具节点[{node_label}]尚未选择工具，无法运行"
            )

    def _validate_workflow_for_execution(
            self,
            workflow: Workflow,
            account: Account,
    ) -> dict[str, Any]:
        """运行/发布前执行完整的草稿图校验。"""
        try:
            validated_graph = self._validate_graph(
                workflow.id,
                deepcopy(workflow.draft_graph or {}),
                account,
                strict=True,
            )
            self._assert_required_boundary_nodes(validated_graph)
            self._validate_runtime_tool_bindings(validated_graph, account)
            WorkflowConfig(
                account_id=account.id,
                name=workflow.tool_call_name,
                description=workflow.description,
                nodes=validated_graph.get("nodes", []),
                edges=validated_graph.get("edges", []),
            )
            return validated_graph
        except ValidateErrorException:
            raise
        except Exception as error:
            logging.error(
                "运行前校验工作流失败 workflow_id=%s",
                workflow.id,
                exc_info=True,
            )
            detail = str(error).strip()
            raise ValidateErrorException(
                f"工作流当前不能运行：{detail[:300] or '配置不完整，请核实后重试'}"
            ) from error

    def _validate_graph(
            self,
            workflow_id: UUID | None,
            graph: dict[str, Any],
            account: Account,
            strict: bool = False,
    ) -> dict[str, Any]:
        """校验 graph。

        草稿保存使用宽松模式，允许节点和连线处于编辑中的中间态；运行和发布
        使用严格模式，任何无效节点或连线都会阻止后续执行。
        """
        # 1.提取nodes和edges数据
        nodes = graph.get("nodes", [])
        edges = graph.get("edges", [])

        # 2.构建节点类型与节点数据类映射
        node_data_classes = {
            NodeType.START: StartNodeData,
            NodeType.END: EndNodeData,
            NodeType.LLM: LLMNodeData,
            NodeType.TEMPLATE_TRANSFORM: TemplateTransformNodeData,
            NodeType.DATASET_RETRIEVAL: DatasetRetrievalNodeData,
            NodeType.CODE: CodeNodeData,
            NodeType.TOOL: ToolNodeData,
            NodeType.HTTP_REQUEST: HttpRequestNodeData,
            # 添加意图识别类型节点
            NodeType.QUESTION_CLASSIFIER: QuestionClassifierNodeData,
            NodeType.PARAMETER_EXTRACTOR: ParameterExtractorNodeData,
            NodeType.VARIABLE_ASSIGNER: VariableAssignerNodeData,
            # 添加条件分支类型节点
            NodeType.IFELSE: IfElseNodeData,
            # 添加迭代类型节点
            NodeType.ITERATION: IterationNodeData,
            NodeType.ITERATION_CONTAINER: IterationContainerNodeData,
            NodeType.ITERATION_START: IterationStartNodeData,
            NodeType.ITERATION_END: IterationEndNodeData,
            # 新增循环节点
            NodeType.LOOP: LoopNodeData,
            NodeType.LOOP_CONTAINER: LoopContainerNodeData,
            NodeType.LOOP_START: LoopStartNodeData,
            NodeType.LOOP_END: LoopEndNodeData,
            # 新增变量聚合器节点
            NodeType.VARIABLE_AGGREGATOR: VariableAggregatorNodeData,
            # 新增文档提取器节点
            NodeType.DOCUMENT_EXTRACTOR: DocumentExtractorNodeData,
            # 字段提取器节点
            NodeType.FIELD_EXTRACTOR: FieldExtractorNodeData,
            # 图片排版画板节点
            NodeType.IMAGE_COMPOSER: ImageComposerNodeData,
        }

        # 3.循环校验nodes中各个节点对应的数据
        node_data_dict: dict[UUID, BaseNodeData] = {}
        start_nodes = 0
        end_nodes = 0
        for node in nodes:
            try:
                # 4.校验传递的node数据是不是字典，如果不是则跳过当前数据
                if not isinstance(node, dict):
                    raise ValidateErrorException("工作流节点数据类型出错，请核实后重试")

                # 5.提取节点的node_type类型，并判断类型是否正确
                node_type = node.get("node_type", "")
                node_data_cls = node_data_classes.get(node_type, None)
                if node_data_cls is None:
                    raise ValidateErrorException("工作流节点类型出错，请核实后重试")

                # 6.实例化节点数据类型，如果出错则跳过当前数据
                node_data = node_data_cls(**node)

                # 7.判断节点id是否唯一，如果不唯一，则将当前节点清除
                if node_data.id in node_data_dict:
                    raise ValidateErrorException("工作流节点id必须唯一，请核实后重试")

                # 8.判断节点title是否唯一，如果不唯一，则将当前节点清除
                if any(item.title.strip() == node_data.title.strip() for item in node_data_dict.values()):
                    raise ValidateErrorException("工作流节点title必须唯一，请核实后重试")

                # 9.对特殊节点进行判断，涵盖开始/结束/知识库检索/工具
                if node_data.node_type == NodeType.START:
                    if start_nodes >= 1:
                        raise ValidateErrorException("工作流中只允许有1个开始节点")
                    start_nodes += 1
                elif node_data.node_type == NodeType.END:
                    if end_nodes >= 1:
                        raise ValidateErrorException("工作流中只允许有1个结束节点")
                    end_nodes += 1
                elif node_data.node_type == NodeType.DATASET_RETRIEVAL:
                    # 10.剔除关联知识库列表中不属于当前账户的数据
                    datasets = self.db.session.query(Dataset).filter(
                        Dataset.id.in_(node_data.dataset_ids[:5]),
                        Dataset.account_id == account.id,
                    ).all()
                    node_data.dataset_ids = [dataset.id for dataset in datasets]
                # 11.[升级更新] 判断类型为迭代节点，剔除不属于当前账户并且未发布的工作流
                elif node_data.node_type == NodeType.ITERATION:
                    workflows = self.db.session.query(Workflow).filter(
                        Workflow.id.in_(node_data.workflow_ids[:1]),
                        Workflow.account_id == account.id,
                        Workflow.status == WorkflowStatus.PUBLISHED,
                    ).all()
                    # 11.[升级更新] 剔除当前工作流，迭代节点不能内嵌本身（这块还可以继续升级，双方不能内嵌）
                    node_data.workflow_ids = [workflow.id for workflow in workflows if workflow.id != workflow_id]
                # 12.[升级更新] 判断类型为循环节点，剔除不属于当前账户并且未发布的工作流
                elif node_data.node_type == NodeType.LOOP:
                    workflows = self.db.session.query(Workflow).filter(
                        Workflow.id.in_(node_data.workflow_ids[:1]),
                        Workflow.account_id == account.id,
                        Workflow.status == WorkflowStatus.PUBLISHED,
                    ).all()
                    # 剔除当前工作流，循环节点不能内嵌本身
                    node_data.workflow_ids = [workflow.id for workflow in workflows if workflow.id != workflow_id]

                    # 确保循环节点特有字段有默认值
                    if not hasattr(node_data, 'termination_conditions') or node_data.termination_conditions is None:
                        node_data.termination_conditions = []
                    if not hasattr(node_data, 'max_loops') or node_data.max_loops is None or node_data.max_loops < 1:
                        node_data.max_loops = 100
                elif node_data.node_type in {
                    NodeType.LLM,
                    NodeType.QUESTION_CLASSIFIER,
                    NodeType.PARAMETER_EXTRACTOR,
                }:
                    # LLM 节点支持复用 Prompt；分类器和参数提取器虽然同样
                    # 绑定语言模型，但它们的实体没有 prompt_reference/prompt
                    # 字段。校验草稿时不能因为复用了 LLM 分支而把这两类节点丢掉。
                    prompt_reference_value = getattr(node_data, "prompt_reference", {})
                    prompt_reference, referenced_prompt = self.prompt_service.normalize_reference(
                        prompt_reference_value,
                        account,
                    )
                    if hasattr(node_data, "prompt_reference"):
                        node_data.prompt_reference = prompt_reference
                    if prompt_reference.get("enabled") and hasattr(node_data, "prompt"):
                        node_data.prompt = referenced_prompt

                    node_data.language_model_config = self.language_model_service.resolve_model_config_for_account(
                        node_data.language_model_config,
                        cast(UUID, account.id),
                    )
                # 13.将数据添加到node_data_dict中
                node_data_dict[node_data.id] = node_data
            except (ValidateErrorException, NotFoundException):
                raise
            except Exception as error:
                logging.error("校验工作流节点数据出错", exc_info=True)
                if strict:
                    node_label = "未命名节点"
                    if isinstance(node, dict):
                        node_label = str(node.get("title") or node.get("id") or node_label)
                    raise ValidateErrorException(
                        f"工作流节点[{node_label}]配置无效，请完善后再运行"
                    ) from error
                continue

        # 14.循环校验edges中各个节点对应的数据
        edge_data_dict: dict[UUID, BaseEdgeData] = {}
        for edge in edges:
            try:
                # 15.边类型为非字典则抛出错误，否则转换成BaseEdgeData
                if not isinstance(edge, dict):
                    raise ValidateErrorException("工作流边数据类型出错，请核实后重试")
                edge_data = BaseEdgeData(**edge)

                # 16.校验边edges的id是否唯一
                if edge_data.id in edge_data_dict:
                    raise ValidateErrorException("工作流边数据id必须唯一，请核实后重试")

                # 17.校验边中的source/target/source_type/target_type必须和nodes对得上
                if (
                        edge_data.source not in node_data_dict
                        or edge_data.source_type != node_data_dict[edge_data.source].node_type
                        or edge_data.target not in node_data_dict
                        or edge_data.target_type != node_data_dict[edge_data.target].node_type
                ):
                    raise ValidateErrorException("工作流边起点/终点对应的节点不存在或类型错误，请核实后重试")

                # 18[升级更新].校验边Edges里的边必须唯一(source+target+source_handle_id必须唯一)，适配意图识别和条件分支节点
                if any(
                        (
                                item.source == edge_data.source
                                and item.target == edge_data.target
                                and item.source_handle_id == edge_data.source_handle_id
                        )
                        for item in edge_data_dict.values()
                ):
                    raise ValidateErrorException("工作流边数据不能重复添加")

                # 19.基础数据校验通过，将数据添加到edge_data_dict中
                edge_data_dict[edge_data.id] = edge_data
            except Exception as error:
                if strict:
                    if isinstance(error, ValidateErrorException):
                        raise
                    raise ValidateErrorException(
                        "工作流存在无效连线，请完善连线后再运行"
                    ) from error
                continue

        validated_nodes: list[dict[str, Any]] = [
            cast(dict[str, Any], convert_model_to_dict(node_data))
            for node_data in node_data_dict.values()
        ]
        for node in validated_nodes:
            if node.get("node_type") == NodeType.LLM and "language_model_config" in node:
                node["model_config"] = node.pop("language_model_config")

        return {
            "nodes": validated_nodes,
            "edges": [convert_model_to_dict(edge_data) for edge_data in edge_data_dict.values()],
        }

    @staticmethod
    def _normalize_multi_agent_run_strategy(strategy: dict[str, Any] | None) -> dict[str, Any]:
        normalized = dict(strategy or {})
        try:
            max_rounds = int(normalized.get("max_rounds", 3))
        except (TypeError, ValueError):
            max_rounds = 3
        try:
            max_concurrency = int(normalized.get("max_concurrency", 2))
        except (TypeError, ValueError):
            max_concurrency = 2

        normalized["max_rounds"] = max(1, min(max_rounds, 20))
        normalized["max_concurrency"] = max(1, min(max_concurrency, 8))
        normalized.setdefault("failure_strategy", "fail_fast")
        normalized.setdefault("termination_condition", "all_required_agents_completed")
        return normalized

    def _validate_multi_agent_graph(self, mode: str, graph: dict[str, Any]) -> dict[str, Any]:
        """按多 Agent 模式约束画布结构，避免不同编排形态混用。"""
        if not isinstance(graph, dict):
            raise ValidateErrorException("多 Agent 编排图格式错误")
        raw_nodes = graph.get("nodes")
        raw_edges = graph.get("edges")
        nodes: list[Any] = raw_nodes if isinstance(raw_nodes, list) else []
        edges: list[Any] = raw_edges if isinstance(raw_edges, list) else []
        if not nodes:
            raise ValidateErrorException("多 Agent 编排至少需要一个节点")

        cloned_nodes = [clone_json(node) for node in nodes if isinstance(node, dict)]
        cloned_edges = [clone_json(edge) for edge in edges if isinstance(edge, dict)]
        if mode != "workflow":
            boundary_ids = {
                str(node.get("id"))
                for node in cloned_nodes
                if node.get("node_type") in {"start", "end"} and node.get("id")
            }
            cloned_nodes = [node for node in cloned_nodes if str(node.get("id")) not in boundary_ids]
            cloned_edges = [
                edge
                for edge in cloned_edges
                if str(edge.get("source")) not in boundary_ids and str(edge.get("target")) not in boundary_ids
            ]

        node_by_id = {str(node.get("id")): node for node in cloned_nodes if node.get("id")}
        agent_nodes = [node for node in cloned_nodes if node.get("node_type") == "agent"]
        start_nodes = [node for node in cloned_nodes if node.get("node_type") == "start"]
        end_nodes = [node for node in cloned_nodes if node.get("node_type") == "end"]
        supervisor_nodes: list[dict[str, Any]] = []
        root_nodes: list[dict[str, Any]] = []
        entry_nodes: list[dict[str, Any]] = []
        if not agent_nodes:
            raise ValidateErrorException("多 Agent 编排至少需要一个 Agent 节点")

        relation_type = {
            "workflow": "workflow_flow",
            "supervisor": "supervisor_member",
            "hierarchical": "hierarchy_parent",
            "swarm": "handoff",
        }.get(mode, "")
        seen_relations: set[tuple[str, str, str]] = set()
        for edge in cloned_edges:
            if str(edge.get("source")) not in node_by_id or str(edge.get("target")) not in node_by_id:
                raise ValidateErrorException("多 Agent 编排连线存在不存在的节点")
            source = str(edge.get("source"))
            target = str(edge.get("target"))
            if source == target:
                raise ValidateErrorException("多 Agent 编排不允许节点连接自身")
            edge["relation_type"] = str(edge.get("relation_type") or relation_type)
            relation_key = (source, target, edge["relation_type"])
            if relation_key in seen_relations:
                raise ValidateErrorException("多 Agent 编排存在重复关系")
            seen_relations.add(relation_key)

        allowed_node_types = {"agent"}
        if mode == "workflow":
            allowed_node_types.update({"start", "end"})
            if len(start_nodes) != 1 or len(end_nodes) != 1:
                raise ValidateErrorException("Workflow 模式必须且只能有一个开始节点和一个结束节点")
            if self._multi_agent_graph_has_cycle(cloned_nodes, cloned_edges):
                raise ValidateErrorException("Workflow 模式首版不支持回环")
            if any(edge.get("relation_type") != "workflow_flow" for edge in cloned_edges):
                raise ValidateErrorException("Workflow 模式只能使用流程关系")
            if any(str(edge.get("target")) == str(start_nodes[0]["id"]) for edge in cloned_edges):
                raise ValidateErrorException("Workflow 开始节点不允许入边")
            if any(str(edge.get("source")) == str(end_nodes[0]["id"]) for edge in cloned_edges):
                raise ValidateErrorException("Workflow 结束节点不允许出边")
        elif mode == "supervisor":
            supervisor_nodes = [node for node in agent_nodes if node.get("agent_role") == "supervisor"]
            if len(supervisor_nodes) != 1:
                raise ValidateErrorException("Supervisor 模式必须选择唯一主管 Agent")
            supervisor_id = str(supervisor_nodes[0]["id"])
            member_ids = {str(node["id"]) for node in agent_nodes if str(node["id"]) != supervisor_id}
            if any(edge.get("relation_type") != "supervisor_member" for edge in cloned_edges):
                raise ValidateErrorException("Supervisor 模式只能使用主管成员关系")
            if any(
                    str(edge.get("source")) != supervisor_id
                    or str(edge.get("target")) not in member_ids
                    for edge in cloned_edges
            ):
                raise ValidateErrorException("Supervisor 成员只能隶属于唯一主管 Agent")
            linked_members = {str(edge.get("target")) for edge in cloned_edges}
            if linked_members != member_ids:
                raise ValidateErrorException("Supervisor 的所有 Subagent 都必须加入主管团队")
        elif mode == "hierarchical":
            root_nodes = [node for node in agent_nodes if node.get("agent_role") == "supervisor"]
            if len(root_nodes) != 1:
                raise ValidateErrorException("Hierarchical 模式必须且只能有一个根主管 Agent")
            if any(edge.get("relation_type") != "hierarchy_parent" for edge in cloned_edges):
                raise ValidateErrorException("Hierarchical 模式只能使用上下级关系")
            if self._multi_agent_graph_has_cycle(cloned_nodes, cloned_edges):
                raise ValidateErrorException("Hierarchical 模式首版不支持回环")
            root_id = str(root_nodes[0]["id"])
            parent_counts = {str(node["id"]): 0 for node in agent_nodes}
            for edge in cloned_edges:
                parent_counts[str(edge.get("target"))] += 1
            if parent_counts[root_id] != 0 or any(
                    count != 1 for node_id, count in parent_counts.items() if node_id != root_id
            ):
                raise ValidateErrorException("Hierarchical 除根主管外，每个 Agent 必须且只能有一个直接上级")
        elif mode == "swarm":
            entry_nodes = [node for node in agent_nodes if node.get("agent_role") in {"entry", "triage"}]
            if len(entry_nodes) != 1:
                raise ValidateErrorException("Swarm 模式必须且只能有一个入口/分诊 Agent")
            if len(agent_nodes) < 2:
                raise ValidateErrorException("Swarm 模式至少需要两个可移交 Agent")
            if any(edge.get("relation_type") != "handoff" for edge in cloned_edges):
                raise ValidateErrorException("Swarm 模式只能使用移交权限关系")
            agent_ids = {str(node["id"]) for node in agent_nodes}
            expected_handoffs = {
                (source, target)
                for source in agent_ids
                for target in agent_ids
                if source != target
            }
            actual_handoffs = {
                (str(edge.get("source")), str(edge.get("target")))
                for edge in cloned_edges
            }
            if actual_handoffs != expected_handoffs:
                raise ValidateErrorException("Swarm MVP 的已选 Agent 必须保持全互通移交关系")
            reachable = {str(entry_nodes[0]["id"])}
            while True:
                expanded = reachable | {
                    str(edge.get("target"))
                    for edge in cloned_edges
                    if str(edge.get("source")) in reachable
                }
                if expanded == reachable:
                    break
                reachable = expanded
            if reachable != {str(node["id"]) for node in agent_nodes}:
                raise ValidateErrorException("Swarm 的所有 Agent 都必须可从入口 Agent 到达")
        else:
            raise ValidateErrorException("多 Agent 编排模式不存在")

        illegal_nodes = [node for node in cloned_nodes if node.get("node_type") not in allowed_node_types]
        if illegal_nodes:
            raise ValidateErrorException("多 Agent 编排当前只允许 Agent 节点及该模式边界节点")

        for node in agent_nodes:
            node["collaboration_mode"] = mode
            # 角色仅用于表达模式定义的调用关系，不接受 Workflow 的业务角色标签，
            # 也不让 Supervisor / Hierarchical 的非根节点伪装成独立角色。
            if mode == "workflow":
                node["agent_role"] = "agent"
                node["agent_kind"] = "agent"
            elif mode == "supervisor":
                node["agent_role"] = "supervisor" if node in supervisor_nodes else "subagent"
                node["agent_kind"] = node["agent_role"]
            elif mode == "hierarchical":
                node["agent_role"] = "supervisor" if node in root_nodes else "member"
                node["agent_kind"] = node["agent_role"]
            else:
                node["agent_role"] = node.get("agent_role") or node.get("agent_kind") or "agent"
                node["agent_kind"] = node.get("agent_kind") or node["agent_role"]
            node["run_strategy"] = self._normalize_multi_agent_run_strategy(node.get("run_strategy"))

        mode_config = clone_json(graph.get("mode_config") or {})
        raw_input_config = graph.get("input_config")
        input_config = self._normalize_multi_agent_input_config({
            **self._template_multi_agent_input_config(mode),
            **(raw_input_config if isinstance(raw_input_config, dict) else {}),
        })
        if mode == "supervisor":
            mode_config["supervisor_agent_id"] = str(supervisor_nodes[0]["id"])
        elif mode == "hierarchical":
            mode_config["root_agent_id"] = str(root_nodes[0]["id"])
            mode_config.setdefault("max_depth", 2)
        elif mode == "swarm":
            mode_config["entry_agent_id"] = str(entry_nodes[0]["id"])
            try:
                handoff_budget = int(mode_config.get("handoff_budget") or mode_config.get("max_handoffs") or 25)
            except (TypeError, ValueError):
                handoff_budget = 25
            mode_config["handoff_budget"] = max(1, min(handoff_budget, 25))
            mode_config.pop("max_handoffs", None)
        return {
            "schema_version": int(graph.get("schema_version") or 2),
            "mode": mode,
            "mode_config": mode_config,
            "input_config": input_config,
            "nodes": cloned_nodes,
            "edges": cloned_edges,
        }

    def _validate_multi_agent_bindings(
            self,
            graph: dict[str, Any],
            account: Account,
            *,
            allow_unbound: bool,
    ) -> dict[str, Any]:
        """校验 Agent 角色位绑定，并只保存发布配置身份，不复制服务内部配置。"""
        validated_graph = clone_json(graph)
        unbound_agents: list[dict[str, str]] = []
        for node in validated_graph.get("nodes", []):
            if not isinstance(node, dict) or node.get("node_type") != "agent":
                continue
            node.pop("source_app", None)
            raw_chat_service_id = node.get("chat_service_id")
            if not raw_chat_service_id:
                node["chat_service_id"] = None
                node.pop("chat_service_config_id", None)
                node.pop("chat_service_config_fingerprint", None)
                node.pop("chat_service_name", None)
                unbound_agents.append({
                    "agent_key": str(node.get("id") or ""),
                    "title": str(node.get("title") or "Agent"),
                })
                continue
            try:
                chat_service_id = UUID(str(raw_chat_service_id))
            except (TypeError, ValueError) as exc:
                raise ValidateErrorException(
                    f"Agent[{node.get('title') or node.get('id')}]绑定的对话服务 ID 格式错误"
                ) from exc
            identity = self.chat_service_service.get_published_execution_identity(chat_service_id, account)
            node["chat_service_id"] = identity["chat_service_id"]
            node["chat_service_name"] = identity["chat_service_name"]
            node["chat_service_config_id"] = identity["chat_service_config_id"]
            node["chat_service_config_fingerprint"] = identity["config_fingerprint"]

        if unbound_agents and not allow_unbound:
            titles = "、".join(item["title"] for item in unbound_agents)
            raise ValidateErrorException(
                f"以下 Agent 尚未绑定已发布的对话服务：{titles}",
                data={
                    "error_type": "multi_agent_unbound_chat_services",
                    "unbound_agents": unbound_agents,
                },
            )
        return validated_graph

    def _assert_multi_agent_binding_snapshot_integrity(
            self,
            graph: dict[str, Any],
            account: Account,
    ) -> None:
        """运行前确认保存时绑定的发布配置身份没有发生漂移。"""
        for node in graph.get("nodes", []):
            if not isinstance(node, dict) or node.get("node_type") != "agent" or not node.get("chat_service_id"):
                continue
            stored_config_id = str(node.get("chat_service_config_id") or "")
            stored_fingerprint = str(node.get("chat_service_config_fingerprint") or "")
            if not stored_config_id and not stored_fingerprint:
                continue
            identity = self.chat_service_service.get_published_execution_identity(
                UUID(str(node["chat_service_id"])),
                account,
            )
            if (
                stored_config_id == identity["chat_service_config_id"]
                and stored_fingerprint == identity["config_fingerprint"]
            ):
                continue
            raise FailException(
                f"Agent[{node.get('title') or node.get('id')}]绑定的对话服务发布配置已发生漂移，请重新确认绑定",
                data={
                    "error_type": "multi_agent_binding_snapshot_mismatch",
                    "agent_key": str(node.get("id") or ""),
                    "chat_service_id": str(node.get("chat_service_id") or ""),
                    "stored_chat_service_config_id": stored_config_id,
                    "current_chat_service_config_id": identity["chat_service_config_id"],
                },
            )

    @staticmethod
    def _build_multi_agent_binding_changes(
            previous_graph: dict[str, Any],
            next_graph: dict[str, Any],
    ) -> list[dict[str, str]]:
        previous_nodes = {
            str(node.get("id")): node
            for node in previous_graph.get("nodes", [])
            if isinstance(node, dict) and node.get("node_type") == "agent" and node.get("id")
        }
        next_nodes = {
            str(node.get("id")): node
            for node in next_graph.get("nodes", [])
            if isinstance(node, dict) and node.get("node_type") == "agent" and node.get("id")
        }
        changes = []
        for agent_key in sorted(set(previous_nodes) | set(next_nodes)):
            previous_node = previous_nodes.get(agent_key, {})
            next_node = next_nodes.get(agent_key, {})
            previous_chat_service_id = str(previous_node.get("chat_service_id") or "")
            next_chat_service_id = str(next_node.get("chat_service_id") or "")
            if previous_chat_service_id == next_chat_service_id:
                continue
            changes.append({
                "agent_key": agent_key,
                "agent_title": str(next_node.get("title") or previous_node.get("title") or "Agent"),
                "previous_chat_service_id": previous_chat_service_id,
                "previous_chat_service_name": str(previous_node.get("chat_service_name") or ""),
                "next_chat_service_id": next_chat_service_id,
                "next_chat_service_name": str(next_node.get("chat_service_name") or ""),
            })
        return changes

    def _sync_multi_agent_chat_service_references(
            self,
            orchestration: MultiAgentOrchestration,
            account: Account,
            graph_version_id: UUID | None,
    ) -> None:
        """同步当前草稿绑定引用；删除最后一个引用后对话服务自动解锁。"""
        desired: dict[str, dict[str, Any]] = {
            str(node.get("id")): node
            for node in (orchestration.draft_graph or {}).get("nodes", [])
            if (
                isinstance(node, dict)
                and node.get("node_type") == "agent"
                and node.get("id")
                and node.get("chat_service_id")
            )
        }
        existing: dict[str, MultiAgentChatServiceReference] = {
            str(reference.agent_key): reference
            for reference in self.db.session.query(MultiAgentChatServiceReference).filter(
                MultiAgentChatServiceReference.orchestration_id == orchestration.id,
            ).all()
        }
        with self.db.auto_commit():
            for agent_key, reference in existing.items():
                if agent_key not in desired:
                    self.db.session.delete(reference)
            for agent_key, node in desired.items():
                reference = existing.get(agent_key)
                values = {
                    "account_id": account.id,
                    "chat_service_id": UUID(str(node["chat_service_id"])),
                    "orchestration_id": orchestration.id,
                    "agent_key": agent_key,
                    "agent_title": str(node.get("title") or "Agent"),
                    "chat_service_config_id": UUID(str(node["chat_service_config_id"])),
                    "config_fingerprint": str(node.get("chat_service_config_fingerprint") or ""),
                }
                if graph_version_id:
                    values["graph_version_id"] = graph_version_id
                if reference:
                    for field, value in values.items():
                        setattr(reference, field, value)
                else:
                    self.db.session.add(MultiAgentChatServiceReference(**values))

    @staticmethod
    def _multi_agent_graph_has_cycle(nodes: list[dict[str, Any]], edges: list[dict[str, Any]]) -> bool:
        node_ids = {
            str(node.get("id"))
            for node in nodes
            if node.get("id") and node.get("node_type") in {"agent", "start", "end"}
        }
        outgoing: dict[str, list[str]] = {node_id: [] for node_id in node_ids}
        indegree: dict[str, int] = {node_id: 0 for node_id in node_ids}
        for edge in edges:
            source = str(edge.get("source"))
            target = str(edge.get("target"))
            if source in node_ids and target in node_ids:
                outgoing[source].append(target)
                indegree[target] += 1
        queue = [node_id for node_id, count in indegree.items() if count == 0]
        visited = 0
        while queue:
            current = queue.pop(0)
            visited += 1
            for target in outgoing.get(current, []):
                indegree[target] -= 1
                if indegree[target] == 0:
                    queue.append(target)
        return visited != len(node_ids)

    def _execute_multi_agent_langgraph(
            self,
            mode: str,
            graph: dict[str, Any],
            task: str,
            account: Account,
            runtime_by_node: dict[str, dict[str, Any]] | None = None,
            event_sink: Callable[[dict[str, Any]], None] | None = None,
    ) -> dict[str, Any]:
        """按当前开放的协作语义把画布结构编译成 LangGraph 并执行。"""
        executors = {
            "workflow": self._execute_workflow_multi_agent,
            "supervisor": self._execute_supervisor_multi_agent,
            "hierarchical": self._execute_hierarchical_multi_agent,
            "swarm": self._execute_swarm_multi_agent,
        }
        executor = executors.get(mode)
        if not executor:
            raise ValidateErrorException("多 Agent 编排模式不存在")
        return executor(
            graph,
            task,
            account,
            runtime_by_node=runtime_by_node,
            event_sink=event_sink,
        )

    def _prepare_multi_agent_agent_runtimes(
            self,
            graph: dict[str, Any],
            account: Account,
    ) -> dict[str, dict[str, Any]]:
        """按节点顺序准备运行对象，避免 LangGraph 并行分支共享数据库会话。"""
        runtimes: dict[str, dict[str, Any]] = {}
        for node in graph.get("nodes", []):
            if not isinstance(node, dict) or node.get("node_type") != "agent":
                continue
            node_id = str(node.get("id") or "")
            runtimes[node_id] = self.chat_service_service.prepare_chat_service_agent_runtime(
                node.get("chat_service_id"),
                account,
                use_debug_memory=False,
                require_published=True,
            )
        return runtimes

    def _execute_workflow_multi_agent(
            self,
            graph: dict[str, Any],
            task: str,
            account: Account,
            runtime_by_node: dict[str, dict[str, Any]] | None = None,
            event_sink: Callable[[dict[str, Any]], None] | None = None,
    ) -> dict[str, Any]:
        """Workflow：严格执行用户画出的有向流程，不再按画布位置串行兜底。"""
        agent_nodes = [
            node
            for node in graph.get("nodes", [])
            if isinstance(node, dict) and node.get("node_type") == "agent"
        ]
        ordered_nodes = self._order_multi_agent_nodes("workflow", graph, agent_nodes)
        if not ordered_nodes:
            raise ValidateErrorException("没有可执行的 Agent 节点")

        app_builder = StateGraph(MultiAgentRunState)
        for node in agent_nodes:
            node_id = str(node.get("id"))
            app_builder.add_node(
                node_id,
                self._build_multi_agent_node_runner(
                    "workflow",
                    node,
                    graph,
                    account,
                    runtime_by_node=runtime_by_node,
                    event_sink=event_sink,
                ),
            )

        node_by_id = {
            str(node.get("id")): node
            for node in graph.get("nodes", [])
            if isinstance(node, dict) and node.get("id")
        }
        for edge in graph.get("edges", []):
            source = str(edge.get("source"))
            target = str(edge.get("target"))
            source_type = node_by_id.get(source, {}).get("node_type")
            target_type = node_by_id.get(target, {}).get("node_type")
            if source_type == "start" and target_type == "agent":
                app_builder.add_edge(START, target)
            elif source_type == "agent" and target_type == "agent":
                app_builder.add_edge(source, target)
            elif source_type == "agent" and target_type == "end":
                app_builder.add_edge(source, END)

        final_state = cast(MultiAgentRunState, app_builder.compile().invoke({
            "task": task,
            "mode": "workflow",
            "outputs": {},
            "events": [],
            "execution_order": [],
        }))
        execution_order = final_state.get("execution_order") or [
            str(node.get("id")) for node in ordered_nodes
        ]
        final_agent_id = execution_order[-1]
        return self._build_multi_agent_execution_result(
            "workflow",
            graph,
            task,
            final_state,
            final_agent_id,
            "workflow_completed",
        )

    def _execute_supervisor_multi_agent(
            self,
            graph: dict[str, Any],
            task: str,
            account: Account,
            runtime_by_node: dict[str, dict[str, Any]] | None = None,
            event_sink: Callable[[dict[str, Any]], None] | None = None,
    ) -> dict[str, Any]:
        """Supervisor：系统按已保存的团队关系派单，主管只负责最终收口。"""
        agent_nodes = self._multi_agent_nodes_by_id(graph)
        supervisor_id = str((graph.get("mode_config") or {}).get("supervisor_agent_id") or "")
        supervisor = agent_nodes[supervisor_id]
        member_ids = [
            str(edge.get("target"))
            for edge in graph.get("edges", [])
            if str(edge.get("source")) == supervisor_id
        ]

        def dispatch_members(state: MultiAgentRunState) -> dict[str, Any]:
            outputs: dict[str, dict[str, Any]] = {}
            events: list[dict[str, Any]] = []
            execution_order: list[str] = []
            for member_id in member_ids:
                member = agent_nodes[member_id]
                events.append(self._multi_agent_relation_event(
                    "dispatch", supervisor_id, member_id,
                    f"系统按已保存的角色职责向 {member.get('title')} 分配子任务",
                ))
                output, member_events = self._invoke_multi_agent_agent(
                    "supervisor",
                    member,
                    task,
                    [],
                    [supervisor_id],
                    account,
                    runtime_by_node=runtime_by_node,
                    event_sink=event_sink,
                )
                outputs[member_id] = output
                execution_order.append(member_id)
                events.extend(member_events)
                events.append(self._multi_agent_relation_event(
                    "return", member_id, supervisor_id,
                    f"{member.get('title')} 将结果回传主管",
                ))
            return {
                "outputs": outputs,
                "events": events,
                "execution_order": execution_order,
            }

        def summarize(state: MultiAgentRunState) -> dict[str, Any]:
            member_results = state.get("outputs") or {}
            incomplete_members = [
                member_id
                for member_id in member_ids
                if not self._is_multi_agent_result_ready(member_results.get(member_id))
            ]
            if incomplete_members:
                output, events = self._blocked_multi_agent_output(
                    "supervisor",
                    supervisor,
                    incomplete_members,
                    event_sink=event_sink,
                )
                return {
                    "outputs": {supervisor_id: output},
                    "events": events,
                    "execution_order": [supervisor_id],
                    "termination_reason": "incomplete_member_delivery",
                }
            member_outputs = [
                str(member_results.get(member_id, {}).get("summary") or "")
                for member_id in member_ids
            ]
            output, events = self._invoke_multi_agent_agent(
                "supervisor",
                supervisor,
                task,
                member_outputs,
                member_ids,
                account,
                "所有 Subagent 已返回。请综合它们的结果，直接给出最终答复，不要再次派单。",
                runtime_by_node=runtime_by_node,
                event_sink=event_sink,
            )
            output["phase"] = "final_summary"
            return {
                "outputs": {supervisor_id: output},
                "events": events,
                "execution_order": [supervisor_id],
                "termination_reason": "supervisor_completed",
            }

        builder = StateGraph(MultiAgentRunState)
        builder.add_node("dispatch_members", dispatch_members)
        builder.add_node("supervisor_summary", summarize)
        builder.add_edge(START, "dispatch_members")
        builder.add_edge("dispatch_members", "supervisor_summary")
        builder.add_edge("supervisor_summary", END)
        final_state = cast(MultiAgentRunState, builder.compile().invoke({
            "task": task,
            "mode": "supervisor",
            "outputs": {},
            "events": [],
            "execution_order": [],
        }))
        return self._build_multi_agent_execution_result(
            "supervisor", graph, task, final_state, supervisor_id, "supervisor_completed",
        )

    def _execute_hierarchical_multi_agent(
            self,
            graph: dict[str, Any],
            task: str,
            account: Account,
            runtime_by_node: dict[str, dict[str, Any]] | None = None,
            event_sink: Callable[[dict[str, Any]], None] | None = None,
    ) -> dict[str, Any]:
        """Hierarchical：系统按树中稳定职责下发子任务，完成结果逐层向上汇总。"""
        agent_nodes = self._multi_agent_nodes_by_id(graph)
        root_id = str((graph.get("mode_config") or {}).get("root_agent_id") or "")
        children_by_parent: dict[str, list[str]] = {node_id: [] for node_id in agent_nodes}
        for edge in graph.get("edges", []):
            children_by_parent[str(edge.get("source"))].append(str(edge.get("target")))

        def run_hierarchy(state: MultiAgentRunState) -> dict[str, Any]:
            del state
            outputs: dict[str, dict[str, Any]] = {}
            events: list[dict[str, Any]] = []
            execution_order: list[str] = []

            def execute_node(node_id: str, parent_id: str = "") -> None:
                node = agent_nodes[node_id]
                child_ids = children_by_parent.get(node_id, [])
                if parent_id:
                    events.append(self._multi_agent_relation_event(
                        "dispatch", parent_id, node_id,
                        f"系统按层级职责向 {node.get('title')} 分配子任务",
                    ))
                if child_ids:
                    for child_id in child_ids:
                        execute_node(child_id, node_id)
                    incomplete_children = [
                        child_id
                        for child_id in child_ids
                        if not self._is_multi_agent_result_ready(outputs.get(child_id))
                    ]
                    if incomplete_children:
                        blocked_output, blocked_events = self._blocked_multi_agent_output(
                            "hierarchical",
                            node,
                            incomplete_children,
                            event_sink=event_sink,
                        )
                        outputs[node_id] = blocked_output
                        events.extend(blocked_events)
                        execution_order.append(node_id)
                        if parent_id:
                            events.append(self._multi_agent_relation_event(
                                "return", node_id, parent_id,
                                f"{node.get('title')} 因下级未交付完成结果而未形成可回传结论",
                            ))
                        return
                    child_outputs = [
                        str(outputs.get(child_id, {}).get("summary") or "")
                        for child_id in child_ids
                    ]
                    summary_output, summary_events = self._invoke_multi_agent_agent(
                        "hierarchical",
                        node,
                        task,
                        child_outputs,
                        child_ids,
                        account,
                        "直接下级已完成并回传。请基于这些完成结果，交付你本层完整结论；"
                        "若有上级，该结论将直接交给上级，否则它就是最终交付。不要输出派单计划。",
                        runtime_by_node=runtime_by_node,
                        event_sink=event_sink,
                    )
                    summary_output["phase"] = "completed_team_delivery"
                    outputs[node_id] = summary_output
                    events.extend(summary_events)
                    execution_order.append(node_id)
                else:
                    output, node_events = self._invoke_multi_agent_agent(
                        "hierarchical", node, task, [], [parent_id] if parent_id else [], account,
                        runtime_by_node=runtime_by_node,
                        event_sink=event_sink,
                    )
                    outputs[node_id] = output
                    events.extend(node_events)
                    execution_order.append(node_id)
                if parent_id:
                    events.append(self._multi_agent_relation_event(
                        "return", node_id, parent_id,
                        f"{node.get('title')} 将结果逐层回传",
                    ))

            execute_node(root_id)
            return {
                "outputs": outputs,
                "events": events,
                "execution_order": execution_order,
                "termination_reason": "hierarchy_completed",
            }

        builder = StateGraph(MultiAgentRunState)
        builder.add_node("hierarchy", run_hierarchy)
        builder.add_edge(START, "hierarchy")
        builder.add_edge("hierarchy", END)
        final_state = cast(MultiAgentRunState, builder.compile().invoke({
            "task": task,
            "mode": "hierarchical",
            "outputs": {},
            "events": [],
            "execution_order": [],
        }))
        return self._build_multi_agent_execution_result(
            "hierarchical", graph, task, final_state, root_id, "hierarchy_completed",
        )

    def _execute_swarm_multi_agent(
            self,
            graph: dict[str, Any],
            task: str,
            account: Account,
            runtime_by_node: dict[str, dict[str, Any]] | None = None,
            event_sink: Callable[[dict[str, Any]], None] | None = None,
    ) -> dict[str, Any]:
        """Swarm：同一清晰任务在已选角色间受预算限制地移交，末角色直接交付。"""
        agent_nodes = self._multi_agent_nodes_by_id(graph)
        mode_config = graph.get("mode_config") or {}
        entry_id = str(mode_config.get("entry_agent_id") or "")
        try:
            max_handoffs = int(
                mode_config.get("handoff_budget")
                or mode_config.get("max_handoffs")
                or 25
            )
        except (TypeError, ValueError):
            max_handoffs = 25
        max_handoffs = max(1, min(max_handoffs, 25))
        outgoing: dict[str, list[dict[str, Any]]] = {node_id: [] for node_id in agent_nodes}
        for edge in graph.get("edges", []):
            outgoing[str(edge.get("source"))].append(edge)

        def swarm_step(state: MultiAgentRunState) -> dict[str, Any]:
            active_id = str(state.get("active_agent_id") or entry_id)
            active = agent_nodes[active_id]
            allowed_edges = outgoing.get(active_id, [])
            allowed_targets = [
                {
                    "id": str(edge.get("target")),
                    "title": agent_nodes[str(edge.get("target"))].get("title"),
                    "condition": edge.get("condition") or "",
                }
                for edge in allowed_edges
            ]
            instruction = (
                "你是当前接手用户同一任务的 Agent。优先直接完成并交付可给用户看的结果。\n"
                f"如确实必须移交，允许的目标为：{json.dumps(allowed_targets, ensure_ascii=False)}\n"
                "移交不是普通任务结果；请在回复第一行使用控制指令 `HANDOFF: <目标 Agent ID>`，"
                "随后给出已完成的处理信息与移交原因。只能选择上述目标。"
                "若不移交，直接输出最终答复；不要输出 JSON 或执行计划。"
            )
            previous_outputs = [
                str(item.get("summary") or "")
                for item in (state.get("outputs") or {}).values()
                if item.get("summary")
            ]
            output, events = self._invoke_multi_agent_agent(
                "swarm", active, task, previous_outputs, [], account, instruction,
                runtime_by_node=runtime_by_node,
                event_sink=event_sink,
            )
            raw_answer = str(output.get("answer") or "").strip()
            handoff_match = re.match(r"^HANDOFF:\s*([^\n\r]+)", raw_answer, flags=re.IGNORECASE)
            requested_target = handoff_match.group(1).strip() if handoff_match else ""
            if handoff_match:
                handoff_context = raw_answer[handoff_match.end():].strip()
                output["answer"] = handoff_context
                output["summary"] = handoff_context or f"{active.get('title')} 请求移交"
                output["handoff_requested"] = True
            allowed_ids = [str(edge.get("target")) for edge in allowed_edges]
            next_agent_id = requested_target if requested_target in allowed_ids else ""
            if not next_agent_id and requested_target:
                matching_target_ids = [
                    target_id
                    for target_id in allowed_ids
                    if str(agent_nodes[target_id].get("title") or "").strip() == requested_target
                ]
                if len(matching_target_ids) == 1:
                    next_agent_id = matching_target_ids[0]
            rounds = int(state.get("rounds") or 0) + 1
            if requested_target and not next_agent_id:
                output["error"] = "Swarm 请求移交到未授权或不存在的 Agent"
                output["node_status"] = NodeStatus.FAILED.value
            elif next_agent_id and rounds > max_handoffs:
                output["error"] = "Swarm 已达到 handoff_budget，未获得最终答复"
                output["node_status"] = NodeStatus.FAILED.value
            result: dict[str, Any] = {
                "outputs": {active_id: output},
                "events": events,
                "execution_order": [active_id],
                "rounds": rounds,
                "active_agent_id": next_agent_id if next_agent_id and rounds <= max_handoffs else active_id,
            }
            if next_agent_id and rounds <= max_handoffs:
                result["events"] = [
                    *events,
                    self._multi_agent_relation_event(
                        "handoff", active_id, next_agent_id,
                        output.get("summary") or f"{active.get('title')} 移交控制权",
                    ),
                ]
            else:
                result["termination_reason"] = (
                    "handoff_budget_exhausted" if next_agent_id and rounds > max_handoffs
                    else "invalid_handoff" if requested_target else "active_agent_completed"
                )
            return result

        def route_swarm(state: MultiAgentRunState) -> str:
            if state.get("termination_reason"):
                return END
            return "swarm_step"

        builder = StateGraph(MultiAgentRunState)
        builder.add_node("swarm_step", swarm_step)
        builder.add_edge(START, "swarm_step")
        builder.add_conditional_edges("swarm_step", route_swarm, {
            "swarm_step": "swarm_step",
            END: END,
        })
        final_state = cast(MultiAgentRunState, builder.compile().invoke({
            "task": task,
            "mode": "swarm",
            "outputs": {},
            "events": [],
            "execution_order": [],
            "active_agent_id": entry_id,
            "rounds": 0,
            "termination_reason": "",
        }))
        final_agent_id = str(final_state.get("active_agent_id") or entry_id)
        return self._build_multi_agent_execution_result(
            "swarm",
            graph,
            task,
            final_state,
            final_agent_id,
            str(final_state.get("termination_reason") or "active_agent_completed"),
        )

    def _build_multi_agent_execution_result(
            self,
            mode: str,
            graph: dict[str, Any],
            task: str,
            final_state: MultiAgentRunState,
            final_agent_id: str,
            termination_reason: str,
    ) -> dict[str, Any]:
        """把不同模式的 LangGraph 状态归一成前端运行看板协议。"""
        outputs = final_state.get("outputs") or {}
        events = final_state.get("events") or []
        node_by_id = self._multi_agent_nodes_by_id(graph)
        execution_order = final_state.get("execution_order") or list(node_by_id)
        ordered_ids = list(dict.fromkeys(execution_order))
        for node_id in node_by_id:
            if node_id not in ordered_ids:
                ordered_ids.append(node_id)
        ordered_nodes = [node_by_id[node_id] for node_id in ordered_ids]
        final_output = self._summarize_multi_agent_final_output(
            mode,
            task,
            ordered_nodes,
            outputs,
            final_agent_id=final_agent_id,
        )
        node_results = []
        for node in ordered_nodes:
            node_id = str(node.get("id"))
            node_output = outputs.get(node_id, {})
            node_executed = bool(node_output)
            node_results.append({
                "node_data": {
                    "id": node_id,
                    "node_type": "agent",
                    "title": node.get("title") or "Agent",
                },
                "status": (
                    node_output.get("node_status") or NodeStatus.SUCCEEDED.value
                    if node_executed else "skipped"
                ),
                "inputs": node_output.get("inputs", {}),
                "outputs": {
                    "summary": node_output.get("summary", ""),
                    "answer": node_output.get("answer", ""),
                    "role": node.get("agent_role") or node.get("agent_kind") or "agent",
                    "events": [event for event in events if event.get("source_agent") == node_id],
                    "result": {
                        "metrics": node_output.get("metrics") or {},
                        "result_source": node_output.get("result_source", ""),
                        "source_app": node_output.get("source_app") or {},
                        "agent_thoughts": node_output.get("agent_thoughts") or [],
                        "service_returned": bool(node_output.get("service_returned")),
                        "result_recorded": bool(node_output.get("result_recorded")),
                        "technical_validated": node_output.get("technical_validated"),
                        "delivery_status": node_output.get("delivery_status", ""),
                        "delivery_reason": node_output.get("delivery_reason", ""),
                    },
                },
                "latency": float(node_output.get("latency") or 0),
                "error": node_output.get("error", ""),
            })
        events.append({
            "event_type": "final_output",
            "status": "failed" if any(item.get("status") == NodeStatus.FAILED.value for item in node_results) else "succeeded",
            "summary": final_output.get("summary", ""),
            "source_agent": final_agent_id,
            "target_agent": "",
            "timestamp": int(datetime.now().timestamp()),
        })
        events.append({
            "event_type": "terminated",
            "status": "failed" if any(item.get("status") == NodeStatus.FAILED.value for item in node_results) else "succeeded",
            "summary": "编排存在失败 Agent" if any(item.get("status") == NodeStatus.FAILED.value for item in node_results) else "编排达到正常终止条件",
            "source_agent": final_agent_id,
            "target_agent": "",
            "timestamp": int(datetime.now().timestamp()),
        })
        return {
            "task": task,
            "mode": mode,
            "events": events,
            "agent_outputs": outputs,
            "final_output": final_output,
            "node_results": node_results,
            "termination_reason": termination_reason,
            "active_agent_id": final_agent_id if mode == "swarm" else "",
        }

    def _build_multi_agent_node_runner(
            self,
            mode: str,
            node: dict[str, Any],
            graph: dict[str, Any],
            account: Account,
            runtime_by_node: dict[str, dict[str, Any]] | None = None,
            event_sink: Callable[[dict[str, Any]], None] | None = None,
    ):
        def run_agent(state: MultiAgentRunState) -> dict[str, Any]:
            node_id = str(node.get("id"))
            incoming_ids = self._incoming_agent_ids(graph, node_id)
            available_outputs = state.get("outputs") or {}
            incomplete_inputs = [
                agent_id
                for agent_id in incoming_ids
                if not self._is_multi_agent_result_ready(available_outputs.get(agent_id))
            ]
            if incomplete_inputs:
                output, events = self._blocked_multi_agent_output(
                    mode,
                    node,
                    incomplete_inputs,
                    event_sink=event_sink,
                )
                return {
                    "outputs": {node_id: output},
                    "events": events,
                    "execution_order": [node_id],
                }
            previous_outputs = [
                available_outputs.get(agent_id, {}).get("summary", "")
                for agent_id in incoming_ids
            ]
            previous_outputs = [item for item in previous_outputs if item]
            output, events = self._invoke_multi_agent_agent(
                mode,
                node,
                state.get("task", ""),
                previous_outputs,
                incoming_ids,
                account,
                runtime_by_node=runtime_by_node,
                event_sink=event_sink,
            )
            relation_events = [
                self._multi_agent_relation_event(
                    "dispatch",
                    source_agent,
                    node_id,
                    f"{source_agent} -> {node.get('title') or 'Agent'}",
                    float(output.get("latency") or 0),
                )
                for source_agent in incoming_ids
            ]
            return {
                "outputs": {node_id: output},
                "events": [*relation_events, *events],
                "execution_order": [node_id],
            }
        return run_agent

    @staticmethod
    def _is_multi_agent_result_ready(output: dict[str, Any] | None) -> bool:
        return bool(
            output
            and output.get("node_status") == NodeStatus.SUCCEEDED.value
            and output.get("result_recorded") is True
        )

    def _blocked_multi_agent_output(
            self,
            mode: str,
            node: dict[str, Any],
            incomplete_agent_ids: list[str],
            *,
            event_sink: Callable[[dict[str, Any]], None] | None = None,
    ) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        """不把未完成结果传给下游；记录被阻断的角色而不伪造服务调用。"""
        node_id = str(node.get("id") or "")
        title = str(node.get("title") or "Agent")
        error = "关联 Agent 未提交完成结果，本角色未执行"
        output = {
            "agent_id": node_id,
            "title": title,
            "role": str(node.get("agent_role") or node.get("agent_kind") or "agent"),
            "inputs": {"blocked_by_agents": incomplete_agent_ids},
            "summary": error,
            "answer": "",
            "error": error,
            "status": "blocked",
            "node_status": NodeStatus.FAILED.value,
            "service_returned": False,
            "result_recorded": False,
            "technical_validated": None,
            "delivery_status": "blocked",
            "delivery_reason": error,
            "latency": 0,
            "metrics": {},
            "source_app": {},
            "agent_thoughts": [],
            "result_source": "multi_agent_orchestration",
        }
        if event_sink:
            event_sink(AgentSeekMultiAgentEventAdapter.node_completed(mode, node, output))
        timestamp = int(datetime.now().timestamp())
        return output, [{
            "event_type": "result_blocked",
            "status": "failed",
            "source_agent": node_id,
            "target_agent": "",
            "summary": error,
            "timestamp": timestamp,
        }]

    @staticmethod
    def _describe_multi_agent_runtime_tools(runtime: dict[str, Any] | None) -> list[dict[str, str]]:
        """仅从本次已准备的服务运行对象读取工具说明，不复制或改写服务配置。"""
        agent = (runtime or {}).get("agent")
        agent_config = getattr(agent, "agent_config", None)
        tools = getattr(agent_config, "tools", []) or []
        descriptions: list[dict[str, str]] = []
        for tool in tools:
            name = str(getattr(tool, "name", "") or "").strip()
            if not name:
                continue
            descriptions.append({
                "name": name,
                "description": str(getattr(tool, "description", "") or "").strip(),
            })
        return descriptions

    @staticmethod
    def _enable_multi_agent_single_tool_execution(
            runtime: dict[str, Any] | None,
            available_tools: list[dict[str, str]],
    ) -> None:
        """单能力节点首轮强制真实调用，后续轮次继续使用原 Agent 的自主收口。"""
        tool_names = [
            str(item.get("name") or "").strip()
            for item in available_tools
            if str(item.get("name") or "").strip()
        ]
        agent_config = getattr((runtime or {}).get("agent"), "agent_config", None)
        if agent_config is not None:
            agent_config.forced_first_tool_name = tool_names[0] if len(tool_names) == 1 else ""

    def _invoke_multi_agent_agent(
            self,
            mode: str,
            node: dict[str, Any],
            task: str,
            previous_outputs: list[str],
            incoming_ids: list[str],
            account: Account,
            instruction: str = "",
            runtime_by_node: dict[str, dict[str, Any]] | None = None,
            event_sink: Callable[[dict[str, Any]], None] | None = None,
    ) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        """调用一个已发布对话服务，并生成统一 Agent 输出与运行事件。"""
        started_at = time.perf_counter()
        node_id = str(node.get("id"))
        role = str(node.get("agent_role") or node.get("agent_kind") or "agent")
        title = str(node.get("title") or "Agent")
        role_task = self._build_multi_agent_role_task(mode, node, task)
        prepared_runtime = (runtime_by_node or {}).get(node_id)
        available_tools = self._describe_multi_agent_runtime_tools(prepared_runtime)
        self._enable_multi_agent_single_tool_execution(prepared_runtime, available_tools)
        agent_query = self._build_multi_agent_agent_query(
            mode,
            node,
            task,
            previous_outputs,
            available_tools,
        )
        if instruction:
            agent_query = f"{agent_query}\n\n本轮额外要求:\n{instruction}"
        if event_sink:
            event_sink(AgentSeekMultiAgentEventAdapter.node_started(mode, node, role_task))
        def emit_agent_progress(thought: dict[str, Any]) -> None:
            if event_sink:
                event_sink(AgentSeekMultiAgentEventAdapter.agent_progress(mode, node, thought))
        try:
            if prepared_runtime:
                agent_result = self.chat_service_service.run_prepared_chat_service_agent_once(
                    prepared_runtime,
                    agent_query,
                    event_listener=emit_agent_progress,
                )
            else:
                agent_result = self.chat_service_service.run_chat_service_agent_once(
                    node.get("chat_service_id"),
                    account,
                    agent_query,
                    use_debug_memory=False,
                    require_published=True,
                )
        except Exception as exc:
            latency = time.perf_counter() - started_at
            error = str(exc).strip() or exc.__class__.__name__
            failed_output = {
                "agent_id": node_id,
                "title": title,
                "role": role,
                "summary": error,
                "answer": "",
                "error": error,
                "status": "error",
                "node_status": NodeStatus.FAILED.value,
                "latency": latency,
                "metrics": {},
                "source_app": {},
                "agent_thoughts": [],
                "result_source": "chat_service_agent",
            }
            if event_sink:
                event_sink(AgentSeekMultiAgentEventAdapter.node_completed(mode, node, failed_output))
            raise
        latency = time.perf_counter() - started_at
        error = str(agent_result.get("error") or "")
        status = str(agent_result.get("status") or "")
        failed = bool(error) or status in {"error", "timeout", "stop"}
        summary = str(agent_result.get("answer") or "").strip()
        if not summary and failed:
            summary = error
        delivery_status, delivery_reason = self._classify_multi_agent_delivery(summary)
        if not summary:
            summary = f"{title} 已完成，但没有返回文本答案。"
        if not failed and delivery_status != "delivered":
            failed = True
            error = delivery_reason
        output = {
            "agent_id": node_id,
            "title": title,
            "role": role,
            "inputs": {
                "task": task,
                "role_task": role_task,
                "available_tools": available_tools,
                "agent_query": agent_query,
                "from_agents": incoming_ids,
                "context": previous_outputs,
            },
            "summary": summary,
            "answer": agent_result.get("answer") or "",
            "error": error,
            "status": status,
            "node_status": NodeStatus.FAILED.value if failed else NodeStatus.SUCCEEDED.value,
            "service_returned": not bool(agent_result.get("error")) and status not in {"error", "timeout", "stop"},
            "result_recorded": not failed,
            # 当前 MVP 只记录实际已有工具产生的技术证据，不做语义评分或自动判优。
            "technical_validated": None,
            "delivery_status": delivery_status,
            "delivery_reason": delivery_reason,
            "latency": latency,
            "metrics": agent_result.get("metrics") or {},
            "source_app": agent_result.get("source_app") or {},
            "agent_thoughts": agent_result.get("agent_thoughts") or [],
            "result_source": "chat_service_agent",
        }
        if event_sink:
            event_sink(AgentSeekMultiAgentEventAdapter.node_completed(mode, node, output))
        timestamp = int(datetime.now().timestamp())
        events: list[dict[str, Any]] = [{
            "event_type": "agent_started",
            "status": "running",
            "source_agent": node_id,
            "target_agent": "",
            "summary": f"{title} 开始处理",
            "timestamp": timestamp,
        }]
        for thought in output["agent_thoughts"]:
            tool_name = str(thought.get("tool") or "")
            event_type = str(thought.get("event") or "")
            if not tool_name and event_type not in {"agent_action", "dataset_retrieval"}:
                continue
            events.append({
                "event_type": "tool_call",
                "status": "succeeded",
                "source_agent": node_id,
                "target_agent": "",
                "summary": tool_name or event_type,
                "latency": thought.get("latency") or 0,
                "timestamp": timestamp,
            })
        events.append({
            "event_type": "service_returned",
            "status": "failed" if failed else "succeeded",
            "source_agent": node_id,
            "target_agent": "",
            "summary": "对话服务已返回终态结果",
            "latency": latency,
            "timestamp": timestamp,
        })
        events.append({
            "event_type": "result_recorded",
            "status": "failed" if failed else "succeeded",
            "source_agent": node_id,
            "target_agent": "",
            "summary": delivery_reason,
            "latency": latency,
            "timestamp": timestamp,
        })
        events.append({
            "event_type": "agent_output",
            "status": "failed" if failed else "succeeded",
            "source_agent": node_id,
            "target_agent": "",
            "summary": summary,
            "latency": latency,
            "timestamp": timestamp,
        })
        return output, events

    @staticmethod
    def _multi_agent_relation_event(
            event_type: str,
            source_agent: str,
            target_agent: str,
            summary: str,
            latency: float = 0,
    ) -> dict[str, Any]:
        return {
            "event_type": event_type,
            "status": "succeeded",
            "source_agent": source_agent,
            "target_agent": target_agent,
            "summary": summary,
            "latency": latency,
            "timestamp": int(datetime.now().timestamp()),
        }

    @staticmethod
    def _extract_multi_agent_json(raw: str) -> dict[str, Any]:
        """从模型回答中提取首个 JSON 对象；失败时由各模式采用安全兜底。"""
        text = str(raw or "").strip()
        if text.startswith("```"):
            text = text.removeprefix("```json").removeprefix("```")
            text = text.removesuffix("```").strip()
        candidates = [text]
        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end > start:
            candidates.append(text[start:end + 1])
        for candidate in candidates:
            try:
                parsed = json.loads(candidate)
            except (TypeError, ValueError):
                continue
            if isinstance(parsed, dict):
                return parsed
        return {}

    @staticmethod
    def _multi_agent_nodes_by_id(graph: dict[str, Any]) -> dict[str, dict[str, Any]]:
        return {
            str(node.get("id")): node
            for node in graph.get("nodes", [])
            if isinstance(node, dict) and node.get("node_type") == "agent" and node.get("id")
        }

    @staticmethod
    def _build_multi_agent_role_task(mode: str, node: dict[str, Any], task: str) -> str:
        """由已确认的总任务、固定职责和关系生成可追溯的角色任务。"""
        title = str(node.get("title") or "Agent")
        role = str(node.get("agent_role") or node.get("agent_kind") or "agent")
        goal = str(node.get("agent_goal") or node.get("description") or "完成本角色负责的工作")
        return (
            f"在 {mode} 编排中，{title}（{role}）负责：{goal}。\n"
            f"围绕用户本次任务完成本角色可直接交接的结果：{task}"
        )

    @staticmethod
    def _build_multi_agent_agent_query(
            mode: str,
            node: dict[str, Any],
            task: str,
            previous_outputs: list[str],
            available_tools: list[dict[str, str]] | None = None,
    ) -> str:
        title = str(node.get("title") or "Agent")
        role = str(node.get("agent_role") or node.get("agent_kind") or "agent")
        goal = str(node.get("agent_goal") or node.get("description") or "")
        context = "\n\n".join([
            f"已完成的关联 Agent 结果 {index + 1}:\n{output}"
            for index, output in enumerate(previous_outputs)
            if output
        ])
        context_block = context or "暂无已完成的关联 Agent 结果，这是本次编排中的首个可执行 Agent。"
        tool_names = [
            str(item.get("name") or "").strip()
            for item in (available_tools or [])
            if str(item.get("name") or "").strip()
        ]
        # 单能力节点的职责已由人完成配置，直接给出短执行请求，避免模型把冗长的编排说明
        # 误当作“待执行计划”。多能力节点不猜测工具顺序，仍由其服务预设决定如何完成任务。
        if len(tool_names) == 1:
            tool_name = tool_names[0]
            if tool_name == "dataset_retrieval":
                return (
                    "不要解释或列计划。请立刻调用已绑定的 `dataset_retrieval` 工具，"
                    f"查询“{task[:80]}”。"
                    "只根据工具真实返回值交付本节点完成结果。"
                )
            return (
                "不要解释或列计划。请立刻调用已绑定的 "
                f"`{tool_name}` 工具，使用用户任务和已完成上游结果填入必要参数：{task}。"
                "只根据工具真实返回值交付本节点完成结果。"
            )
        return (
            f"你是 {title}（{role}）。本节点职责：{goal}。\n"
            f"用户任务：{task}\n"
            f"已完成的上游结果：{context_block}\n\n"
            "请按你已绑定服务的预设、知识库和工具完成这个节点的工作，并交付可直接给下游使用的完整结果。"
            "如需使用工具，必须基于真实返回值完成交付；不要输出执行计划、不要改写角色关系或自行派单。"
        )

    def _order_multi_agent_nodes(
            self,
            mode: str,
            graph: dict[str, Any],
            agent_nodes: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        node_by_id = {str(node.get("id")): node for node in graph.get("nodes", []) if isinstance(node, dict)}
        agent_ids = {str(node.get("id")) for node in agent_nodes}
        indegree = {node_id: 0 for node_id in agent_ids}
        outgoing = {node_id: [] for node_id in agent_ids}
        for edge in graph.get("edges", []):
            source = str(edge.get("source"))
            target = str(edge.get("target"))
            source_node = node_by_id.get(source, {})
            if source_node.get("node_type") == "start" and target in agent_ids:
                continue
            if source in agent_ids and target in agent_ids:
                outgoing[source].append(target)
                indegree[target] += 1
        ordered_ids: list[str] = []
        queue = sorted(
            [node_id for node_id, count in indegree.items() if count == 0],
            key=lambda item: self._node_sort_position(node_by_id.get(item, {})),
        )
        while queue:
            current = queue.pop(0)
            ordered_ids.append(current)
            for target in sorted(outgoing.get(current, []), key=lambda item: self._node_sort_position(node_by_id.get(item, {}))):
                indegree[target] -= 1
                if indegree[target] == 0:
                    queue.append(target)
        if len(ordered_ids) != len(agent_ids) or mode == "swarm":
            ordered_ids = [
                str(node.get("id"))
                for node in sorted(agent_nodes, key=self._node_sort_position)
                if node.get("id")
            ]
        return [node_by_id[node_id] for node_id in ordered_ids if node_id in node_by_id]

    @staticmethod
    def _node_sort_position(node: dict[str, Any]) -> tuple[float, float]:
        raw_position = node.get("position")
        position: dict[str, Any] = raw_position if isinstance(raw_position, dict) else {}
        return (float(position.get("x") or 0), float(position.get("y") or 0))

    @staticmethod
    def _incoming_agent_ids(graph: dict[str, Any], node_id: str) -> list[str]:
        node_by_id = {
            str(node.get("id")): node
            for node in graph.get("nodes", [])
            if isinstance(node, dict) and node.get("id")
        }
        incoming = []
        for edge in graph.get("edges", []):
            if str(edge.get("target")) != node_id:
                continue
            source = str(edge.get("source"))
            if node_by_id.get(source, {}).get("node_type") == "agent":
                incoming.append(source)
        return incoming

    @staticmethod
    def _summarize_multi_agent_final_output(
            mode: str,
            task: str,
            ordered_nodes: list[dict[str, Any]],
            outputs: dict[str, dict[str, Any]],
            final_agent_id: str | None = None,
    ) -> dict[str, Any]:
        resolved_final_agent_id = final_agent_id or str(ordered_nodes[-1].get("id"))
        final_summary = (outputs.get(resolved_final_agent_id) or {}).get("summary", "")
        agent_summaries = [
            {
                "agent_id": str(node.get("id")),
                "title": node.get("title") or "Agent",
                "summary": (outputs.get(str(node.get("id"))) or {}).get("summary", ""),
            }
            for node in ordered_nodes
        ]
        delivery_status, delivery_reason = WorkflowService._classify_multi_agent_delivery(final_summary)
        return {
            "mode": mode,
            "task": task,
            "final_agent_id": resolved_final_agent_id,
            "summary": final_summary,
            # `succeeded` 只代表编排已结束，不能把 Agent 的执行意图误称为可交付结果。
            # 前端据此将过程性文本留在节点输出中，而不是放进“最终输出”。
            "delivery_status": delivery_status,
            "delivery_reason": delivery_reason,
            "agent_summaries": agent_summaries,
        }

    @staticmethod
    def _classify_multi_agent_delivery(summary: str) -> tuple[str, str]:
        """区分真正的末节点交付物与尚未执行的计划性回复。

        这不是对内容质量的自动裁判：没有工具调用的直接回答仍可作为最终结果。
        只在文本明显停留在“接下来要做什么”时，阻止其被误标为最终输出。
        """
        text = str(summary or "").strip()
        if not text:
            return "missing", "末节点没有返回文本结果"
        planning_markers = (
            "首先，我需要", "首先我需要", "我需要检索", "需要检索", "让我先", "接下来我会",
            "我将先", "我会先", "我要先", "我先", "我来执行", "我来综合", "我将按照", "先通过",
            "第一步：", "第一步:", "需要获取", "准备调用", "将调用", "to begin, i need",
            "i need to retrieve", "let me first", "i will first",
        )
        # 只识别回答开头的“将要执行”表述。完整报告中出现“首先”来组织章节，
        # 不能反过来把已交付结果判成未完成。
        normalized_lead = " ".join(text.lower().split())[:280]
        if any(marker in normalized_lead for marker in planning_markers):
            return "incomplete", "末节点只返回了执行计划或工具意图，尚未形成可交付结论"
        return "delivered", "末节点已返回可展示的结果"

    def _create_multi_agent_node_debug_record(
            self,
            orchestration: MultiAgentOrchestration,
            account: Account,
            workflow_result_id: UUID,
            node_result: dict[str, Any],
            run_inputs: dict[str, Any],
            position: int,
    ) -> WorkflowNodeDebugRecord:
        node_data = node_result.get("node_data") or {}
        return self.create(WorkflowNodeDebugRecord, **{
            "account_id": account.id,
            "workflow_id": orchestration.id,
            "workflow_result_id": workflow_result_id,
            "node_id": str(node_data.get("id") or ""),
            "node_type": "agent",
            "node_title": str(node_data.get("title") or f"Agent {position}"),
            "inputs": node_result.get("inputs") or {},
            "outputs": node_result.get("outputs") or {},
            "status": node_result.get("status") or NodeStatus.SUCCEEDED.value,
            "error": node_result.get("error") or "",
            "latency": float(node_result.get("latency") or 0),
            "run_scope": "multi_agent",
            "run_inputs": run_inputs or {},
            "is_pinned": False,
        })

    @staticmethod
    def _workflow_result_created_timestamp(workflow_result: WorkflowResult) -> int:
        created_at = cast(datetime | None, workflow_result.created_at)
        return int(created_at.timestamp()) if created_at else 0

    def _find_multi_agent_result_graph_version(
            self,
            orchestration_id: UUID,
            account: Account,
            workflow_result: WorkflowResult,
    ) -> WorkflowGraphVersion | None:
        """为版本字段落库前的历史运行，按执行时图快照反查对应版本。"""
        result_graph = cast(dict[str, Any], workflow_result.graph or {})
        normalized_result_graph = self._normalize_graph_for_debug(result_graph)
        created_at = cast(datetime | None, workflow_result.created_at)
        filters = [
            WorkflowGraphVersion.workflow_id == orchestration_id,
            WorkflowGraphVersion.account_id == account.id,
        ]
        if created_at:
            filters.append(WorkflowGraphVersion.created_at <= created_at)
        versions = self.db.session.query(WorkflowGraphVersion).filter(*filters).order_by(
            desc(WorkflowGraphVersion.version_number)
        ).all()
        return next(
            (
                version
                for version in versions
                if self._normalize_graph_for_debug(cast(dict[str, Any], version.graph or {}))
                == normalized_result_graph
            ),
            None,
        )

    def _build_multi_agent_trace_payload(
            self,
            orchestration: MultiAgentOrchestration,
            workflow_result: WorkflowResult,
            records: list[Any] | None,
            execution_state: dict[str, Any],
            latency: float,
    ) -> dict[str, Any]:
        raw_events = execution_state.get("events") if isinstance(execution_state, dict) else []
        events: list[dict[str, Any]] = raw_events if isinstance(raw_events, list) else []
        final_output = execution_state.get("final_output") if isinstance(execution_state, dict) else {}
        if records is None:
            records = []
            for node_result in execution_state.get("node_results", []) if isinstance(execution_state, dict) else []:
                node_data = node_result.get("node_data") or {}
                records.append(type("Record", (), {
                    "node_id": str(node_data.get("id") or ""),
                    "node_title": str(node_data.get("title") or ""),
                    "status": node_result.get("status") or "",
                    "latency": float(node_result.get("latency") or 0),
                    "outputs": node_result.get("outputs") or {},
                    "error": node_result.get("error") or "",
                })())
        status_value = workflow_result.status.value if isinstance(workflow_result.status, Enum) else str(workflow_result.status)
        return {
            "workflow_id": str(orchestration.id),
            "workflow_result_id": str(workflow_result.id),
            "mode": orchestration.mode,
            "graph_version_id": execution_state.get("graph_version_id"),
            "graph_version_number": execution_state.get("graph_version_number"),
            "executed_at": self._workflow_result_created_timestamp(workflow_result),
            "status": status_value,
            "termination_reason": (
                "error"
                if status_value == WorkflowResultStatus.FAILED.value
                else str(execution_state.get("termination_reason") or "completed")
            ),
            "latency": latency,
            "run_inputs": execution_state.get("run_inputs") or {},
            "data_flow": [
                {
                    "source_agent": event.get("source_agent", ""),
                    "target_agent": event.get("target_agent", ""),
                    "event_type": event.get("event_type", ""),
                    "status": event.get("status", ""),
                    "latency": event.get("latency", 0),
                    "summary": event.get("summary", ""),
                }
                for event in events
                if event.get("event_type") in {"dispatch", "handoff", "return", "final_output"}
            ],
            "agents": [
                {
                    "agent_id": record.node_id,
                    "title": record.node_title,
                    "status": record.status,
                    "calls": 1,
                    "latency": record.latency,
                    "cost": self._extract_agent_cost(record.outputs),
                    "tool_calls": self._extract_agent_tool_calls(record.outputs),
                    "error": record.error,
                    "final_output": record.outputs,
                }
                for record in records
            ],
            "events": events,
            "final_result": final_output or (records[-1].outputs if records else {}),
        }

    def _build_multi_agent_template_graph(self, mode: str) -> dict[str, Any]:
        node_ids = {
            name: str(uuid.uuid4())
            for name in ["start", "a1", "a2", "a3", "a4", "a5", "a6", "a7", "end"]
        }
        start_node = self._template_start_node(node_ids["start"])

        if mode == "workflow":
            end_node = self._template_end_node(node_ids["end"], node_ids["a3"])
            agent_nodes = [
                self._template_agent_node(node_ids["a1"], "Agent 1", "agent", "workflow", "", node_ids["start"], "query", 260, 90),
                self._template_agent_node(node_ids["a2"], "Agent 2", "agent", "workflow", "", node_ids["a1"], "summary", 560, 90),
                self._template_agent_node(node_ids["a3"], "Agent 3", "agent", "workflow", "", node_ids["a2"], "summary", 860, 90),
            ]
            edges = [
                self._template_edge(node_ids["start"], "start", node_ids["a1"], "agent", "workflow_flow"),
                self._template_edge(node_ids["a1"], "agent", node_ids["a2"], "agent", "workflow_flow"),
                self._template_edge(node_ids["a2"], "agent", node_ids["a3"], "agent", "workflow_flow"),
                self._template_edge(node_ids["a3"], "agent", node_ids["end"], "end", "workflow_flow"),
            ]
            nodes = [start_node, *agent_nodes, end_node]
            mode_config = {
                "start_node_id": node_ids["start"],
                "end_node_id": node_ids["end"],
                "final_output_strategy": "end_node",
            }
        elif mode == "supervisor":
            agent_nodes = [
                self._template_agent_node(node_ids["a1"], "主 Agent", "supervisor", "supervisor", "调用子 Agent 并汇总其返回结果", node_ids["a1"], "summary", 480, 20),
                self._template_agent_node(node_ids["a2"], "子 Agent 1", "subagent", "supervisor", "由主 Agent 调用并返回处理结果", node_ids["a1"], "summary", 300, 240),
                self._template_agent_node(node_ids["a3"], "子 Agent 2", "subagent", "supervisor", "由主 Agent 调用并返回处理结果", node_ids["a1"], "summary", 660, 240),
            ]
            edges = [
                self._template_edge(node_ids["a1"], "agent", node_ids["a2"], "agent", "supervisor_member"),
                self._template_edge(node_ids["a1"], "agent", node_ids["a3"], "agent", "supervisor_member"),
            ]
            nodes = agent_nodes
            mode_config = {
                "supervisor_agent_id": node_ids["a1"],
                "max_dispatch_rounds": 3,
                "final_output_strategy": "supervisor_summary",
            }
        elif mode == "hierarchical":
            agent_nodes = [
                self._template_agent_node(node_ids["a1"], "Agent 1", "supervisor", "hierarchical", "接收任务并向下级 Agent 委派", node_ids["a1"], "summary", 500, 0),
                self._template_agent_node(node_ids["a2"], "Agent 2", "member", "hierarchical", "接收上级输入并向下级 Agent 传递任务", node_ids["a1"], "summary", 260, 180),
                self._template_agent_node(node_ids["a3"], "Agent 3", "member", "hierarchical", "接收上级输入并向下级 Agent 传递任务", node_ids["a1"], "summary", 740, 180),
                self._template_agent_node(node_ids["a4"], "Agent 4", "member", "hierarchical", "接收上级 Agent 任务并返回结果", node_ids["a2"], "summary", 80, 380),
                self._template_agent_node(node_ids["a5"], "Agent 5", "member", "hierarchical", "接收上级 Agent 任务并返回结果", node_ids["a2"], "summary", 340, 380),
                self._template_agent_node(node_ids["a6"], "Agent 6", "member", "hierarchical", "接收上级 Agent 任务并返回结果", node_ids["a3"], "summary", 660, 380),
                self._template_agent_node(node_ids["a7"], "Agent 7", "member", "hierarchical", "接收上级 Agent 任务并返回结果", node_ids["a3"], "summary", 920, 380),
            ]
            edges = [
                self._template_edge(node_ids["a1"], "agent", node_ids["a2"], "agent", "hierarchy_parent"),
                self._template_edge(node_ids["a1"], "agent", node_ids["a3"], "agent", "hierarchy_parent"),
                self._template_edge(node_ids["a2"], "agent", node_ids["a4"], "agent", "hierarchy_parent"),
                self._template_edge(node_ids["a2"], "agent", node_ids["a5"], "agent", "hierarchy_parent"),
                self._template_edge(node_ids["a3"], "agent", node_ids["a6"], "agent", "hierarchy_parent"),
                self._template_edge(node_ids["a3"], "agent", node_ids["a7"], "agent", "hierarchy_parent"),
            ]
            nodes = agent_nodes
            mode_config = {
                "root_agent_id": node_ids["a1"],
                "max_depth": 2,
                "final_output_strategy": "root_summary",
            }
        elif mode == "swarm":
            agent_nodes = [
                self._template_agent_node(node_ids["a1"], "分诊 Agent", "entry", "swarm", "处理清晰任务；确有必要时把当前任务移交给合适专员", node_ids["a1"], "summary", 460, 0),
                self._template_agent_node(node_ids["a2"], "业务专员 Agent", "peer", "swarm", "直接完成业务处理并给出用户可用结论", node_ids["a1"], "summary", 240, 240),
                self._template_agent_node(node_ids["a3"], "技术专员 Agent", "peer", "swarm", "直接完成技术分析或处理并给出用户可用结论", node_ids["a1"], "summary", 680, 240),
            ]
            edges = [
                *[
                    self._template_edge(source, "agent", target, "agent", "handoff")
                    for source in (node_ids["a1"], node_ids["a2"], node_ids["a3"])
                    for target in (node_ids["a1"], node_ids["a2"], node_ids["a3"])
                    if source != target
                ],
            ]
            nodes = agent_nodes
            mode_config = {
                "entry_agent_id": node_ids["a1"],
                "handoff_budget": 25,
                "final_output_strategy": "active_agent",
            }
        else:
            raise ValidateErrorException("多 Agent 模板不存在")

        return {
            "schema_version": 2,
            "mode": mode,
            "mode_config": mode_config,
            "input_config": self._template_multi_agent_input_config(mode),
            "nodes": nodes,
            "edges": edges,
        }

    @staticmethod
    def _template_multi_agent_input_config(mode: str) -> dict[str, Any]:
        """官方模板提供可编辑的任务入口，而不是用一段通用演示文案代替。"""
        configs = {
            "workflow": {
                "title": "销售分析主题与数据材料",
                "description": "输入分析范围、业务口径和期望报告；可附销售报表或历史数据。",
                "placeholder": "例如：分析华东区 2026 年上半年销售数据，找出增长来源、异常波动和下季度建议。",
                "instruction": "请基于上传材料完成销售分析，并交付可直接阅读的报告。",
                "intent_description": "仅处理需要基于销售数据或销售材料进行分析、诊断、预测或生成销售经营报告的任务。",
            },
            "supervisor": {
                "title": "研究主题与参考材料",
                "description": "输入需要研究的主题、已知背景和交付要求；可附参考文件。",
                "placeholder": "例如：调研企业采用多 Agent 系统的主要收益、风险和实施路径，输出研究报告。",
                "instruction": "请基于上传材料完成研究并交付结构化报告。",
                "intent_description": "仅处理需要围绕明确主题开展资料研究、信息核验、观点综合，并输出研究报告或决策摘要的任务。",
            },
            "hierarchical": {
                "title": "软件需求与项目材料",
                "description": "输入待交付的软件目标、边界和验收要求；可附需求文档或合同。",
                "placeholder": "例如：根据附件需求说明，输出可执行的开发方案、实现要点和验收清单。",
                "instruction": "请基于上传材料完成软件交付分析，并给出可执行的最终结果。",
                "intent_description": "仅处理软件需求、技术方案、研发实施、验收清单或项目交付分析类任务。",
            },
            "swarm": {
                "title": "客户请求与相关材料",
                "description": "输入一个清晰的客户问题和预期结果；可附订单、合同或说明文件。",
                "placeholder": "例如：根据附件合同核对客户的退款条件，并给出可直接回复客户的结论。",
                "instruction": "请基于上传材料处理该请求，并给出可直接使用的结论。",
                "intent_description": "仅处理需要多角色协作分诊、核对事实并给出客户问题处理结论的任务。",
            },
        }
        return {
            **configs.get(mode, configs["workflow"]),
            "task_required": True,
            "document_enabled": True,
            "document_required": False,
            "intent_enabled": True,
            "intent_rejection_message": "本次任务与当前多 Agent 编排的适用范围不匹配，未启动任何 Agent。",
        }

    @staticmethod
    def _template_start_node(node_id: str) -> dict[str, Any]:
        return {
            "id": node_id,
            "node_type": "start",
            "title": "开始节点",
            "description": "多 Agent 任务输入",
            "inputs": [{
                "name": "query",
                "description": "待处理任务",
                "required": True,
                "type": "string",
                "value": {"type": "literal", "content": ""},
            }],
            "position": {"x": 0, "y": 90},
        }

    @staticmethod
    def _template_agent_node(
            node_id: str,
            title: str,
            kind: str,
            mode: str,
            goal: str,
            ref_node_id: str,
            ref_var_name: str,
            x: int,
            y: int,
            extra_inputs: list[dict[str, Any]] | None = None,
            handoff: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        return {
            "id": node_id,
            "node_type": "agent",
            "title": title,
            "description": goal,
            "agent_role": kind,
            "agent_goal": goal,
            "agent_kind": kind,
            "collaboration_mode": mode,
            "inputs": [
                WorkflowService._ref_input("task", ref_node_id, ref_var_name),
                *(extra_inputs or []),
            ],
            "outputs": [{
                "name": "summary",
                "description": "Agent 输出摘要",
                "required": True,
                "type": "string",
                "value": {"type": "generated", "content": ""},
            }],
            "tool_scope": [],
            "capability_scope": ["app", "workflow", "mcp"],
            "run_strategy": {
                "max_rounds": 5 if mode == "swarm" else 3,
                "max_concurrency": 2,
                "failure_strategy": "fail_fast",
                "termination_condition": "all_required_agents_completed",
            },
            "handoff": handoff or {},
            "position": {"x": x, "y": y},
        }

    @staticmethod
    def _template_end_node(node_id: str, ref_node_id: str) -> dict[str, Any]:
        return {
            "id": node_id,
            "node_type": "end",
            "title": "结束节点",
            "description": "多 Agent 最终输出",
            "outputs": [WorkflowService._ref_input("result", ref_node_id, "summary")],
            "position": {"x": 1180, "y": 90},
        }

    @staticmethod
    def _template_edge(
            source: str,
            source_type: str,
            target: str,
            target_type: str,
            relation_type: str,
            condition: str = "",
    ) -> dict[str, Any]:
        edge = {
            "id": str(uuid.uuid4()),
            "source": source,
            "source_type": source_type,
            "source_handle_id": None,
            "target": target,
            "target_type": target_type,
            "relation_type": relation_type,
        }
        if condition:
            edge["condition"] = condition
        return edge

    @staticmethod
    def _ref_input(name: str, ref_node_id: str, ref_var_name: str) -> dict[str, Any]:
        return {
            "name": name,
            "description": name,
            "required": True,
            "type": "string",
            "value": {
                "type": "ref",
                "content": {
                    "ref_node_id": ref_node_id,
                    "ref_var_name": ref_var_name,
                },
            },
        }

    @staticmethod
    def _detect_multi_agent_mode(graph: dict[str, Any]) -> str:
        for node in graph.get("nodes", []) if isinstance(graph, dict) else []:
            if isinstance(node, dict) and node.get("node_type") == "agent":
                return str(node.get("collaboration_mode") or "")
        return ""

    @staticmethod
    def _extract_agent_cost(outputs: dict[str, Any]) -> float:
        result = outputs.get("result") or outputs.get("trace") or {}
        if not isinstance(result, dict):
            return 0
        metrics = result.get("metrics") or {}
        try:
            return float(metrics.get("cost") or metrics.get("total_price") or 0)
        except (TypeError, ValueError):
            return 0

    @staticmethod
    def _extract_agent_tool_calls(outputs: dict[str, Any]) -> int:
        result = outputs.get("result") or outputs.get("trace") or {}
        if not isinstance(result, dict):
            return 0
        metrics = result.get("metrics") or {}
        try:
            return int(metrics.get("tool_calls") or 0)
        except (TypeError, ValueError):
            return 0

    def export_workflow_to_yaml(self, workflow_id: UUID, account: Account) -> str:
        """导出指定工作流为YAML格式

        Args:
            workflow_id: 工作流ID
            account: 当前账号信息

        Returns:
            str: YAML格式的工作流配置
        """
        # 1.获取工作流基础信息并校验权限
        workflow = self.get_workflow(workflow_id, account)

        # 2.判断工作流是否发布，只有发布的工作流才能导出
        if workflow.status != WorkflowStatus.PUBLISHED:
            graph_data = workflow.draft_graph
        else:
            graph_data = workflow.graph

        # 3.使用WorkflowConfig校验并格式化工作流配置
        workflow_config = {
            "id": str(uuid.uuid4()),  # 添加唯一ID
            "name": workflow.name,  # 使用工作流显示名称
            "tool_call_name": workflow.tool_call_name,  # 添加工具调用名称
            "description": workflow.description,
            # 节点中的模型身份属于当前账号运行时配置，不随 YAML 导出。
            # 导入时会按目标账号的聊天模型配置重新绑定。
            "nodes": self._strip_exported_model_configs(graph_data.get("nodes", [])),
            "edges": graph_data.get("edges", [])
        }

        # 4.转换为YAML格式
        yaml_content = yaml.dump(workflow_config, allow_unicode=True, sort_keys=False)

        return yaml_content

    def _strip_exported_model_configs(self, value: Any) -> Any:
        """移除工作流 YAML 中不可移植的模型身份，只保留可复用参数。"""
        if isinstance(value, list):
            return [self._strip_exported_model_configs(item) for item in value]
        if not isinstance(value, dict):
            return value

        result = {
            key: self._strip_exported_model_configs(item)
            for key, item in value.items()
        }
        node_type = str(result.get("node_type") or "")
        if node_type in {"llm", "question_classifier", "parameter_extractor"}:
            config_key = "language_model_config" if "language_model_config" in result else "model_config"
            source_config = result.get(config_key)
            result[config_key] = {
                "parameters": source_config.get("parameters", {})
                if isinstance(source_config, dict)
                else {},
            }
        return result

    def import_workflow_from_yaml(self, yaml_content: str, account: Account) -> Workflow:
        """从YAML文件导入工作流

        Args:
            yaml_content: YAML格式的工作流配置
            account: 当前账号信息

        Returns:
            Workflow: 导入的工作流对象
        """
        try:
            # 1.解析YAML内容为字典
            workflow_config = yaml.safe_load(yaml_content)

            # 2.提取工作流配置信息
            display_name = workflow_config.get("name", "")  # 显示名称
            # 如果YAML中有tool_call_name字段就使用它，否则使用name
            tool_call_name = workflow_config.get("tool_call_name", workflow_config.get("name", ""))
            description = workflow_config.get("description", "")
            # 获取YAML中的节点和边
            nodes = workflow_config.get("nodes", [])
            edges = workflow_config.get("edges", [])
            # 3.防止名称冲突，查询是否存在同名工作流
            check_workflow = self.db.session.query(Workflow).filter(
                Workflow.tool_call_name == tool_call_name.strip(),
                Workflow.account_id == account.id,
            ).one_or_none()

            # 如果存在同名工作流，仅为工具调用名称添加后缀
            unique_tool_call_name = tool_call_name
            if check_workflow:
                unique_tool_call_name = f"{tool_call_name}_import_{int(time.time())}"

            # 4.验证YAML中的工作流图结构
            graph_data = {
                "nodes": nodes,
                "edges": edges
            }

            graph_data = self._bind_imported_model_configs(graph_data, cast(UUID, account.id))

            # 4.1 校验导入的工作流图结构
            validated_graph = self._validate_graph(None, graph_data, account)
            self._assert_required_boundary_nodes(validated_graph)

            # 5.创建工作流
            workflow = self.create(Workflow, **{
                **DEFAULT_WORKFLOW_CONFIG,
                "name": display_name,  # 保持原工作流名称不变
                "description": description,
                "account_id": account.id,
                "is_debug_passed": False,
                "status": WorkflowStatus.DRAFT,
                "tool_call_name": unique_tool_call_name.strip(),  # 使用可能添加了后缀的工具调用名称
                "draft_graph": validated_graph
            })

            return workflow
        except Exception as e:
            logging.exception("导入工作流失败: %(error)s", {"error": e})
            raise ValidateErrorException(f"导入工作流失败: {str(e)}")

    def _bind_imported_model_configs(self, value: Any, account_id: UUID) -> Any:
        """将导入工作流中的模型配置绑定到目标账号当前模型。"""
        if isinstance(value, list):
            return [self._bind_imported_model_configs(item, account_id) for item in value]
        if not isinstance(value, dict):
            return value

        result = {
            key: self._bind_imported_model_configs(item, account_id)
            for key, item in value.items()
        }
        node_type = str(result.get("node_type") or "")
        if node_type in {"llm", "question_classifier", "parameter_extractor"}:
            config_key = "language_model_config" if "language_model_config" in result else "model_config"
            source_config = result.get(config_key)
            portable_model_config = {
                "parameters": source_config.get("parameters", {})
                if isinstance(source_config, dict)
                else {},
            }
            result[config_key] = self.language_model_service.resolve_model_config_for_account(
                portable_model_config,
                account_id,
            )
        return result

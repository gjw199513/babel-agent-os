#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/12/21 09:25
@Author  : Open Source Contributors
@File    : workflow_schema.py
"""
from flask_wtf import FlaskForm
from internal.entity.workflow_entity import WorkflowStatus
from marshmallow import Schema, fields, pre_dump
from wtforms import StringField
from wtforms.validators import DataRequired, Length, Regexp, URL, Optional, AnyOf

from internal.core.workflow.entities.workflow_entity import WORKFLOW_CONFIG_NAME_PATTERN
from internal.lib.helper import datetime_to_timestamp
from internal.model import (
    Workflow,
    MultiAgentOrchestration,
    WorkflowNodeDebugRecord,
    WorkflowModelComparison,
    WorkflowRunTrace,
)
from pkg.paginator import PaginatorReq


class CreateWorkflowReq(FlaskForm):
    """创建工作流基础请求"""
    name = StringField("name", validators=[
        DataRequired("工作流名称不能为空"),
        Length(max=50, message="工作流名称长度不能超过50"),
    ])
    tool_call_name = StringField("tool_call_name", validators=[
        DataRequired("英文名称不能为空"),
        Length(max=50, message="英文名称不能超过50个字符"),
        Regexp(WORKFLOW_CONFIG_NAME_PATTERN, message="英文名称仅支持字母、数字和下划线，且以字母/下划线为开头")
    ])
    icon = StringField("icon", validators=[
        DataRequired("工作流图标不能为空"),
        URL(message="工作流图标必须是图片URL地址"),
    ])
    description = StringField("description", validators=[
        DataRequired("工作流描述不能为空"),
        Length(max=1024, message="工作流描述不能超过1024个字符")
    ])


class UpdateWorkflowReq(FlaskForm):
    """创建工作流基础请求"""
    name = StringField("name", validators=[
        DataRequired("工作流名称不能为空"),
        Length(max=50, message="工作流名称长度不能超过50"),
    ])
    tool_call_name = StringField("tool_call_name", validators=[
        DataRequired("英文名称不能为空"),
        Length(max=50, message="英文名称不能超过50个字符"),
        Regexp(WORKFLOW_CONFIG_NAME_PATTERN, message="英文名称仅支持字母、数字和下划线，且以字母/下划线为开头")
    ])
    icon = StringField("icon", validators=[
        DataRequired("工作流图标不能为空"),
        URL(message="工作流图标必须是图片URL地址"),
    ])
    description = StringField("description", validators=[
        DataRequired("工作流描述不能为空"),
        Length(max=1024, message="工作流描述不能超过1024个字符")
    ])


class GetWorkflowResp(Schema):
    """获取工作流详情响应结构"""
    id = fields.UUID(dump_default="")
    name = fields.String(dump_default="")
    tool_call_name = fields.String(dump_default="")
    icon = fields.String(dump_default="")
    description = fields.String(dump_default="")
    status = fields.String(dump_default="")
    is_debug_passed = fields.Boolean(dump_default=False)
    node_count = fields.Integer(dump_default=0)
    published_at = fields.Integer(dump_default=0)
    updated_at = fields.Integer(dump_default=0)
    created_at = fields.Integer(dump_default=0)

    @pre_dump
    def process_data(self, data: Workflow, **kwargs):
        return {
            "id": data.id,
            "name": data.name,
            "tool_call_name": data.tool_call_name,
            "icon": data.icon,
            "description": data.description,
            "status": data.status,
            "is_debug_passed": data.is_debug_passed,
            "node_count": len(data.draft_graph.get("nodes", [])),
            "published_at": datetime_to_timestamp(data.published_at),
            "updated_at": datetime_to_timestamp(data.updated_at),
            "created_at": datetime_to_timestamp(data.created_at),
        }


class GetWorkflowsWithPageReq(PaginatorReq):
    """获取工作流分页列表数据请求结构"""
    status = StringField("status", default="", validators=[
        Optional(),
        AnyOf(WorkflowStatus.__members__.values(), message="工作流状态格式错误")
    ])
    search_word = StringField("search_word", default="", validators=[Optional()])


class GetWorkflowsWithPageResp(Schema):
    """获取工作流分页列表数据响应结构"""
    id = fields.UUID(dump_default="")
    name = fields.String(dump_default="")
    tool_call_name = fields.String(dump_default="")
    icon = fields.String(dump_default="")
    description = fields.String(dump_default="")
    status = fields.String(dump_default="")
    is_debug_passed = fields.Boolean(dump_default=False)
    node_count = fields.Integer(dump_default=0)
    published_at = fields.Integer(dump_default=0)
    updated_at = fields.Integer(dump_default=0)
    created_at = fields.Integer(dump_default=0)

    @pre_dump
    def process_data(self, data: Workflow, **kwargs):
        return {
            "id": data.id,
            "name": data.name,
            "tool_call_name": data.tool_call_name,
            "icon": data.icon,
            "description": data.description,
            "status": data.status,
            "is_debug_passed": data.is_debug_passed,
            "node_count": len(data.graph.get("nodes", [])),
            "published_at": datetime_to_timestamp(data.published_at),
            "updated_at": datetime_to_timestamp(data.updated_at),
            "created_at": datetime_to_timestamp(data.created_at),
        }


class MultiAgentOrchestrationResp(Schema):
    """多 Agent 编排列表响应结构。"""

    id = fields.UUID(dump_default="")
    name = fields.String(dump_default="")
    mode = fields.String(dump_default="")
    icon = fields.String(dump_default="")
    description = fields.String(dump_default="")
    status = fields.String(dump_default="")
    agent_count = fields.Integer(dump_default=0)
    published_at = fields.Integer(dump_default=0)
    updated_at = fields.Integer(dump_default=0)
    created_at = fields.Integer(dump_default=0)

    @pre_dump
    def process_data(self, data: MultiAgentOrchestration, **kwargs):
        return {
            "id": data.id,
            "name": data.name,
            "mode": data.mode,
            "icon": data.icon,
            "description": data.description,
            "status": data.status,
            "agent_count": len([
                node
                for node in (data.draft_graph or {}).get("nodes", [])
                if isinstance(node, dict) and node.get("node_type") == "agent"
            ]),
            "published_at": datetime_to_timestamp(data.published_at),
            "updated_at": datetime_to_timestamp(data.updated_at),
            "created_at": datetime_to_timestamp(data.created_at),
        }


class MultiAgentOrchestrationDetailResp(MultiAgentOrchestrationResp):
    """多 Agent 编排详情响应结构。"""

    graph = fields.Dict(dump_default={})
    draft_graph = fields.Dict(dump_default={})

    @pre_dump
    def process_data(self, data: MultiAgentOrchestration, **kwargs):
        payload = super().process_data(data, **kwargs)
        payload["graph"] = data.graph or {}
        payload["draft_graph"] = data.draft_graph or {}
        return payload


class WorkflowNodeDebugRecordResp(Schema):
    """工作流节点调试记录响应结构。"""

    id = fields.UUID(dump_default="")
    workflow_id = fields.UUID(dump_default="")
    workflow_result_id = fields.UUID(allow_none=True, dump_default=None)
    node_id = fields.String(dump_default="")
    node_type = fields.String(dump_default="")
    node_title = fields.String(dump_default="")
    inputs = fields.Dict(dump_default={})
    outputs = fields.Dict(dump_default={})
    status = fields.String(dump_default="")
    error = fields.String(dump_default="")
    latency = fields.Float(dump_default=0)
    run_scope = fields.String(dump_default="")
    run_inputs = fields.Dict(dump_default={})
    is_pinned = fields.Boolean(dump_default=False)
    updated_at = fields.Integer(dump_default=0)
    created_at = fields.Integer(dump_default=0)

    @pre_dump
    def process_data(self, data: WorkflowNodeDebugRecord, **kwargs):
        return {
            "id": data.id,
            "workflow_id": data.workflow_id,
            "workflow_result_id": data.workflow_result_id,
            "node_id": data.node_id,
            "node_type": data.node_type,
            "node_title": data.node_title,
            "inputs": data.inputs or {},
            "outputs": data.outputs or {},
            "status": data.status,
            "error": data.error,
            "latency": data.latency,
            "run_scope": data.run_scope,
            "run_inputs": data.run_inputs or {},
            "is_pinned": data.is_pinned,
            "updated_at": datetime_to_timestamp(data.updated_at),
            "created_at": datetime_to_timestamp(data.created_at),
        }


class WorkflowModelComparisonResp(Schema):
    """工作流多模型对比记录响应结构。"""

    id = fields.UUID(dump_default="")
    workflow_id = fields.UUID(dump_default="")
    chat_service_id = fields.UUID(allow_none=True, dump_default=None)
    graph_version_id = fields.UUID(allow_none=True, dump_default=None)
    node_id = fields.String(dump_default="")
    node_title = fields.String(dump_default="")
    prompt = fields.String(dump_default="")
    prompt_reference = fields.Dict(dump_default={})
    input_context = fields.Dict(dump_default={})
    model_configs = fields.List(fields.Dict(), dump_default=[])
    results = fields.List(fields.Dict(), dump_default=[])
    condition_hash = fields.String(dump_default="")
    status = fields.String(dump_default="")
    condition_changed = fields.Boolean(dump_default=False)
    change_warning = fields.String(dump_default="")
    is_pinned = fields.Boolean(dump_default=False)
    updated_at = fields.Integer(dump_default=0)
    created_at = fields.Integer(dump_default=0)

    @pre_dump
    def process_data(self, data: WorkflowModelComparison, **kwargs):
        return {
            "id": data.id,
            "workflow_id": data.workflow_id,
            "chat_service_id": data.chat_service_id,
            "graph_version_id": data.graph_version_id,
            "node_id": data.node_id,
            "node_title": data.node_title,
            "prompt": data.prompt,
            "prompt_reference": data.prompt_reference or {},
            "input_context": data.input_context or {},
            "model_configs": data.model_configs or [],
            "results": data.results or [],
            "condition_hash": data.condition_hash,
            "status": data.status,
            "condition_changed": data.condition_changed,
            "change_warning": data.change_warning,
            "is_pinned": data.is_pinned,
            "updated_at": datetime_to_timestamp(data.updated_at),
            "created_at": datetime_to_timestamp(data.created_at),
        }


class WorkflowRunTraceResp(Schema):
    """工作流运行监控历史响应结构。"""

    id = fields.UUID(dump_default="")
    workflow_id = fields.UUID(dump_default="")
    workflow_result_id = fields.UUID(allow_none=True, dump_default=None)
    graph_version_id = fields.UUID(allow_none=True, dump_default=None)
    run_scope = fields.String(dump_default="")
    collector = fields.String(dump_default="")
    source = fields.String(dump_default="")
    status = fields.String(dump_default="")
    inputs = fields.Dict(dump_default={})
    outputs = fields.Dict(dump_default={})
    summary = fields.String(dump_default="")
    error = fields.String(dump_default="")
    node_count = fields.Integer(dump_default=0)
    failed_node_count = fields.Integer(dump_default=0)
    total_latency = fields.Float(dump_default=0)
    slowest_node = fields.Dict(dump_default={})
    metadata = fields.Dict(dump_default={})
    started_at = fields.Integer(dump_default=0)
    finished_at = fields.Integer(dump_default=0)
    updated_at = fields.Integer(dump_default=0)
    created_at = fields.Integer(dump_default=0)

    @pre_dump
    def process_data(self, data: WorkflowRunTrace, **kwargs):
        return {
            "id": data.id,
            "workflow_id": data.workflow_id,
            "workflow_result_id": data.workflow_result_id,
            "graph_version_id": data.graph_version_id,
            "run_scope": data.run_scope,
            "collector": data.collector,
            "source": data.source,
            "status": data.status,
            "inputs": data.inputs or {},
            "outputs": data.outputs or {},
            "summary": data.summary,
            "error": data.error,
            "node_count": data.node_count,
            "failed_node_count": data.failed_node_count,
            "total_latency": data.total_latency,
            "slowest_node": data.slowest_node or {},
            "metadata": data.trace_metadata or {},
            "started_at": datetime_to_timestamp(data.started_at),
            "finished_at": datetime_to_timestamp(data.finished_at),
            "updated_at": datetime_to_timestamp(data.updated_at),
            "created_at": datetime_to_timestamp(data.created_at),
        }

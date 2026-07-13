#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/12/20 19:36
@Author  : Open Source Contributors
@File    : workflow.py
"""
from datetime import datetime

from sqlalchemy import (
    Column,
    String,
    Text,
    Boolean,
    DateTime,
    Float,
    Integer,
    PrimaryKeyConstraint,
    Index,
    UniqueConstraint,
)

from internal.extension.database_extension import db
from internal.lib.id_generator import uuid7
from pkg.sqlalchemy.types import JSONB, UUID


class Workflow(db.Model):
    """工作流模型"""
    __tablename__ = "workflow"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_workflow_id"),
        Index("workflow_account_id_idx", "account_id"),
        Index("workflow_tool_call_name_idx", "tool_call_name"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    account_id = Column(UUID, nullable=False)  # 创建账号id
    name = Column(String(255), nullable=False, default="")  # 工作流名字
    tool_call_name = Column(String(255), nullable=False, default="")  # 工作流工具调用名字
    icon = Column(String(255), nullable=False, default="")  # 工作流图标
    description = Column(Text, nullable=False, default="")  # 对话式服务描述
    graph = Column(JSONB, nullable=False, default=dict)  # 运行时配置
    draft_graph = Column(JSONB, nullable=False, default=dict)  # 草稿图配置
    is_debug_passed = Column(Boolean, nullable=False, default=False)  # 是否调试通过
    status = Column(String(255), nullable=False, default="")  # 工作流状态
    published_at = Column(DateTime, nullable=True)  # 发布时间
    updated_at = Column(
        DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
    )
    created_at = Column(DateTime, nullable=False, default=datetime.now)


class MultiAgentOrchestration(db.Model):
    """多 Agent 编排模型。"""

    __tablename__ = "multi_agent_orchestration"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_multi_agent_orchestration_id"),
        Index("multi_agent_orchestration_account_id_idx", "account_id"),
        Index("multi_agent_orchestration_mode_idx", "mode"),
        Index("multi_agent_orchestration_status_idx", "status"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    account_id = Column(UUID, nullable=False)
    name = Column(String(255), nullable=False, default="")
    mode = Column(String(50), nullable=False, default="")
    icon = Column(String(255), nullable=False, default="")
    description = Column(Text, nullable=False, default="")
    graph = Column(JSONB, nullable=False, default=dict)
    draft_graph = Column(JSONB, nullable=False, default=dict)
    status = Column(String(50), nullable=False, default="draft")
    published_at = Column(DateTime, nullable=True)
    updated_at = Column(
        DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
    )
    created_at = Column(DateTime, nullable=False, default=datetime.now)


class MultiAgentChatServiceReference(db.Model):
    """多 Agent 编排当前生效的对话服务引用。"""

    __tablename__ = "multi_agent_chat_service_reference"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_multi_agent_chat_service_reference_id"),
        UniqueConstraint(
            "orchestration_id",
            "agent_key",
            name="uq_multi_agent_chat_service_reference_orchestration_agent",
        ),
        Index("multi_agent_chat_service_reference_account_id_idx", "account_id"),
        Index("multi_agent_chat_service_reference_chat_service_id_idx", "chat_service_id"),
        Index("multi_agent_chat_service_reference_orchestration_id_idx", "orchestration_id"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    account_id = Column(UUID, nullable=False)
    chat_service_id = Column(UUID, nullable=False)
    orchestration_id = Column(UUID, nullable=False)
    graph_version_id = Column(UUID, nullable=True)
    agent_key = Column(String(255), nullable=False, default="")
    agent_title = Column(String(255), nullable=False, default="")
    chat_service_config_id = Column(UUID, nullable=True)
    config_fingerprint = Column(String(64), nullable=False, default="")
    updated_at = Column(
        DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
    )
    created_at = Column(DateTime, nullable=False, default=datetime.now)


class WorkflowResult(db.Model):
    """工作流存储结果模型"""
    __tablename__ = "workflow_result"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_workflow_result_id"),
        Index("workflow_result_chat_service_id_idx", "chat_service_id"),
        Index("workflow_result_account_id_idx", "account_id"),
        Index("workflow_result_workflow_id_idx", "workflow_id"),
    )

    id = Column(UUID, nullable=False, default=uuid7)  # 结果id
    chat_service_id = Column(UUID, nullable=True)  # 工作流调用的对话式服务 ID，如果为空则代表非应用调用
    account_id = Column(UUID, nullable=False)  # 创建账号id
    workflow_id = Column(UUID, nullable=False)  # 结果关联的工作流id
    graph = Column(JSONB, nullable=False, default=dict)  # 运行时配置
    state = Column(JSONB, nullable=False, default=dict)  # 工作流最终状态
    latency = Column(Float, nullable=False, default=0.0)  # 消息的总耗时
    status = Column(String(255), nullable=False, default="")  # 运行状态
    updated_at = Column(
        DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
    )
    created_at = Column(DateTime, nullable=False, default=datetime.now)


class WorkflowNodeDebugRecord(db.Model):
    """工作流节点调试记录。"""

    __tablename__ = "workflow_node_debug_record"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_workflow_node_debug_record_id"),
        Index("workflow_node_debug_record_account_id_idx", "account_id"),
        Index("workflow_node_debug_record_workflow_id_idx", "workflow_id"),
        Index("workflow_node_debug_record_node_id_idx", "node_id"),
        Index("workflow_node_debug_record_pinned_idx", "is_pinned"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    account_id = Column(UUID, nullable=False)
    workflow_id = Column(UUID, nullable=False)
    workflow_result_id = Column(UUID, nullable=True)
    node_id = Column(String(255), nullable=False, default="")
    node_type = Column(String(255), nullable=False, default="")
    node_title = Column(String(255), nullable=False, default="")
    inputs = Column(JSONB, nullable=False, default=dict)
    outputs = Column(JSONB, nullable=False, default=dict)
    status = Column(String(255), nullable=False, default="")
    error = Column(Text, nullable=False, default="")
    latency = Column(Float, nullable=False, default=0.0)
    run_scope = Column(String(50), nullable=False, default="workflow")
    run_inputs = Column(JSONB, nullable=False, default=dict)
    is_pinned = Column(Boolean, nullable=False, default=False)
    updated_at = Column(
        DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
    )
    created_at = Column(DateTime, nullable=False, default=datetime.now)


class WorkflowGraphVersion(db.Model):
    """Workflow / Graph 版本快照。"""

    __tablename__ = "workflow_graph_version"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_workflow_graph_version_id"),
        Index("workflow_graph_version_account_id_idx", "account_id"),
        Index("workflow_graph_version_workflow_id_idx", "workflow_id"),
        Index("workflow_graph_version_source_idx", "source"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    account_id = Column(UUID, nullable=False)
    workflow_id = Column(UUID, nullable=False)
    version_number = Column(Integer, nullable=False, default=1)
    source = Column(String(50), nullable=False, default="manual_edit")
    commit_message = Column(Text, nullable=False, default="")
    change_summary = Column(JSONB, nullable=False, default=list)
    diff = Column(JSONB, nullable=False, default=dict)
    graph = Column(JSONB, nullable=False, default=dict)
    tags = Column(JSONB, nullable=False, default=list)
    related_context = Column(JSONB, nullable=False, default=dict)
    created_by = Column(UUID, nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.now)


class WorkflowModelComparison(db.Model):
    """工作流 LLM 节点多模型对比记录。"""

    __tablename__ = "workflow_model_comparison"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_workflow_model_comparison_id"),
        Index("workflow_model_comparison_account_id_idx", "account_id"),
        Index("workflow_model_comparison_workflow_id_idx", "workflow_id"),
        Index("workflow_model_comparison_node_id_idx", "node_id"),
        Index("workflow_model_comparison_pinned_idx", "is_pinned"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    account_id = Column(UUID, nullable=False)
    workflow_id = Column(UUID, nullable=False)
    chat_service_id = Column(UUID, nullable=True)
    graph_version_id = Column(UUID, nullable=True)
    node_id = Column(String(255), nullable=False, default="")
    node_title = Column(String(255), nullable=False, default="")
    prompt = Column(Text, nullable=False, default="")
    prompt_reference = Column(JSONB, nullable=False, default=dict)
    input_context = Column(JSONB, nullable=False, default=dict)
    model_configs = Column(JSONB, nullable=False, default=list)
    results = Column(JSONB, nullable=False, default=list)
    condition_hash = Column(String(64), nullable=False, default="")
    status = Column(String(50), nullable=False, default="succeeded")
    condition_changed = Column(Boolean, nullable=False, default=False)
    change_warning = Column(Text, nullable=False, default="")
    is_pinned = Column(Boolean, nullable=False, default=False)
    updated_at = Column(
        DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
    )
    created_at = Column(DateTime, nullable=False, default=datetime.now)


class WorkflowRunTrace(db.Model):
    """Workflow 运行监控记录。"""

    __tablename__ = "workflow_run_trace"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_workflow_run_trace_id"),
        Index("workflow_run_trace_account_id_idx", "account_id"),
        Index("workflow_run_trace_workflow_id_idx", "workflow_id"),
        Index("workflow_run_trace_result_id_idx", "workflow_result_id"),
        Index("workflow_run_trace_status_idx", "status"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    account_id = Column(UUID, nullable=False)
    workflow_id = Column(UUID, nullable=False)
    workflow_result_id = Column(UUID, nullable=True)
    chat_service_id = Column(UUID, nullable=True)
    graph_version_id = Column(UUID, nullable=True)
    run_scope = Column(String(50), nullable=False, default="workflow")
    collector = Column(String(50), nullable=False, default="agentseek")
    source = Column(String(50), nullable=False, default="workflow_debug")
    status = Column(String(50), nullable=False, default="running")
    inputs = Column(JSONB, nullable=False, default=dict)
    outputs = Column(JSONB, nullable=False, default=dict)
    summary = Column(Text, nullable=False, default="")
    error = Column(Text, nullable=False, default="")
    node_count = Column(Integer, nullable=False, default=0)
    failed_node_count = Column(Integer, nullable=False, default=0)
    total_latency = Column(Float, nullable=False, default=0.0)
    slowest_node = Column(JSONB, nullable=False, default=dict)
    trace_metadata = Column("metadata", JSONB, nullable=False, default=dict)
    started_at = Column(DateTime, nullable=False, default=datetime.now)
    finished_at = Column(DateTime, nullable=True)
    updated_at = Column(
        DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
    )
    created_at = Column(DateTime, nullable=False, default=datetime.now)


class WorkflowRunTraceEvent(db.Model):
    """Workflow 运行监控事件。"""

    __tablename__ = "workflow_run_trace_event"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_workflow_run_trace_event_id"),
        Index("workflow_run_trace_event_trace_id_idx", "trace_id"),
        Index("workflow_run_trace_event_workflow_id_idx", "workflow_id"),
        Index("workflow_run_trace_event_node_id_idx", "node_id"),
        Index("workflow_run_trace_event_status_idx", "status"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    trace_id = Column(UUID, nullable=False)
    workflow_id = Column(UUID, nullable=False)
    workflow_result_id = Column(UUID, nullable=True)
    debug_record_id = Column(UUID, nullable=True)
    position = Column(Integer, nullable=False, default=0)
    event_type = Column(String(50), nullable=False, default="node_run")
    node_id = Column(String(255), nullable=False, default="")
    node_type = Column(String(255), nullable=False, default="")
    node_title = Column(String(255), nullable=False, default="")
    status = Column(String(50), nullable=False, default="")
    latency = Column(Float, nullable=False, default=0.0)
    summary = Column(Text, nullable=False, default="")
    payload = Column(JSONB, nullable=False, default=dict)
    created_at = Column(DateTime, nullable=False, default=datetime.now)


class WorkflowRunTraceUsage(db.Model):
    """Workflow 运行监控用量记录。"""

    __tablename__ = "workflow_run_trace_usage"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_workflow_run_trace_usage_id"),
        Index("workflow_run_trace_usage_trace_id_idx", "trace_id"),
        Index("workflow_run_trace_usage_event_id_idx", "event_id"),
        Index("workflow_run_trace_usage_workflow_id_idx", "workflow_id"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    trace_id = Column(UUID, nullable=False)
    event_id = Column(UUID, nullable=True)
    workflow_id = Column(UUID, nullable=False)
    node_id = Column(String(255), nullable=False, default="")
    provider = Column(String(100), nullable=False, default="")
    model_name = Column("model", String(255), nullable=False, default="")
    prompt_tokens = Column(Integer, nullable=False, default=0)
    completion_tokens = Column(Integer, nullable=False, default=0)
    total_tokens = Column(Integer, nullable=False, default=0)
    total_price = Column(Float, nullable=False, default=0.0)
    usage_metadata = Column(JSONB, nullable=False, default=dict)
    created_at = Column(DateTime, nullable=False, default=datetime.now)

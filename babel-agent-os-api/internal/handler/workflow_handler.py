#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/12/21 09:24
@Author  : Open Source Contributors
@File    : workflow_handler.py
"""
from dataclasses import dataclass
from io import BytesIO
from typing import cast
from uuid import UUID

from flask import request, send_file
from flask_login import current_user, login_required
from injector import inject

from internal.exception import ValidateErrorException
from internal.model import Account
from internal.schema.workflow_schema import (
    CreateWorkflowReq,
    UpdateWorkflowReq,
    GetWorkflowResp,
    GetWorkflowsWithPageReq,
    GetWorkflowsWithPageResp,
    MultiAgentOrchestrationDetailResp,
    MultiAgentOrchestrationResp,
    WorkflowNodeDebugRecordResp,
    WorkflowModelComparisonResp,
    WorkflowRunTraceResp,
)
from internal.service import WorkflowService
from pkg.paginator import PageModel, PaginatorReq
from pkg.response import validate_error_json, success_json, success_message, compact_generate_response


@inject
@dataclass
class WorkflowHandler:
    """工作流处理器"""
    workflow_service: WorkflowService

    @login_required
    def create_workflow(self):
        """新增工作流"""
        # 1.提取请求并校验
        req = CreateWorkflowReq()
        if not req.validate():
            return validate_error_json(req.errors)

        # 2.调用服务创建工作流
        workflow = self.workflow_service.create_workflow(req, current_user)

        return success_json({"id": workflow.id})

    @login_required
    def delete_workflow(self, workflow_id: UUID):
        """根据传递的工作流id删除指定的工作流"""
        self.workflow_service.delete_workflow(workflow_id, current_user)
        return success_message("删除工作流成功")

    @login_required
    def update_workflow(self, workflow_id: UUID):
        """根据传递的工作流id获取工作流详情"""
        # 1.提取请求并校验
        req = UpdateWorkflowReq()
        if not req.validate():
            return validate_error_json(req.errors)

        # 2.调用服务更新工作流数据
        self.workflow_service.update_workflow(workflow_id, current_user, **req.data)

        return success_message("修改工作流基础信息成功")

    @login_required
    def get_workflow(self, workflow_id: UUID):
        """根据传递的工作流id获取工作流详情"""
        workflow = self.workflow_service.get_workflow(workflow_id, current_user)
        resp = GetWorkflowResp()
        return success_json(resp.dump(workflow))

    @login_required
    def get_workflows_with_page(self):
        """获取当前登录账号下的工作流分页列表数据"""
        # 1.提取请求并校验
        req = GetWorkflowsWithPageReq(request.args)
        if not req.validate():
            return validate_error_json(req.errors)

        # 2.获取分页列表数据
        workflows, paginator = self.workflow_service.get_workflows_with_page(req, current_user)

        # 3.构建响应并返回
        resp = GetWorkflowsWithPageResp(many=True)

        return success_json(PageModel(list=resp.dump(workflows), paginator=paginator))

    @login_required
    def get_multi_agent_templates(self):
        """获取 AgentOS 多 Agent 官方模板。"""
        return success_json(self.workflow_service.get_multi_agent_templates())

    @login_required
    def get_multi_agent_orchestrations_with_page(self):
        """获取当前账号下的多 Agent 编排分页列表。"""
        req = GetWorkflowsWithPageReq(request.args)
        if not req.validate():
            return validate_error_json(req.errors)

        orchestrations, paginator = self.workflow_service.get_multi_agent_orchestrations_with_page(req, current_user)
        resp = MultiAgentOrchestrationResp(many=True)
        return success_json(PageModel(list=resp.dump(orchestrations), paginator=paginator))

    @login_required
    def get_multi_agent_orchestration(self, orchestration_id: UUID):
        """获取多 Agent 编排详情。"""
        orchestration = self.workflow_service.get_multi_agent_orchestration(orchestration_id, current_user)
        resp = MultiAgentOrchestrationDetailResp()
        return success_json(resp.dump(orchestration))

    @login_required
    def get_multi_agent_graph_versions(self, orchestration_id: UUID):
        """获取多 Agent Graph 版本列表。"""
        req = PaginatorReq(request.args)
        if not req.validate():
            return validate_error_json(req.errors)
        versions, paginator = self.workflow_service.get_multi_agent_graph_versions_with_page(
            orchestration_id,
            current_user,
            req,
        )
        return success_json(PageModel(
            list=[self.workflow_service._dump_graph_version(version) for version in versions],
            paginator=paginator,
        ))

    @login_required
    def get_multi_agent_graph_version(self, orchestration_id: UUID, version_id: UUID):
        """获取单个多 Agent Graph 版本。"""
        version = self.workflow_service.get_multi_agent_graph_version(
            orchestration_id,
            version_id,
            current_user,
        )
        return success_json(self.workflow_service._dump_graph_version(version, include_graph=True))

    @login_required
    def rollback_multi_agent_graph_version(self, orchestration_id: UUID, version_id: UUID):
        """恢复多 Agent 编排到指定历史版本，并创建新的回退版本。"""
        payload = request.get_json(force=True, silent=True) or {}
        version = self.workflow_service.rollback_multi_agent_graph_version(
            orchestration_id,
            version_id,
            cast(Account, current_user),
            str(payload.get("commit_message") or ""),
        )
        return success_json(self.workflow_service._dump_graph_version(version, include_graph=True))

    @login_required
    def delete_multi_agent_orchestration(self, orchestration_id: UUID):
        """删除多 Agent 编排。"""
        self.workflow_service.delete_multi_agent_orchestration(orchestration_id, current_user)
        return success_message("删除多 Agent 编排成功")

    @login_required
    def update_multi_agent_orchestration_draft_graph(self, orchestration_id: UUID):
        """更新多 Agent 编排草稿图。"""
        payload = request.get_json(force=True, silent=True) or {}
        draft_graph = payload.get("graph") if isinstance(payload.get("graph"), dict) else payload
        orchestration, version, preview = self.workflow_service.update_multi_agent_orchestration_draft_graph(
            orchestration_id,
            draft_graph,
            current_user,
            confirm_binding_replacement=bool(payload.get("confirm_binding_replacement", False)),
        )
        return success_json({
            "id": orchestration.id,
            "graph_version_id": version.id if version else None,
            "version_number": version.version_number if version else None,
            "diff": preview["diff"],
            "change_summary": preview["change_summary"],
            "binding_changes": preview["binding_changes"],
        })

    @login_required
    def preview_multi_agent_orchestration_draft_graph(self, orchestration_id: UUID):
        """预览多 Agent 编排草稿图变更。"""
        payload = request.get_json(force=True, silent=True) or {}
        draft_graph = payload.get("graph") if isinstance(payload.get("graph"), dict) else payload
        return success_json(self.workflow_service.preview_multi_agent_orchestration_draft_graph(
            orchestration_id,
            draft_graph,
            current_user,
        ))

    @login_required
    def run_multi_agent_orchestration(self, orchestration_id: UUID):
        """运行多 Agent 编排。"""
        payload = request.get_json(force=True, silent=True) or {}
        return success_json(self.workflow_service.run_multi_agent_orchestration(
            orchestration_id,
            current_user,
            payload,
        ))

    @login_required
    def stream_multi_agent_orchestration(self, orchestration_id: UUID):
        """实时运行多 Agent 编排并输出 AgentSeek 节点事件。"""
        payload = request.get_json(force=True, silent=True) or {}
        response = self.workflow_service.run_multi_agent_orchestration_stream(
            orchestration_id,
            cast(Account, current_user),
            payload,
        )
        return compact_generate_response(response)

    @login_required
    def create_multi_agent_orchestration_from_template(self, mode: str):
        """根据模板创建多 Agent 编排草稿。"""
        payload = request.get_json(force=True, silent=True) or {}
        orchestration = self.workflow_service.create_multi_agent_orchestration_from_template(
            mode,
            current_user,
            payload.get("name"),
        )
        return success_json({"id": orchestration.id})

    @login_required
    def get_multi_agent_run_trace(self, workflow_id: UUID):
        """获取多 Agent 最近一次运行轨迹快照。"""
        return success_json(self.workflow_service.get_multi_agent_run_trace(workflow_id, current_user))

    @login_required
    def get_workflow_run_traces(self, workflow_id: UUID):
        """获取 Workflow 调试运行监控历史。"""
        limit = request.args.get("limit", 20, type=int)
        traces = self.workflow_service.get_workflow_run_traces(
            workflow_id,
            current_user,
            limit=max(1, min(limit, 50)),
        )
        resp = WorkflowRunTraceResp(many=True)
        return success_json(resp.dump(traces))

    @login_required
    def get_workflow_run_trace_detail(self, workflow_id: UUID, trace_id: UUID):
        """获取 Workflow 单次运行监控详情。"""
        return success_json(self.workflow_service.get_workflow_run_trace_detail(workflow_id, trace_id, current_user))

    @login_required
    def update_draft_graph(self, workflow_id: UUID):
        """根据传递的工作流id+请求信息更新工作流草稿图配置"""
        # 1.提取草稿图接口请求json数据
        draft_graph_dict = request.get_json(force=True, silent=True) or {
            "nodes": [],
            "edges": [],
        }

        # 2.调用服务更新工作流的草稿图配置
        self.workflow_service.update_draft_graph(workflow_id, draft_graph_dict, current_user)

        return success_message("更新工作流草稿配置成功")

    @login_required
    def get_draft_graph(self, workflow_id: UUID):
        """根据传递的工作流id获取该工作流的草稿配置信息"""
        draft_graph = self.workflow_service.get_draft_graph(workflow_id, current_user)
        return success_json(draft_graph)

    @login_required
    def get_graph(self, workflow_id: UUID):
        """根据传递的工作流id获取该工作流的已发布配置信息"""
        graph = self.workflow_service.get_graph(workflow_id, current_user)
        return success_json(graph)

    @login_required
    def get_graph_versions(self, workflow_id: UUID):
        """获取工作流图版本列表。"""
        req = PaginatorReq(request.args)
        if not req.validate():
            return validate_error_json(req.errors)
        versions, paginator = self.workflow_service.get_graph_versions_with_page(workflow_id, current_user, req)
        return success_json(PageModel(
            list=[self.workflow_service._dump_graph_version(version) for version in versions],
            paginator=paginator,
        ))

    @login_required
    def get_graph_version(self, workflow_id: UUID, version_id: UUID):
        """获取工作流图版本详情。"""
        version = self.workflow_service.get_graph_version(workflow_id, version_id, current_user)
        return success_json(self.workflow_service._dump_graph_version(version, include_graph=True))

    @login_required
    def diff_graph_versions(self, workflow_id: UUID):
        """比较两个工作流图版本。"""
        from_version_id = request.args.get("from_version_id")
        to_version_id = request.args.get("to_version_id")
        if not from_version_id or not to_version_id:
            return validate_error_json({"version": "from_version_id 和 to_version_id 不能为空"})
        return success_json(self.workflow_service.diff_graph_versions(
            workflow_id,
            UUID(from_version_id),
            UUID(to_version_id),
            current_user,
        ))

    @login_required
    def rollback_graph_version(self, workflow_id: UUID, version_id: UUID):
        """回滚工作流草稿图到指定历史版本。"""
        payload = request.get_json(force=True, silent=True) or {}
        version = self.workflow_service.rollback_graph_version(
            workflow_id,
            version_id,
            current_user,
            str(payload.get("commit_message") or ""),
        )
        return success_json(self.workflow_service._dump_graph_version(version, include_graph=True))

    @login_required
    def preview_graph_patch(self, workflow_id: UUID):
        """预览 Graph Patch。"""
        payload = request.get_json(force=True, silent=True) or {}
        return success_json(self.workflow_service.preview_graph_patch(workflow_id, payload, current_user))

    @login_required
    def apply_graph_patch(self, workflow_id: UUID):
        """应用 Graph Patch 并生成版本。"""
        payload = request.get_json(force=True, silent=True) or {}
        return success_json(self.workflow_service.apply_graph_patch(workflow_id, payload, current_user))

    @login_required
    def debug_workflow(self, workflow_id: UUID):
        """根据传递的变量字典+工作流id调试指定的工作流"""
        # 1.提取用户传递的输入变量信息
        inputs = request.get_json(force=True, silent=True) or {}

        # 2.调用服务调试指定的API接口
        response = self.workflow_service.debug_workflow(workflow_id, inputs, current_user)

        return compact_generate_response(response)

    @login_required
    def resolve_workflow_human_decision(self, workflow_id: UUID, trace_id: UUID):
        """Submit an approve/cancel decision for a waiting Workflow run."""
        payload = request.get_json(force=True, silent=True) or {}
        response = self.workflow_service.resolve_workflow_human_decision(
            workflow_id, trace_id, payload, current_user
        )
        return compact_generate_response(response)

    @login_required
    def debug_workflow_node(self, workflow_id: UUID, node_id: str):
        """运行工作流到指定节点并返回该节点调试结果"""
        inputs = request.get_json(force=True, silent=True) or {}
        record = self.workflow_service.debug_workflow_node(workflow_id, node_id, inputs, current_user)
        resp = WorkflowNodeDebugRecordResp()
        return success_json(resp.dump(record))

    @login_required
    def get_node_debug_histories(self, workflow_id: UUID, node_id: str):
        """获取指定节点调试历史"""
        limit = request.args.get("limit", 10, type=int)
        records = self.workflow_service.get_node_debug_histories(
            workflow_id,
            node_id,
            current_user,
            max(1, min(limit, 50)),
        )
        resp = WorkflowNodeDebugRecordResp(many=True)
        return success_json(resp.dump(records))

    @login_required
    def get_pinned_node_debug_records(self, workflow_id: UUID):
        """获取工作流已固定的节点调试结果"""
        records = self.workflow_service.get_pinned_node_debug_records(workflow_id, current_user)
        resp = WorkflowNodeDebugRecordResp(many=True)
        return success_json(resp.dump(records))

    @login_required
    def pin_node_debug_record(self, workflow_id: UUID, node_id: str):
        """固定指定节点的调试结果"""
        payload = request.get_json(force=True, silent=True) or {}
        debug_record_id = payload.get("debug_record_id") or None
        record = self.workflow_service.pin_node_debug_record(
            workflow_id,
            node_id,
            current_user,
            debug_record_id,
        )
        resp = WorkflowNodeDebugRecordResp()
        return success_json(resp.dump(record))

    @login_required
    def unpin_node_debug_record(self, workflow_id: UUID, node_id: str):
        """取消固定指定节点的调试结果"""
        self.workflow_service.unpin_node_debug_record(workflow_id, node_id, current_user)
        return success_message("取消固定节点调试结果成功")

    @login_required
    def run_model_comparison(self, workflow_id: UUID, node_id: str):
        """运行指定 LLM 节点的多模型对比。"""
        payload = request.get_json(force=True, silent=True) or {}
        comparison = self.workflow_service.run_model_comparison(workflow_id, node_id, payload, current_user)
        resp = WorkflowModelComparisonResp()
        return success_json(resp.dump(comparison))

    @login_required
    def get_model_comparisons(self, workflow_id: UUID):
        """获取工作流多模型对比记录。"""
        node_id = request.args.get("node_id", "", type=str)
        pinned_only = request.args.get("pinned_only", "false", type=str).lower() in {"1", "true", "yes"}
        limit = request.args.get("limit", 20, type=int)
        records = self.workflow_service.get_model_comparisons(
            workflow_id,
            current_user,
            node_id=node_id,
            pinned_only=pinned_only,
            limit=max(1, min(limit, 50)),
        )
        resp = WorkflowModelComparisonResp(many=True)
        return success_json(resp.dump(records))

    @login_required
    def pin_model_comparison(self, workflow_id: UUID, comparison_id: UUID):
        """固定一条多模型对比记录。"""
        comparison = self.workflow_service.pin_model_comparison(workflow_id, comparison_id, current_user)
        resp = WorkflowModelComparisonResp()
        return success_json(resp.dump(comparison))

    @login_required
    def apply_model_comparison_default(self, workflow_id: UUID, comparison_id: UUID):
        """将对比结果中的模型设为当前节点默认模型。"""
        payload = request.get_json(force=True, silent=True) or {}
        result = self.workflow_service.apply_model_comparison_default(
            workflow_id,
            comparison_id,
            payload,
            current_user,
        )
        return success_json(result)

    @login_required
    def publish_workflow(self, workflow_id: UUID):
        """根据传递的工作流id发布指定的工作流"""
        self.workflow_service.publish_workflow(workflow_id, current_user)
        return success_message("发布工作流成功")

    @login_required
    def cancel_publish_workflow(self, workflow_id: UUID):
        """根据传递的工作流id取消发布指定的工作流"""
        self.workflow_service.cancel_publish_workflow(workflow_id, current_user)
        return success_message("取消发布工作流成功")

    @login_required
    def export_workflow_yaml(self, workflow_id: UUID):
        """根据传递的工作流id导出工作流YAML配置"""
        # 1.调用服务获取工作流YAML
        yaml_content = self.workflow_service.export_workflow_to_yaml(workflow_id, current_user)

        # 2.创建文件流并设置响应头
        workflow = self.workflow_service.get_workflow(workflow_id, current_user)

        # 生成带时间戳的文件名（格式：工作流名称_年月日时分秒.yaml）
        import datetime
        import logging

        timestamp = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
        filename = f"{workflow.name}_{timestamp}.yaml"

        # 记录日志，方便调试
        logging.info(f"导出工作流文件名: {filename}")

        # 3.使用BytesIO创建内存文件
        yaml_io = BytesIO(yaml_content.encode('utf-8'))

        # 4.自定义响应，确保中文文件名能正确传递
        # 直接使用send_file但添加自定义的headers
        response = send_file(
            yaml_io,
            mimetype='application/x-yaml',
            as_attachment=True,
            download_name=filename
        )

        # 记录返回的Content-Disposition头信息到日志
        logging.info(f"Content-Disposition: {response.headers.get('Content-Disposition')}")

        return response

    @login_required
    def import_workflow_yaml(self):
        """导入工作流YAML文件"""
        # 1.检查文件是否被上传
        if 'file' not in request.files:
            return validate_error_json({'file': '请上传YAML文件'})

        file = request.files['file']

        # 2.检查文件类型
        if not file.filename or not file.filename.endswith(('.yaml', '.yml')):
            return validate_error_json({'file': '请上传有效的YAML文件(.yaml或.yml)'})

        # 3.读取文件内容
        try:
            yaml_content = file.read().decode('utf-8')
        except UnicodeDecodeError:
            return validate_error_json({'file': '无法解析文件内容，请确保文件编码为UTF-8'})

        # 4.调用服务导入工作流
        try:
            workflow = self.workflow_service.import_workflow_from_yaml(yaml_content, current_user)
            return success_json({"id": workflow.id})
        except ValidateErrorException as e:
            return validate_error_json({'file': str(e)})
        except Exception as e:
            return validate_error_json({'file': f'导入失败: {str(e)}'})

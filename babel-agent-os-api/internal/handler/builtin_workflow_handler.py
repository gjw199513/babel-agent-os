#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/10/9
@Author  : Open Source Contributors
@File    : builtin_workflow_handler.py
"""
from dataclasses import dataclass
from typing import cast

from flask_login import login_required, current_user
from injector import inject

from internal.schema.builtin_workflow_schema import (
    GetBuiltinWorkflowCategoriesRespSchema,
    AddBuiltinWorkflowToSpaceReq,
)
from internal.service.builtin_workflow_service import BuiltinWorkflowService
from internal.model import Account
from pkg.response import success_json, validate_error_json


@inject
@dataclass
class BuiltinWorkflowHandler:
    """内置工作流处理器"""
    builtin_workflow_service: BuiltinWorkflowService

    @login_required
    def get_builtin_workflow_categories(self):
        """获取内置工作流分类列表"""
        categories = self.builtin_workflow_service.get_categories()
        resp = GetBuiltinWorkflowCategoriesRespSchema()
        return success_json([{"category": c.category, "name": c.name} for c in categories])

    @login_required
    def get_builtin_workflows(self):
        """获取内置工作流列表"""
        workflows = self.builtin_workflow_service.get_builtin_workflows()

        # 转换为可序列化的数据
        serializable_workflows = []
        for wf in workflows:
            serializable_workflows.append({
                "id": wf.id,
                "category": wf.category,
                "name": wf.name,
                "icon": wf.icon,
                "description": wf.description,
                "created_at": wf.created_at,
                "source_kind": wf.source_kind,
                "source_repo": wf.source_repo,
                "source_commit": wf.source_commit,
                "source_note_id": wf.source_note_id,
                "workflow_role": wf.workflow_role,
                "github_tool_id": wf.github_tool_id,
            })

        # 直接返回数组，不要嵌套额外的data层
        return success_json(serializable_workflows)

    @login_required
    def add_builtin_workflow_to_space(self):
        """添加内置工作流到工作区"""
        # 1.提取请求并校验
        req = AddBuiltinWorkflowToSpaceReq()
        if not req.validate():
            return validate_error_json(req.errors)

        # 2.添加内置工作流到工作区
        workflow = self.builtin_workflow_service.add_builtin_workflow_to_space(
            req.builtin_workflow_id.data or "",
            cast(Account, current_user),
        )

        return success_json({"id": workflow.id})

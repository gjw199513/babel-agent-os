#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/10/9
@Author  : Open Source Contributors
@File    : builtin_workflow_service.py
"""
import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any, List, cast
from uuid import UUID

from injector import inject

from internal.core.builtin_chat_services.entities.category_entity import CategoryEntity
from ..core.builtin_workflows.builtin_workflow_manager import BuiltinWorkflowManager
from ..core.builtin_workflows.entities.builtin_workflow_entity import BuiltinWorkflowEntity
from internal.exception import NotFoundException
from internal.model.workflow import Workflow
from internal.service.language_model_service import LanguageModelService
from pkg.sqlalchemy import SQLAlchemy
from .base_service import BaseService
from ..model import Account

BUILTIN_WORKFLOWS_AVAILABLE = True


@inject
@dataclass
class BuiltinWorkflowService(BaseService):
    """内置工作流服务"""
    db: SQLAlchemy
    builtin_workflow_manager: BuiltinWorkflowManager
    language_model_service: LanguageModelService

    def _ensure_available(self):
        if not BUILTIN_WORKFLOWS_AVAILABLE:
            raise NotFoundException("内置工作流未包含在当前公开版本中")

    def get_categories(self) -> List[CategoryEntity]:
        """获取内置工作流分类列表"""
        self._ensure_available()
        return self.builtin_workflow_manager.get_categories()

    def get_builtin_workflows(self) -> List[BuiltinWorkflowEntity]:
        """获取内置工作流列表"""
        self._ensure_available()
        return self.builtin_workflow_manager.get_builtin_workflows()

    def add_builtin_workflow_to_space(self, builtin_workflow_id: str, account: Account) -> Workflow:
        """添加内置工作流到工作区"""
        self._ensure_available()
        # 1.获取内置工作流
        workflow_entity = self.builtin_workflow_manager.get_builtin_workflow(builtin_workflow_id)
        if not workflow_entity:
            raise NotFoundException("该内置工作流不存在，请核实后重试")

        # 2.创建自动提交上下文
        with self.db.auto_commit():
            # 3.创建工作区工作流数据
            # 解析YAML内容
            import yaml
            yaml_content = workflow_entity.yaml_content

            try:
                workflow_data = yaml.safe_load(yaml_content)
                if not workflow_data:
                    workflow_data = {}
            except Exception as e:
                print(f"解析YAML失败: {str(e)}")
                workflow_data = {}

            # 获取工具调用名称
            tool_call_name = workflow_data.get("tool_call_name", workflow_entity.name.lower().replace(" ", "_"))

            # 构建draft_graph
            if "graph" in workflow_data:
                # 新格式，有graph字段
                draft_graph = workflow_data["graph"]
            elif "nodes" in workflow_data and "edges" in workflow_data:
                # 直接使用nodes和edges作为draft_graph
                draft_graph = {
                    "nodes": workflow_data.get("nodes", []),
                    "edges": workflow_data.get("edges", [])
                }
            else:
                # 默认空图
                draft_graph = {"nodes": [], "edges": []}

            draft_graph = self._bind_model_configs(draft_graph, cast(UUID, account.id))

            # 确保draft_graph是一个有效的JSON对象
            try:
                json.dumps(draft_graph)
            except (TypeError, ValueError):
                print("draft_graph不是有效的JSON对象，使用空对象替代")
                draft_graph = {"nodes": [], "edges": []}

            workflow = cast(Any, Workflow)(
                account_id=account.id,
                name=workflow_entity.name,
                tool_call_name=tool_call_name,
                icon=workflow_entity.icon,
                description=workflow_entity.description,
                draft_graph=draft_graph,
                graph={},
                is_debug_passed=False,
                status="draft",
                created_at=datetime.now(),
                updated_at=datetime.now()
            )

            # 4.保存工作区工作流数据
            self.db.session.add(workflow)
            self.db.session.flush()

        return workflow

    def _bind_model_configs(self, value: Any, account_id: UUID) -> Any:
        """把内置工作流中的模型声明绑定到目标账号当前配置。"""
        if isinstance(value, list):
            return [self._bind_model_configs(item, account_id) for item in value]
        if not isinstance(value, dict):
            return value

        result = {
            key: self._bind_model_configs(item, account_id)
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

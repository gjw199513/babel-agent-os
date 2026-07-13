#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/6/12 10:30
@Author  : Open Source Contributors
@File    : structured_service_service.py
"""
import time
from dataclasses import dataclass
from typing import Any, Optional, cast
from uuid import UUID

from injector import inject
from sqlalchemy import desc

from internal.exception import ValidateErrorException, NotFoundException, ForbiddenException, FailException
from internal.core.workflow import Workflow as WorkflowTool
from internal.core.workflow.entities.workflow_entity import WorkflowConfig
from internal.entity.workflow_entity import WorkflowStatus
from internal.model import StructuredService, StructuredServiceExecution, Account, Workflow
from pkg.paginator import Paginator
from pkg.sqlalchemy import SQLAlchemy
from .base_service import BaseService

@inject
@dataclass
class StructuredServiceService(BaseService):
    """结构化服务服务"""
    db: SQLAlchemy

    def create_structured_service(self, data: dict, account: Account) -> StructuredService:
        """创建结构化服务"""
        # 检查同名结构化服务
        check = self.db.session.query(StructuredService).filter(
            StructuredService.name == data.get("name", "").strip(),
            StructuredService.account_id == account.id,
        ).one_or_none()
        if check:
            raise ValidateErrorException(f"已存在同名结构化服务[{data.get('name', '')}]，请更换名称")
        return self.create(StructuredService, **{
            **data,
            "account_id": account.id,
        })

    def get_structured_service(self, structured_service_id: UUID, account: Account) -> StructuredService:
        """获取结构化服务详情"""
        assistant = self.get(StructuredService, structured_service_id)
        if not assistant:
            raise NotFoundException("结构化服务不存在")
        if assistant.account_id != account.id:
            raise ForbiddenException("无权限访问该结构化服务")
        return assistant

    def update_structured_service(self, structured_service_id: UUID, account: Account, **kwargs) -> StructuredService:
        """更新结构化服务"""
        assistant = cast(Any, self.get_structured_service(structured_service_id, account))
        # 检查重名
        check = self.db.session.query(StructuredService).filter(
            StructuredService.name == kwargs.get("name", "").strip(),
            StructuredService.account_id == account.id,
            StructuredService.id != assistant.id,
        ).one_or_none()
        if check:
            raise ValidateErrorException(f"已存在同名结构化服务[{kwargs.get('name', '')}]，请更换名称")
        self.update(assistant, **kwargs)
        return assistant

    def delete_structured_service(self, structured_service_id: UUID, account: Account) -> StructuredService:
        """删除结构化服务"""
        assistant = cast(Any, self.get_structured_service(structured_service_id, account))
        self.delete(assistant)
        return assistant

    def get_structured_services_with_page(self, current_page: int, page_size: int, search_word: Optional[str], account: Account):
        """分页获取结构化服务列表"""
        paginator = Paginator(db=self.db)
        paginator.current_page = current_page
        paginator.page_size = page_size
        filters = [StructuredService.account_id == account.id]
        if search_word:
            filters.append(StructuredService.name.ilike(f"%{search_word}%"))
        assistants = paginator.paginate(
            self.db.session.query(StructuredService).filter(*filters).order_by(desc("created_at"))
        )
        return assistants, paginator

    def update_draft_config(self, structured_service_id: UUID, draft_config: dict[str, Any], account: Account) -> StructuredService:
        """更新结构化服务的草稿配置"""
        # 获取结构化服务并校验权限
        assistant = self.get_structured_service(structured_service_id, account)

        # 更新草稿配置
        self.update(assistant, **{
            "draft_config": draft_config,
        })

        return assistant

    def publish_structured_service(self, structured_service_id: UUID, account: Account) -> StructuredService:
        """发布结构化服务（将草稿配置发布为正式配置）"""
        # 获取结构化服务并校验权限
        assistant = self.get_structured_service(structured_service_id, account)

        # 将草稿配置设置为正式配置并更新状态
        self.update(assistant, **{
            "config": assistant.draft_config,
            "status": "published",
            "published_at": self.db.func.now(),
        })

        return assistant

    def cancel_publish_structured_service(self, structured_service_id: UUID, account: Account) -> StructuredService:
        """取消发布结构化服务"""
        # 获取结构化服务并校验权限
        assistant = cast(Any, self.get_structured_service(structured_service_id, account))

        # 检查当前状态
        if assistant.status != "published":
            raise FailException("结构化服务未发布，无法取消发布")

        # 更新状态为草稿
        self.update(assistant, **{
            "status": "draft",
        })

        return assistant

    def create_execution(self, structured_service_id: UUID, input_data: dict, account: Optional[Account], user_ip: str) -> StructuredServiceExecution:
        """创建结构化服务执行记录"""
        execution = self.create(StructuredServiceExecution, **{
            "structured_service_id": structured_service_id,
            "account_id": account.id if account else None,
            "user_ip": user_ip,
            "input_data": input_data,
            "status": "pending",
        })
        return execution

    def execute_structured_service(
            self,
            structured_service_id: UUID,
            input_data: dict,
            account: Account,
            user_ip: str,
    ) -> StructuredServiceExecution:
        """执行结构化服务并保存输入、输出和状态。"""
        structured_service = cast(Any, self.get_structured_service(structured_service_id, account))
        if structured_service.status != "published":
            raise FailException("结构化服务未发布，无法执行")

        workflow = cast(Any, self.db.session.get(Workflow, structured_service.workflow_id))
        if not workflow:
            raise NotFoundException("结构化服务关联的工作流不存在")
        if workflow.account_id != account.id:
            raise ForbiddenException("无权限执行该结构化服务关联的工作流")
        if workflow.status != WorkflowStatus.PUBLISHED:
            raise FailException("结构化服务关联的工作流未发布，无法执行")

        execution = self.create_execution(structured_service_id, input_data, account, user_ip)
        start_at = time.perf_counter()
        try:
            account_data = cast(Any, account)
            workflow_tool = WorkflowTool(workflow_config=WorkflowConfig(
                account_id=account_data.id,
                name=workflow.tool_call_name,
                description=workflow.description,
                nodes=(workflow.graph or {}).get("nodes", []),
                edges=(workflow.graph or {}).get("edges", []),
            ))
            output_data = workflow_tool.invoke(input_data)
            self.update(execution, **{
                "output_data": output_data or {},
                "status": "completed",
                "execution_time": round(time.perf_counter() - start_at, 4),
            })
        except Exception as exc:
            self.update(execution, **{
                "output_data": {
                    "error": str(exc),
                },
                "status": "failed",
                "execution_time": round(time.perf_counter() - start_at, 4),
            })
            raise

        return execution

    def update_execution(self, execution_id: UUID, account: Optional[Account], **kwargs) -> StructuredServiceExecution:
        """更新结构化服务执行记录"""
        execution = self.get(StructuredServiceExecution, execution_id)
        if not execution:
            raise NotFoundException("执行记录不存在")
        # 仅允许本人或管理员更新
        if account and execution.account_id and execution.account_id != account.id:
            raise ForbiddenException("无权限操作该执行记录")
        self.update(execution, **kwargs)
        return execution

    def get_executions_with_page(self, structured_service_id: UUID, current_page: int, page_size: int, account: Optional[Account]) -> tuple[list[StructuredServiceExecution], Paginator]:
        """分页获取结构化服务执行历史"""
        paginator = Paginator(db=self.db)
        paginator.current_page = current_page
        paginator.page_size = page_size
        filters = [StructuredServiceExecution.structured_service_id == structured_service_id]
        if account:
            filters.append(StructuredServiceExecution.account_id == account.id)
        executions = paginator.paginate(
            self.db.session.query(StructuredServiceExecution).filter(*filters).order_by(desc("created_at"))
        )
        return executions, paginator

    def get_statistics(self, structured_service_id: UUID, account: Account) -> dict[str, float | int]:
        """获取结构化服务执行统计"""
        self.get_structured_service(structured_service_id, account)
        executions = cast(list[Any], self.db.session.query(StructuredServiceExecution).filter(
            StructuredServiceExecution.structured_service_id == structured_service_id,
            StructuredServiceExecution.account_id == account.id,
        ).all())
        total_executions = len(executions)
        if total_executions == 0:
            return {
                "total_executions": 0,
                "success_rate": 0,
                "avg_execution_time": 0,
            }

        completed_count = sum(1 for execution in executions if execution.status == "completed")
        total_execution_time = sum(float(execution.execution_time or 0) for execution in executions)
        return {
            "total_executions": total_executions,
            "success_rate": round(completed_count * 100 / total_executions, 2),
            "avg_execution_time": round(total_execution_time / total_executions, 2),
        }

    def get_execution(self, execution_id: UUID, account: Optional[Account]) -> StructuredServiceExecution:
        """获取单条结构化服务执行记录"""
        execution = self.get(StructuredServiceExecution, execution_id)
        if not execution:
            raise NotFoundException("执行记录不存在")
        if account and execution.account_id and execution.account_id != account.id:
            raise ForbiddenException("无权限访问该执行记录")
        return execution

#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/6/12 11:00
@Author  : Open Source Contributors
@File    : structured_service_handler.py
"""
from dataclasses import dataclass
from typing import Any, cast
from uuid import UUID

from flask import request
from flask_login import current_user, login_required
from injector import inject

from internal.schema.structured_service_schema import (
    CreateStructuredServiceReq,
    UpdateStructuredServiceReq,
    GetStructuredServiceResp,
    GetStructuredServicesWithPageReq,
    GetStructuredServicesWithPageResp,
    CreateExecutionReq,
    GetExecutionResp,
    GetExecutionsWithPageReq,
    GetExecutionsWithPageResp,
)
from internal.model import Account
from internal.service import StructuredServiceService
from pkg.paginator import PageModel
from pkg.response import validate_error_json, success_json, success_message

@inject
@dataclass
class StructuredServiceHandler:
    """结构化服务处理器"""
    structured_service_service: StructuredServiceService

    def _current_account(self) -> Account:
        return cast(Account, current_user)

    @login_required
    def create_structured_service(self):
        req = CreateStructuredServiceReq()
        if not req.validate():
            return validate_error_json(req.errors)

        assistant = self.structured_service_service.create_structured_service(req.data, self._current_account())
        return success_json({"id": assistant.id})

    @login_required
    def update_structured_service(self, structured_service_id: UUID):
        req = UpdateStructuredServiceReq()
        if not req.validate():
            return validate_error_json(req.errors)

        data = {key: value for key, value in req.data.items() if not (key == "status" and value is None)}
        self.structured_service_service.update_structured_service(structured_service_id, self._current_account(), **data)
        return success_message("修改结构化服务成功")

    @login_required
    def delete_structured_service(self, structured_service_id: UUID):
        self.structured_service_service.delete_structured_service(structured_service_id, self._current_account())
        return success_message("删除结构化服务成功")

    @login_required
    def get_structured_service(self, structured_service_id: UUID):
        assistant = self.structured_service_service.get_structured_service(structured_service_id, self._current_account())
        resp = GetStructuredServiceResp()
        return success_json(resp.dump(assistant))

    @login_required
    def get_structured_services_with_page(self):
        req = GetStructuredServicesWithPageReq(request.args)
        if not req.validate():
            return validate_error_json(req.errors)

        assistants, paginator = self.structured_service_service.get_structured_services_with_page(
            req.current_page.data or 1,
            req.page_size.data or 20,
            req.search_word.data,
            self._current_account()
        )
        resp = GetStructuredServicesWithPageResp(many=True)
        return success_json(PageModel(list=cast(list[Any], resp.dump(assistants)), paginator=paginator))

    @login_required
    def update_draft_config(self, structured_service_id: UUID):
        """更新结构化服务的草稿配置"""
        # 获取请求数据
        data = request.get_json(force=True, silent=True) or {}
        draft_config = data.get("draft_config", {})

        # 调用服务更新草稿配置
        assistant = self.structured_service_service.update_draft_config(
            structured_service_id,
            draft_config,
            self._current_account()
        )

        return success_message("更新结构化服务草稿配置成功")

    @login_required
    def publish_structured_service(self, structured_service_id: UUID):
        """发布结构化服务配置"""
        assistant = self.structured_service_service.publish_structured_service(
            structured_service_id,
            self._current_account()
        )

        return success_message("发布结构化服务配置成功")

    @login_required
    def cancel_publish_structured_service(self, structured_service_id: UUID):
        """取消发布结构化服务配置"""
        assistant = self.structured_service_service.cancel_publish_structured_service(
            structured_service_id,
            self._current_account()
        )

        return success_message("取消发布结构化服务配置成功")

    @login_required
    def create_execution(self, structured_service_id: UUID):
        req = CreateExecutionReq()
        if not req.validate():
            return validate_error_json(req.errors)

        user_ip = request.remote_addr
        execution = self.structured_service_service.execute_structured_service(
            structured_service_id,
            req.input_data.data or {},
            self._current_account(),
            user_ip or "",
        )
        resp = GetExecutionResp()
        return success_json(resp.dump(execution))

    @login_required
    def get_executions_with_page(self, structured_service_id: UUID):
        req = GetExecutionsWithPageReq(request.args)
        if not req.validate():
            return validate_error_json(req.errors)

        executions, paginator = self.structured_service_service.get_executions_with_page(
            structured_service_id,
            req.current_page.data or 1,
            req.page_size.data or 20,
            self._current_account()
        )
        resp = GetExecutionsWithPageResp(many=True)
        return success_json(PageModel(list=cast(list[Any], resp.dump(executions)), paginator=paginator))

    @login_required
    def get_statistics(self, structured_service_id: UUID):
        statistics = self.structured_service_service.get_statistics(structured_service_id, self._current_account())
        return success_json(statistics)

    @login_required
    def get_execution(self, structured_service_id: UUID, execution_id: UUID):
        execution = self.structured_service_service.get_execution(execution_id, self._current_account())
        resp = GetExecutionResp()
        return success_json(resp.dump(execution))

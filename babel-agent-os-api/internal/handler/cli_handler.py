#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""CLI discovery, execution and per-chat-service policy endpoints."""

from dataclasses import dataclass
from uuid import UUID

from flask import request
from flask_login import current_user, login_required
from injector import inject

from internal.cli.cli_runtime import CLIRuntime, choose_local_directories, discover_clis
from internal.exception import NotFoundException
from internal.model import ChatService
from internal.service import OfficialResourceExecutionBroker, ToolService
from pkg.response import success_json


@inject
@dataclass
class CLIHandler:
    tool_service: ToolService
    cli_runtime: CLIRuntime
    execution_broker: OfficialResourceExecutionBroker

    @login_required
    def discover(self):
        return success_json({"items": discover_clis()})

    @login_required
    def get_policy(self, chat_service_id: UUID):
        self._chat_service(chat_service_id)
        return success_json(self.cli_runtime.policy(current_user.id, chat_service_id).public())

    @login_required
    def update_policy(self, chat_service_id: UUID):
        self._chat_service(chat_service_id)
        return success_json(self.cli_runtime.update_policy(current_user.id, chat_service_id, request.get_json(silent=True) or {}))

    @login_required
    def choose_policy_folders(self, chat_service_id: UUID):
        self._chat_service(chat_service_id)
        return success_json({"selected_roots": choose_local_directories()})

    @login_required
    def run(self, provider_id: UUID):
        payload = request.get_json(silent=True) or {}
        provider = self.tool_service.get_provider(provider_id, current_user)
        if provider.source_type != "cli":
            raise NotFoundException("该工具提供者不是 CLI")
        tool_key = str(payload.get("tool_key") or "")
        tool = next((item for item in provider.tools if item.tool_key == tool_key), None)
        if tool is None:
            raise NotFoundException("该 CLI operation 不存在")
        self.execution_broker.authorize_provider(provider, current_user.id)
        chat_service_id = payload.get("chat_service_id")
        if not chat_service_id:
            raise NotFoundException("必须指定 chat_service_id")
        self._chat_service(UUID(str(chat_service_id)))
        return success_json(self.cli_runtime.run(
            account_id=current_user.id,
            chat_service_id=UUID(str(chat_service_id)),
            provider_id=str(provider.id),
            provider_config=provider.config or {"executable": provider.url, "manifest": {}},
            operation={"name": tool.tool_key, **(tool.tool_metadata or {})},
            args=payload.get("args") or {},
            cwd=payload.get("cwd"),
            authorization=payload.get("authorization"),
        ))

    def _chat_service(self, chat_service_id: UUID):
        # Keep ownership checks in this handler; the policy file is never
        # addressable by an arbitrary account.
        from internal.extension.database_extension import db
        app = db.session.query(ChatService).filter(ChatService.id == chat_service_id, ChatService.account_id == current_user.id).one_or_none()
        if app is None:
            raise NotFoundException("该对话服务不存在")
        return app

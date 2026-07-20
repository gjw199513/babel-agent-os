#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""HTTP handler for the unified protocol tool registry."""
from dataclasses import dataclass
from uuid import UUID

from flask import request
from flask_login import current_user, login_required
from injector import inject

from internal.schema.tool_schema import GetToolProvidersWithPageReq
from internal.service import ToolService
from pkg.paginator import PageModel
from pkg.response import success_json, success_message


@inject
@dataclass
class ToolHandler:
    tool_service: ToolService

    @login_required
    def list_providers(self):
        req = GetToolProvidersWithPageReq(request.args)
        if not req.validate():
            req.current_page.data = 1
            req.page_size.data = 20
        items, paginator = self.tool_service.list_providers(req, current_user, request.args.get("source_type", ""))
        return success_json(PageModel(list=items, paginator=paginator))

    @login_required
    def validate_schema(self):
        payload = request.get_json(silent=True) or {}
        source_type = str(payload.get("source_type") or "")
        schema = payload.get("openapi_schema") if source_type == "api" else payload.get("mcp_schema")
        if source_type == "cli":
            schema = payload.get("cli_manifest") or payload.get("manifest")
            schema = schema if isinstance(schema, str) else __import__("json").dumps(schema or {})
        return success_json(self.tool_service.validate(source_type, str(schema or "")))

    @login_required
    def create_provider(self):
        payload = request.get_json(silent=True) or {}
        created = self.tool_service.create(payload, current_user)
        return success_json(created)

    @login_required
    def get_provider(self, provider_id: UUID):
        return success_json(self.tool_service.provider_payload(self.tool_service.get_provider(provider_id, current_user)))

    @login_required
    def update_provider(self, provider_id: UUID):
        payload = request.get_json(silent=True) or {}
        return success_json(self.tool_service.update(provider_id, payload, current_user))

    @login_required
    def delete_provider(self, provider_id: UUID):
        self.tool_service.delete_provider(provider_id, current_user)
        return success_message("删除工具提供者成功")

    @login_required
    def get_tool(self, tool_id: UUID):
        return success_json(self.tool_service.tool_payload(self.tool_service.get_tool(tool_id, current_user)))

    @login_required
    def set_status(self, provider_id: UUID):
        payload = request.get_json(silent=True) or {}
        return success_json(self.tool_service.set_status(provider_id, payload, current_user))

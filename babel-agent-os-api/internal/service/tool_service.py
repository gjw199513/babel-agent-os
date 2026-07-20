#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Unified API/MCP protocol tool registry service."""
import json
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from injector import inject
from sqlalchemy import desc, or_

from internal.core.tools.api_tools.entities import OpenAPISchema
from internal.core.tools.mcp_tools.providers import McpProviderManager
from internal.cli.cli_runtime import normalize_manifest, scan_manifest
from internal.exception import NotFoundException, ValidateErrorException
from internal.model import Account, Tool, ToolProvider
from internal.service.mcp_tool_service import McpToolService
from pkg.paginator import Paginator, PaginatorReq
from pkg.sqlalchemy import SQLAlchemy
from .base_service import BaseService


SUPPORTED_SOURCE_TYPES = {"api", "mcp", "cli"}


@inject
@dataclass
class ToolService(BaseService):
    db: SQLAlchemy
    mcp_provider_manager: McpProviderManager

    def list_providers(self, req: PaginatorReq, account: Account, source_type: str = ""):
        paginator = Paginator(db=self.db, req=req)
        filters = [ToolProvider.account_id == account.id]
        if source_type:
            self._validate_source_type(source_type)
            filters.append(ToolProvider.source_type == source_type)
        search_word = str(getattr(req, "search_word", None).data or "") if hasattr(req, "search_word") else ""
        query = self.db.session.query(ToolProvider).outerjoin(Tool, Tool.provider_id == ToolProvider.id)
        if search_word:
            keyword = f"%{search_word}%"
            filters.append(or_(
                ToolProvider.name.ilike(keyword),
                ToolProvider.description.ilike(keyword),
                Tool.name.ilike(keyword),
                Tool.description.ilike(keyword),
            ))
        providers = paginator.paginate(query.filter(*filters).distinct().order_by(desc(ToolProvider.created_at)))
        return [self.provider_payload(provider) for provider in providers], paginator

    def get_provider(self, provider_id: UUID, account: Account) -> ToolProvider:
        provider = self.db.session.query(ToolProvider).filter(
            ToolProvider.id == provider_id,
            ToolProvider.account_id == account.id,
        ).one_or_none()
        if not provider:
            raise NotFoundException("该工具提供者不存在")
        return provider

    def get_tool(self, tool_id: UUID, account: Account) -> Tool:
        tool = self.db.session.query(Tool).filter(
            Tool.id == tool_id,
            Tool.account_id == account.id,
        ).one_or_none()
        if not tool:
            raise NotFoundException("该工具不存在")
        return tool

    def validate(self, source_type: str, schema: str) -> list[dict[str, Any]]:
        self._validate_source_type(source_type)
        if source_type == "api":
            parsed = self._parse_openapi(schema)
            return [{
                "name": item.get("operationId", ""),
                "description": item.get("description", ""),
                "tool_key": item.get("operationId", ""),
                "method": method,
                "url": f"{parsed.server}{path}",
                "inputs": item.get("parameters", []),
            } for path, path_item in parsed.paths.items() for method, item in path_item.items()]

        if source_type == "cli":
            manifest = normalize_manifest(json.loads(schema.strip()))
            return [{
                "name": item["name"],
                "tool_key": item["name"],
                "description": item["description"],
                "effect": item["effect"],
                "args_schema": item["args_schema"],
                "risk_reports": scan_manifest(manifest),
            } for item in manifest["operations"]]

        servers = McpToolService.parse_mcp_schema(schema)
        previews = []
        for server in servers:
            tools = self._load_mcp_tools(server)
            previews.append({**server, "tools": tools})
        return previews

    def create(self, payload: dict[str, Any], account: Account) -> list[dict[str, Any]]:
        source_type = str(payload.get("source_type") or "").strip()
        self._validate_source_type(source_type)
        if source_type == "api":
            provider = self._create_api_provider(payload, account)
            return [self.provider_payload(provider)]

        if source_type == "cli":
            provider = self._create_cli_provider(payload, account)
            return [self.provider_payload(provider)]

        servers = McpToolService.parse_mcp_schema(str(payload.get("mcp_schema") or ""))
        names = [server["name"] for server in servers]
        if len(names) != len(set(names)):
            raise ValidateErrorException("MCP服务器名称存在重复")
        created = []
        for server in servers:
            tools = self._load_mcp_tools(server)
            provider = ToolProvider(
                account_id=account.id,
                source_type="mcp",
                name=server["name"],
                description=server["description"],
                transport=server["config"]["transport"],
                url=server["config"]["url"],
                headers=server["config"]["headers"],
                config=server["config"],
                mcp_schema=server["mcp_schema"],
            )
            self.db.session.add(provider)
            self.db.session.flush()
            for item in tools:
                self.db.session.add(Tool(
                    account_id=account.id,
                    provider_id=provider.id,
                    source_type="mcp",
                    tool_key=item["name"],
                    name=item["name"],
                    description=item["description"],
                    input_schema=item["input_schema"],
                    tool_metadata=item["metadata"],
                ))
            created.append(provider)
        self.db.session.commit()
        return [self.provider_payload(provider) for provider in created]

    def update(self, provider_id: UUID, payload: dict[str, Any], account: Account) -> dict[str, Any]:
        provider = self.get_provider(provider_id, account)
        source_type = provider.source_type
        if payload.get("source_type") and payload["source_type"] != source_type:
            raise ValidateErrorException("工具来源类型不能直接修改，请新建对应协议的工具")

        if source_type == "api":
            parsed = self._parse_openapi(str(payload.get("openapi_schema") or ""))
            source_tools = self._api_tools(parsed)
            provider.description = parsed.description
            provider.openapi_schema = str(payload.get("openapi_schema") or "")
            provider.headers = payload.get("headers", provider.headers)
            provider.name = str(payload.get("name") or provider.name).strip()
            self._sync_tools(provider, source_tools, account)
        elif source_type == "mcp":
            servers = McpToolService.parse_mcp_schema(str(payload.get("mcp_schema") or ""))
            if len(servers) != 1:
                raise ValidateErrorException("更新单个MCP服务器时只允许传递一个mcpServers配置")
            server = servers[0]
            source_tools = self._load_mcp_tools(server)
            provider.name = server["name"]
            provider.description = server["description"]
            provider.transport = server["config"]["transport"]
            provider.url = server["config"]["url"]
            provider.headers = server["config"]["headers"]
            provider.config = server["config"]
            provider.mcp_schema = server["mcp_schema"]
            self._sync_tools(provider, source_tools, account)
        else:
            manifest = self._cli_manifest(payload.get("cli_manifest") or payload.get("manifest") or provider.config.get("manifest"))
            provider.name = str(payload.get("name") or provider.name).strip()
            provider.description = str(payload.get("description") or provider.description)
            executable = str(payload.get("executable") or manifest.get("executable") or provider.config.get("executable") or "")
            manifest["executable"] = executable
            provider.config = {**(provider.config or {}), "executable": executable, "manifest": manifest}
            provider.url = executable
            self._sync_tools(provider, self._cli_tools(manifest), account)

        self.db.session.commit()
        return self.provider_payload(provider)

    def delete_provider(self, provider_id: UUID, account: Account) -> None:
        provider = self.get_provider(provider_id, account)
        references = self._find_references(str(provider.id), {str(tool.id) for tool in provider.tools})
        if references:
            raise ValidateErrorException("该工具仍被引用，无法删除：" + "、".join(references[:8]))
        self.db.session.query(Tool).filter(Tool.provider_id == provider.id).delete()
        self.db.session.delete(provider)
        self.db.session.commit()

    def set_status(self, provider_id: UUID, payload: dict[str, Any], account: Account) -> dict[str, Any]:
        provider = self.get_provider(provider_id, account)
        status = str(payload.get("status") or "").strip()
        if status not in {"active", "disabled"}:
            raise ValidateErrorException("工具状态只支持 active 或 disabled")
        provider.status = status
        if status == "disabled":
            for tool in provider.tools:
                tool.enabled = False
        else:
            for tool in provider.tools:
                if tool.status == "active":
                    tool.enabled = True
        self.db.session.commit()
        return self.provider_payload(provider)

    def provider_payload(self, provider: ToolProvider) -> dict[str, Any]:
        return {
            "id": str(provider.id),
            "source_type": provider.source_type,
            "plugin_type": provider.source_type,
            "name": provider.name,
            "description": provider.description,
            "status": provider.status,
            "transport": provider.transport,
            "url": provider.url,
            "headers": provider.headers or {},
            "config": provider.config or {},
            "openapi_schema": provider.openapi_schema,
            "mcp_schema": provider.mcp_schema,
            "tools": [self.tool_payload(tool) for tool in provider.tools],
            "updated_at": int(provider.updated_at.timestamp()),
            "created_at": int(provider.created_at.timestamp()),
        }

    @staticmethod
    def tool_payload(tool: Tool) -> dict[str, Any]:
        parameters = tool.parameters or []
        return {
            "id": str(tool.id),
            "tool_key": tool.tool_key,
            "name": tool.name,
            "description": tool.description,
            "source_type": tool.source_type,
            "status": tool.status,
            "enabled": tool.enabled,
            "url": tool.url,
            "method": tool.method,
            "parameters": parameters,
            "inputs": [{key: value for key, value in item.items() if key != "in"} for item in parameters],
            "input_schema": tool.input_schema or {},
            "metadata": tool.tool_metadata or {},
            "overrides": tool.overrides or {},
        }

    def _create_api_provider(self, payload: dict[str, Any], account: Account) -> ToolProvider:
        parsed = self._parse_openapi(str(payload.get("openapi_schema") or ""))
        name = str(payload.get("name") or "").strip()
        if not name:
            raise ValidateErrorException("工具提供者名字不能为空")
        provider = ToolProvider(
            account_id=account.id,
            source_type="api",
            name=name,
            description=parsed.description,
            icon="",
            headers=payload.get("headers", []),
            openapi_schema=str(payload.get("openapi_schema") or ""),
        )
        self.db.session.add(provider)
        self.db.session.flush()
        for item in self._api_tools(parsed):
            self.db.session.add(Tool(
                account_id=account.id,
                provider_id=provider.id,
                source_type="api",
                tool_key=item["tool_key"],
                name=item["tool_key"],
                description=item["description"],
                url=item["url"],
                method=item["method"],
                parameters=item["parameters"],
            ))
        self.db.session.commit()
        return provider

    def _create_cli_provider(self, payload: dict[str, Any], account: Account) -> ToolProvider:
        manifest = self._cli_manifest(payload.get("cli_manifest") or payload.get("manifest"))
        name = str(payload.get("name") or manifest.get("executable") or "").strip()
        if not name:
            raise ValidateErrorException("CLI 名称不能为空")
        provider = ToolProvider(
            account_id=account.id,
            source_type="cli",
            name=name,
            description=str(payload.get("description") or ""),
            transport="process",
            url=manifest["executable"],
            config={"executable": manifest["executable"], "manifest": manifest, "risk_reports": scan_manifest(manifest)},
        )
        self.db.session.add(provider)
        self.db.session.flush()
        for item in self._cli_tools(manifest):
            self.db.session.add(Tool(
                account_id=account.id,
                provider_id=provider.id,
                source_type="cli",
                tool_key=item["tool_key"],
                name=item["name"],
                description=item["description"],
                input_schema=item["args_schema"],
                tool_metadata={"effect": item["effect"], "path_args": item["path_args"], "argv": item["argv"]},
            ))
        self.db.session.commit()
        return provider

    @staticmethod
    def _cli_manifest(value: Any) -> dict[str, Any]:
        if isinstance(value, str):
            try:
                value = json.loads(value)
            except json.JSONDecodeError as exc:
                raise ValidateErrorException("CLI Manifest 必须是合法 JSON") from exc
        return normalize_manifest(value or {})

    @staticmethod
    def _cli_tools(manifest: dict[str, Any]) -> list[dict[str, Any]]:
        return [{
            "tool_key": item["name"],
            "name": item["name"],
            "description": item["description"],
            "args_schema": item["args_schema"],
            "effect": item["effect"],
            "path_args": item["path_args"],
            "argv": item["argv"],
        } for item in manifest["operations"]]

    def _sync_tools(self, provider: ToolProvider, source_tools: list[dict[str, Any]], account: Account):
        existing = {tool.tool_key: tool for tool in provider.tools}
        seen = set()
        for item in source_tools:
            key = item["tool_key"] if provider.source_type in {"api", "cli"} else item["name"]
            seen.add(key)
            tool = existing.get(key)
            if tool is None:
                tool = Tool(account_id=account.id, provider_id=provider.id, source_type=provider.source_type, tool_key=key)
                self.db.session.add(tool)
            tool.source_type = provider.source_type
            tool.name = item.get("name") or key
            tool.description = item.get("description", "")
            tool.status = "active"
            if provider.source_type == "api":
                tool.url = item["url"]
                tool.method = item["method"]
                tool.parameters = item["parameters"]
            elif provider.source_type == "cli":
                tool.input_schema = item["args_schema"]
                tool.tool_metadata = {
                    "effect": item["effect"],
                    "path_args": item["path_args"],
                    "argv": item["argv"],
                }
            else:
                tool.input_schema = item["input_schema"]
                tool.tool_metadata = item["metadata"]
        for key, tool in existing.items():
            if key not in seen:
                tool.status = "invalid"
                tool.enabled = False

    @staticmethod
    def _api_tools(parsed: OpenAPISchema) -> list[dict[str, Any]]:
        return [{
            "tool_key": item.get("operationId"),
            "name": item.get("operationId"),
            "description": item.get("description", ""),
            "url": f"{parsed.server}{path}",
            "method": method,
            "parameters": item.get("parameters", []),
        } for path, path_item in parsed.paths.items() for method, item in path_item.items()]

    def _load_mcp_tools(self, server: dict[str, Any]) -> list[dict[str, Any]]:
        try:
            connection = self.mcp_provider_manager.build_connection(
                server["config"]["url"], server["config"]["headers"]
            )
            tools = self.mcp_provider_manager.load_tools(server["name"], connection, tool_name_prefix=False)
        except Exception as exc:
            raise ValidateErrorException(f"MCP服务器{server['name']}连接失败或工具列表读取失败: {exc}") from exc
        if not tools:
            raise ValidateErrorException(f"MCP服务器{server['name']}没有返回可用工具")
        return [McpToolService._transform_langchain_tool(tool) for tool in tools]

    @staticmethod
    def _parse_openapi(schema: str) -> OpenAPISchema:
        try:
            data = json.loads(schema.strip())
            return OpenAPISchema(**data)
        except ValidateErrorException:
            raise
        except Exception as exc:
            raise ValidateErrorException("传递数据必须符合OpenAPI规范的JSON字符串") from exc

    @staticmethod
    def _validate_source_type(source_type: str):
        if source_type not in SUPPORTED_SOURCE_TYPES:
            raise ValidateErrorException("当前只支持 API、MCP 和 CLI 工具")

    def _find_references(self, provider_id: str, tool_ids: set[str]) -> list[str]:
        references = []

        def contains(value: Any) -> bool:
            if isinstance(value, list):
                return any(contains(item) for item in value)
            if isinstance(value, dict):
                if value.get("type") == "provider_tool" and (
                    str(value.get("provider_id")) == provider_id or str(value.get("tool_id")) in tool_ids
                ):
                    return True
                return any(contains(item) for item in value.values())
            return False

        from internal.model import (
            ChatServiceConfig,
            ChatServiceConfigVersion,
            MultiAgentOrchestration,
            SolutionAsset,
            Workflow,
            WorkflowGraphVersion,
            WorkflowResult,
            WorkbenchCategoryAsset,
            WorkbenchFavorite,
            WorkbenchProjectAsset,
        )
        for model, columns, label in (
            (ChatServiceConfig, ("tools",), "对话服务配置"),
            (ChatServiceConfigVersion, ("tools",), "对话服务配置版本"),
            (Workflow, ("graph", "draft_graph"), "工作流"),
            (WorkflowGraphVersion, ("graph",), "工作流图版本"),
            (MultiAgentOrchestration, ("graph", "draft_graph"), "多 Agent 编排"),
            (WorkflowResult, ("graph",), "工作流运行结果"),
            (SolutionAsset, ("draft_graph",), "解决方案资产"),
        ):
            for record in self.db.session.query(model).all():
                if any(contains(getattr(record, column, None)) for column in columns):
                    references.append(f"{label}:{record.id}")

        for model, label in (
            (WorkbenchProjectAsset, "工作台项目"),
            (WorkbenchFavorite, "工作台收藏"),
            (WorkbenchCategoryAsset, "工作台分类"),
        ):
            query = self.db.session.query(model).filter(
                model.asset_type == "tool_provider",
                model.asset_id == provider_id,
            )
            references.extend(f"{label}:{record.id}" for record in query.all())
        return references

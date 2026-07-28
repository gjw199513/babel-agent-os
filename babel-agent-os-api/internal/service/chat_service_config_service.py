#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/12/5 11:21
@Author  : Open Source Contributors
@File    : chat_service_config_service.py
"""
from dataclasses import dataclass
import re
from typing import Any, Union
from uuid import UUID

from injector import inject
from langchain_core.tools import BaseTool

from internal.core.tools.api_tools.entities import ToolEntity
from internal.core.tools.api_tools.providers import ApiProviderManager
from internal.core.tools.builtin_tools.providers import BuiltinProviderManager
from internal.core.tools.mcp_tools.entities import McpToolEntity
from internal.core.tools.mcp_tools.providers import McpProviderManager
from internal.core.workflow import Workflow as WorkflowTool
from internal.lib.helper import datetime_to_timestamp
from internal.model import (
    ChatService,
    ApiTool,
    McpTool,
    Tool,
    Dataset,
    ChatServiceConfig,
    ChatServiceConfigVersion,
    ChatServiceDatasetJoin,
    Workflow,
    UserRuntimeConfig,
)
from pkg.sqlalchemy import SQLAlchemy
from .base_service import BaseService
from .official_resource_execution_broker import OfficialResourceExecutionBroker
from ..core.workflow.entities.workflow_entity import WorkflowConfig
from ..entity.chat_service_entity import DEFAULT_CHAT_SERVICE_CONFIG
from ..entity.workflow_entity import WorkflowStatus


def _coerce_number(value: Any, default: float, min_value: float, max_value: float) -> float:
    if not isinstance(value, (int, float)):
        return default
    return min(max(float(value), min_value), max_value)


def _coerce_int(value: Any, default: int, min_value: int, max_value: int) -> int:
    if not isinstance(value, int):
        return default
    return min(max(value, min_value), max_value)


_PROMPT_RESOURCE_REFERENCE_PATTERN = re.compile(r"\{\{(tool|workflow|skill):([^{}]+)\}\}")


@inject
@dataclass
class ChatServiceConfigService(BaseService):
    """对话式服务配置服务"""
    db: SQLAlchemy
    api_provider_manager: ApiProviderManager
    mcp_provider_manager: McpProviderManager
    builtin_provider_manager: BuiltinProviderManager
    execution_broker: OfficialResourceExecutionBroker

    def get_draft_chat_service_config(self, app: ChatService) -> dict[str, Any]:
        """根据传递的应用获取该对话式服务的草稿配置"""
        # 1.提取对话式服务的草稿配置
        draft_chat_service_config = app.draft_chat_service_config

        # 2.校验model_config信息，如果使用了不存在的提供者或者模型，则使用默认值(宽松校验)
        validate_model_config = self._process_and_validate_model_config(draft_chat_service_config.model_config, app.account_id)
        if draft_chat_service_config.model_config != validate_model_config:
            self.update(draft_chat_service_config, model_config=validate_model_config)

        # 3.循环遍历工具列表删除已经被删除的工具信息
        tools, validate_tools = self._process_and_validate_tools(draft_chat_service_config.tools, app.account_id)

        # 4.判断是否需要更新草稿配置中的工具列表信息
        if draft_chat_service_config.tools != validate_tools:
            # 14.更新草稿配置中的工具列表
            self.update(draft_chat_service_config, tools=validate_tools)

        # 5.校验知识库列表，如果引用了不存在/被删除的知识库，需要剔除数据并更新，同时获取知识库的额外信息
        datasets, validate_datasets = self._process_and_validate_datasets(draft_chat_service_config.datasets)

        # 6.判断是否存在已删除的知识库，如果存在则更新
        if set(validate_datasets) != set(draft_chat_service_config.datasets):
            self.update(draft_chat_service_config, datasets=validate_datasets)

        # 7.校验工作流列表对应的数据
        workflows, validate_workflows = self._process_and_validate_workflows(draft_chat_service_config.workflows)
        if set(validate_workflows) != set(draft_chat_service_config.workflows):
            self.update(draft_chat_service_config, workflows=validate_workflows)

        # 8.将数据转换成字典后返回
        return self._process_and_transformer_chat_service_config(
            validate_model_config,
            tools,
            workflows,
            datasets,
            draft_chat_service_config,
        )

    def get_chat_service_config(self, app: ChatService) -> dict[str, Any]:
        """根据传递的应用获取该对话式服务的运行配置"""
        # 1.提取对话式服务的草稿配置
        chat_service_config = app.chat_service_config

        # 2.校验model_config信息，如果运行时配置里的model_config发生变化则进行更新
        validate_model_config = self._process_and_validate_model_config(chat_service_config.model_config, app.account_id)
        if chat_service_config.model_config != validate_model_config:
            self.update(chat_service_config, model_config=validate_model_config)

        # 3.循环遍历工具列表删除已经被删除的工具信息
        tools, validate_tools = self._process_and_validate_tools(chat_service_config.tools, app.account_id)

        # 4.判断是否需要更新草稿配置中的工具列表信息
        if chat_service_config.tools != validate_tools:
            # 14.更新草稿配置中的工具列表
            self.update(chat_service_config, tools=validate_tools)

        # 5.校验知识库列表，如果引用了不存在/被删除的知识库，需要剔除数据并更新，同时获取知识库的额外信息
        chat_service_dataset_joins = chat_service_config.chat_service_dataset_joins
        origin_datasets = [str(app_dataset_join.dataset_id) for app_dataset_join in chat_service_dataset_joins]
        datasets, validate_datasets = self._process_and_validate_datasets(origin_datasets)

        # 6.判断是否存在已删除的知识库，如果存在则更新
        for dataset_id in (set(origin_datasets) - set(validate_datasets)):
            with self.db.auto_commit():
                self.db.session.query(ChatServiceDatasetJoin).filter(ChatServiceDatasetJoin.dataset_id == dataset_id).delete()

        # 7.校验工作流列表对应的数据
        workflows, validate_workflows = self._process_and_validate_workflows(chat_service_config.workflows)
        if set(validate_workflows) != set(chat_service_config.workflows):
            self.update(chat_service_config, workflows=validate_workflows)

        # 8.将数据转换成字典后返回
        return self._process_and_transformer_chat_service_config(
            validate_model_config,
            tools,
            workflows,
            datasets,
            chat_service_config,
        )

    def get_langchain_tools_by_tools_config(self, tools_config: list[dict]) -> list[BaseTool]:
        """根据传递的工具配置列表获取langchain工具列表"""
        # 1.循环遍历所有工具配置列表信息
        tools = []
        for tool in tools_config:
            # 2.根据不同的工具类型执行不同的操作
            if tool["type"] == "builtin_tool":
                # 3.内置工具，通过builtin_provider_manager获取工具实例
                builtin_tool = self.builtin_provider_manager.get_tool(
                    tool["provider"]["id"],
                    tool["tool"]["name"]
                )
                if not builtin_tool:
                    continue
                tools.append(builtin_tool(**tool["tool"]["params"]))
            elif tool["type"] == "provider_tool":
                protocol_tool = self.get(Tool, tool["tool"]["id"])
                if not protocol_tool or not protocol_tool.enabled or protocol_tool.status != "active":
                    continue
                provider = protocol_tool.provider
                if not provider or provider.status != "active":
                    continue
                self.execution_broker.authorize_provider(provider, protocol_tool.account_id)
                if provider.source_type == "api":
                    tools.append(self.api_provider_manager.get_tool(ToolEntity(
                        id=str(protocol_tool.id),
                        name=protocol_tool.name,
                        url=protocol_tool.url,
                        method=protocol_tool.method,
                        description=protocol_tool.description,
                        headers=provider.headers,
                        parameters=protocol_tool.parameters,
                    )))
                elif provider.source_type == "mcp":
                    tools.append(self.mcp_provider_manager.get_tool(McpToolEntity(
                        provider_id=str(provider.id),
                        name=protocol_tool.name,
                        description=protocol_tool.description,
                        url=provider.url,
                        headers=provider.headers,
                        input_schema=protocol_tool.input_schema,
                        metadata=protocol_tool.tool_metadata,
                    )))
            elif tool["type"] == "api_tool":
                # 4.API工具，首先根据id找到ApiTool记录，然后创建示例
                api_tool = self.get(ApiTool, tool["tool"]["id"])
                if not api_tool:
                    continue
                tools.append(
                    self.api_provider_manager.get_tool(
                        ToolEntity(
                            id=str(api_tool.id),
                            name=api_tool.name,
                            url=api_tool.url,
                            method=api_tool.method,
                            description=api_tool.description,
                            headers=api_tool.provider.headers,
                            parameters=api_tool.parameters,
                        )
                    )
                )
            elif tool["type"] == "mcp_tool":
                mcp_tool = self.get(McpTool, tool["tool"]["id"])
                if not mcp_tool:
                    continue
                provider = mcp_tool.provider
                tools.append(
                    self.mcp_provider_manager.get_tool(
                        McpToolEntity(
                            provider_id=str(provider.id),
                            name=mcp_tool.name,
                            description=mcp_tool.description,
                            url=provider.url,
                            headers=provider.headers,
                            input_schema=mcp_tool.input_schema,
                            metadata=mcp_tool.tool_metadata,
                        )
                    )
                )

        return tools

    def get_langchain_tools_by_workflow_ids(self, workflow_ids: list[UUID]) -> list[BaseTool]:
        """根据传递的工作流配置列表获取langchain工具列表"""
        # 1.根据传递的工作流id查询工作流记录信息
        workflow_records = self.db.session.query(Workflow).filter(
            Workflow.id.in_(workflow_ids),
            Workflow.status == WorkflowStatus.PUBLISHED,
        ).all()

        # 2.循环遍历所有工作流记录列表
        workflows = []
        for workflow_record in workflow_records:
            try:
                # 3.创建工作流工具
                workflow_tool = WorkflowTool(workflow_config=WorkflowConfig(
                    account_id=workflow_record.account_id,
                    name=f"wf_{workflow_record.tool_call_name}",
                    description=workflow_record.description,
                    nodes=workflow_record.graph.get("nodes", []),
                    edges=workflow_record.graph.get("edges", []),
                ))
                workflows.append(workflow_tool)
            except Exception:
                continue

        return workflows

    @staticmethod
    def resolve_prompt_resource_references(
            prompt: str,
            tools: list[dict[str, Any]] | None,
            workflows: list[dict[str, Any]] | None,
            skills: list[dict[str, Any]] | None = None,
            *,
            preserve_unknown: bool = True,
    ) -> str:
        """将提示词中的资源标记解析为实际的 LangChain 工具名。

        编辑器保存的是稳定、可移植的标记，例如
        新 marker 使用语义名称，例如
        ``{{tool:api_tool:<provider_name>:<tool_name>}}``、
        ``{{workflow:<runtime_name>}}`` 和 ``{{skill:<display_name>}}``；
        旧的 ID marker 仍兼容。运行时分别解析为 LangChain 工具名或可供
        Agent 调用 ``read_skill_file`` 的 Skill 指令，避免 marker 原样进入
        模型上下文。
        """
        if not isinstance(prompt, str) or not prompt:
            return prompt

        references: dict[tuple[str, str], str | None] = {}
        reference_owners: dict[tuple[str, str], str | None] = {}

        def add_reference(resource_type: str, key: str, runtime_value: str, owner: str) -> None:
            reference_key = (resource_type, key)
            if reference_key not in reference_owners:
                reference_owners[reference_key] = owner
                references[reference_key] = runtime_value
            elif reference_owners[reference_key] != owner:
                # 名称发生歧义时禁止猜测，运行时会按未绑定引用处理。
                reference_owners[reference_key] = None
                references[reference_key] = None

        for item in tools or []:
            if not isinstance(item, dict):
                continue
            # 编辑器对缺省类型使用 ``tool``，运行时保持同一 marker 规范。
            tool_type = str(item.get("type") or "tool")
            provider = item.get("provider") or {}
            tool = item.get("tool") or {}
            provider_id = str(provider.get("id") or "") if isinstance(provider, dict) else ""
            tool_id = str(tool.get("name") or tool.get("id") or "") if isinstance(tool, dict) else ""
            if not tool_id:
                continue

            # API/统一提供者工具的 LangChain 名称包含数据库 ID；内置/MCP 工具使用原始名称。
            if tool_type in {"api_tool", "provider_tool"}:
                runtime_name = f"{tool.get('id') or tool_id}_{tool_id}"
            else:
                runtime_name = tool_id

            provider_name = str(
                provider.get("name") or provider.get("label") or provider_id
            ) if isinstance(provider, dict) else provider_id
            # 新 marker 使用提供商语义名称，旧的 ID marker 继续兼容。
            owner = f"{tool_type}:{provider_id}:{tool_id}"
            add_reference("tool", f"{tool_type}:{provider_name}:{tool_id}", runtime_name, owner)
            add_reference("tool", f"{tool_type}:{provider_id}:{tool_id}", runtime_name, owner)
            add_reference("tool", f"{provider_id}:{tool_id}", runtime_name, owner)
            add_reference("tool", tool_id, runtime_name, owner)

        for workflow in workflows or []:
            if not isinstance(workflow, dict):
                continue
            workflow_id = str(workflow.get("id") or "")
            tool_call_name = str(workflow.get("tool_call_name") or workflow.get("name") or "")
            if not workflow_id or not tool_call_name:
                continue
            runtime_name = f"wf_{tool_call_name}"
            owner = workflow_id
            add_reference("workflow", runtime_name, runtime_name, owner)
            add_reference("workflow", tool_call_name, runtime_name, owner)
            if workflow.get("name"):
                add_reference("workflow", str(workflow["name"]), runtime_name, owner)
            # 旧 ID marker 兼容。
            add_reference("workflow", workflow_id, runtime_name, owner)
            add_reference("workflow", f"{runtime_name}|{workflow_id}", runtime_name, owner)
            add_reference("workflow", f"{tool_call_name}|{workflow_id}", runtime_name, owner)

        for skill in skills or []:
            if not isinstance(skill, dict):
                continue
            skill_id = str(skill.get("id") or "")
            skill_name = str(skill.get("name") or skill.get("display_name") or skill_id)
            if skill_id:
                runtime_value = (
                    f"Skill「{skill_name}」（id={skill_id}）；"
                    f"匹配任务时调用 read_skill_file(skill_id=\"{skill_id}\") 读取 SKILL.md。"
                )
                add_reference("skill", skill_name, runtime_value, skill_id)
                # 旧 ID marker 兼容。
                add_reference("skill", skill_id, runtime_value, skill_id)

        def replace_reference(match: re.Match[str]) -> str:
            resource_type = match.group(1)
            resource_key = match.group(2).strip()
            resolved = references.get((resource_type, resource_key))
            if resolved is not None:
                return resolved
            if preserve_unknown:
                return match.group(0)
            return f"当前服务未绑定 {resource_type} 引用（{resource_key}），不要调用。"

        return _PROMPT_RESOURCE_REFERENCE_PATTERN.sub(replace_reference, prompt)

    @classmethod
    def _process_and_transformer_chat_service_config(
            cls,
            model_config: dict[str, Any],
            tools: list[dict],
            workflows: list[dict],
            datasets: list[dict],
            chat_service_config: Union[ChatServiceConfig, ChatServiceConfigVersion]
    ) -> dict[str, Any]:
        """根据传递的插件列表、工作流列表、知识库列表以及对话式服务配置创建字典信息"""
        return {
            "id": str(chat_service_config.id),
            "model_config": model_config,
            "dialog_round": chat_service_config.dialog_round,
            "preset_prompt": chat_service_config.preset_prompt,
            "prompt_reference": chat_service_config.prompt_reference or {},
            "tools": tools,
            "workflows": workflows,
            "datasets": datasets,
            "retrieval_config": chat_service_config.retrieval_config,
            "long_term_memory": chat_service_config.long_term_memory,
            "opening_statement": chat_service_config.opening_statement,
            "opening_questions": chat_service_config.opening_questions,
            "speech_to_text": chat_service_config.speech_to_text,
            "text_to_speech": chat_service_config.text_to_speech,
            "suggested_after_answer": chat_service_config.suggested_after_answer,
            "review_config": chat_service_config.review_config,
            "skill_reference_mode": chat_service_config.skill_reference_mode or "auto",
            "skill_references": chat_service_config.skill_references or [],
            "updated_at": datetime_to_timestamp(chat_service_config.updated_at),
            "created_at": datetime_to_timestamp(chat_service_config.created_at),
        }

    def _process_and_validate_tools(
            self,
            origin_tools: list[dict],
            account_id: UUID,
    ) -> tuple[list[dict], list[dict]]:
        """根据传递的原始工具信息进行处理和校验"""
        # 1.循环遍历工具列表删除已被删除的工具
        validate_tools = []
        tools = []
        for tool in origin_tools:
            if not isinstance(tool, dict):
                continue

            if tool.get("type") == "builtin_tool":
                # 2.查询内置工具提供者，并检测是否存在
                provider = self.builtin_provider_manager.get_provider(tool["provider_id"])
                if not provider:
                    continue

                # 3.获取提供者下的工具实体，并检测是否存在
                tool_entity = provider.get_tool_entity(tool["tool_id"])
                if not tool_entity:
                    continue

                # 4.判断工具的params和草稿中的params是否一致，如果不一致则全部重置为默认值（或者考虑删除这个工具的引用）
                param_keys = set([param.name for param in tool_entity.params])
                params = tool["params"]
                if set(tool["params"].keys()) - param_keys:
                    params = {
                        param.name: param.default
                        for param in tool_entity.params
                        if param.default is not None
                    }

                # 5.数据都存在，并且参数已经校验完毕，可以将数据添加到validate_tools
                validate_tools.append({**tool, "params": params})

                # 6.组装内置工具展示信息
                provider_entity = provider.provider_entity
                tools.append({
                    "type": "builtin_tool",
                    "provider": {
                        "id": provider_entity.name,
                        "name": provider_entity.name,
                        "label": provider_entity.label,
                        "icon": "",
                        "description": provider_entity.description,
                    },
                    "tool": {
                        "id": tool_entity.name,
                        "name": tool_entity.name,
                        "label": tool_entity.label,
                        "description": tool_entity.description,
                        "params": tool["params"],
                    }
                })
            elif tool.get("type") == "provider_tool":
                # 统一 Tool 表上线前，部分已发布服务把 Tool 名称保存进了
                # tool_id。直接将这类字符串绑定给 UUID 列会让发布页和发送
                # 请求在配置加载阶段 500。读取时兼容解析一次，并持久化为
                # 稳定的 Tool UUID；不会改变该服务关联的实际工具。
                tool_record = self._find_active_provider_tool(tool, account_id)
                if not tool_record or not tool_record.provider or tool_record.provider.status != "active":
                    continue
                provider = tool_record.provider
                validate_tools.append({
                    "type": "provider_tool",
                    "provider_id": str(provider.id),
                    "tool_id": str(tool_record.id),
                    "params": tool.get("params", {}) if isinstance(tool.get("params"), dict) else {},
                })
                tools.append({
                    "type": "provider_tool",
                    "provider": {
                        "id": str(provider.id),
                        "name": provider.name,
                        "label": provider.name,
                        "icon": "",
                        "description": provider.description,
                        "source_type": provider.source_type,
                    },
                    "tool": {
                        "id": str(tool_record.id),
                        "name": tool_record.name,
                        "label": tool_record.name,
                        "description": tool_record.description,
                        "params": tool.get("params", {}),
                    },
                })
            elif tool.get("type") == "api_tool":
                # 7.查询数据库获取对应的工具记录，并检测是否存在
                tool_record = self.db.session.query(ApiTool).filter(
                    ApiTool.provider_id == tool["provider_id"],
                    ApiTool.name == tool["tool_id"],
                    ApiTool.account_id == account_id,
                ).one_or_none()
                if not tool_record:
                    continue

                # 8.数据校验通过，往validate_tools中添加数据
                validate_tools.append(tool)

                # 9.组装api工具展示信息
                provider = tool_record.provider
                tools.append({
                    "type": "api_tool",
                    "provider": {
                        "id": str(provider.id),
                        "name": provider.name,
                        "label": provider.name,
                        "icon": provider.icon,
                        "description": provider.description,
                    },
                    "tool": {
                        "id": str(tool_record.id),
                        "name": tool_record.name,
                        "label": tool_record.name,
                        "description": tool_record.description,
                        "params": {},
                    },
                })
            elif tool.get("type") == "mcp_tool":
                tool_record = self.db.session.query(McpTool).filter(
                    McpTool.provider_id == tool["provider_id"],
                    McpTool.name == tool["tool_id"],
                    McpTool.account_id == account_id,
                ).one_or_none()
                if not tool_record:
                    continue

                validate_tools.append({**tool, "params": {}})

                provider = tool_record.provider
                tools.append({
                    "type": "mcp_tool",
                    "provider": {
                        "id": str(provider.id),
                        "name": provider.name,
                        "label": provider.name,
                        "icon": "",
                        "description": provider.description,
                    },
                    "tool": {
                        "id": str(tool_record.id),
                        "name": tool_record.name,
                        "label": tool_record.name,
                        "description": tool_record.description,
                        "params": {},
                    },
                })

        return tools, validate_tools

    def _find_active_provider_tool(self, tool: dict[str, Any], account_id: UUID) -> Tool | None:
        """Resolve a provider Tool from a canonical UUID or a legacy display name."""
        provider_id = tool.get("provider_id")
        tool_id = tool.get("tool_id")
        if not provider_id or not tool_id:
            return None

        try:
            provider_uuid = UUID(str(provider_id))
        except (TypeError, ValueError, AttributeError):
            return None

        query = self.db.session.query(Tool).filter(
            Tool.provider_id == provider_uuid,
            Tool.account_id == account_id,
            Tool.enabled.is_(True),
            Tool.status == "active",
        )
        try:
            tool_uuid = UUID(str(tool_id))
        except (TypeError, ValueError, AttributeError):
            # Legacy configs used Tool.name. Only migrate an unambiguous match
            # so a renamed/duplicated Tool can never be selected accidentally.
            matches = query.filter(Tool.name == str(tool_id)).all()
            return matches[0] if len(matches) == 1 else None

        return query.filter(Tool.id == tool_uuid).one_or_none()

    def _process_and_validate_datasets(self, origin_datasets: list[dict]) -> tuple[list[dict], list[dict]]:
        """根据传递的知识库并返回知识库配置与校验后的数据"""
        # 1.校验知识库配置列表，如果引用了不存在的/被删除的知识库，则需要剔除数据并更新，同时获取知识库的额外信息
        datasets = []
        dataset_records = self.db.session.query(Dataset).filter(Dataset.id.in_(origin_datasets)).all()
        dataset_dict = {str(dataset_record.id): dataset_record for dataset_record in dataset_records}
        dataset_sets = set(dataset_dict.keys())

        # 2.计算存在的知识库id列表，为了保留原始顺序，使用列表循环的方式来判断
        validate_datasets = [dataset_id for dataset_id in origin_datasets if dataset_id in dataset_sets]

        # 3.循环获取知识库数据
        for dataset_id in validate_datasets:
            dataset = dataset_dict.get(str(dataset_id))
            datasets.append({
                "id": str(dataset.id),
                "name": dataset.name,
                "icon": dataset.icon,
                "description": dataset.description,
            })

        return datasets, validate_datasets

    def _process_and_validate_model_config(
            self,
            origin_model_config: dict[str, Any],
            account_id: UUID | None = None,
    ) -> dict[str, Any]:
        """根据传递的模型配置处理并校验，随后返回校验后的信息"""
        # 1.判断model_config是否为字典，如果不是则直接返回默认值
        if not isinstance(origin_model_config, dict):
            return DEFAULT_CHAT_SERVICE_CONFIG["model_config"]

        runtime_config_id = origin_model_config.get("runtime_config_id") or origin_model_config.get("config_id")
        if runtime_config_id:
            try:
                query = self.db.session.query(UserRuntimeConfig).filter(
                    UserRuntimeConfig.id == UUID(str(runtime_config_id)),
                    UserRuntimeConfig.config_type == "chat_model",
                )
                if account_id:
                    query = query.filter(UserRuntimeConfig.account_id == account_id)
                runtime_config = query.one_or_none()
            except ValueError:
                runtime_config = None

            if runtime_config:
                parameters = origin_model_config.get("parameters", {})
                if not isinstance(parameters, dict):
                    parameters = {}
                return {
                    "runtime_config_id": str(runtime_config.id),
                    "account_id": str(runtime_config.account_id),
                    "display_name": runtime_config.display_name,
                    "model": runtime_config.model_name,
                    "provider_style": (runtime_config.extra or {}).get("provider_style", "openai"),
                    "parameters": {
                        "temperature": _coerce_number(parameters.get("temperature"), 0.7, 0, 2),
                        "max_tokens": _coerce_int(parameters.get("max_tokens"), 1024, 1, 128000),
                    },
                }

        # 可移植资产不携带创建者的 provider/model。没有有效 runtime_config_id
        # 时，始终绑定当前账号最近更新的聊天模型配置。
        if account_id:
            runtime_config = self.db.session.query(UserRuntimeConfig).filter(
                UserRuntimeConfig.account_id == account_id,
                UserRuntimeConfig.config_type == "chat_model",
            ).order_by(
                UserRuntimeConfig.updated_at.desc(),
                UserRuntimeConfig.created_at.desc(),
            ).first()
            if runtime_config:
                parameters = origin_model_config.get("parameters", {})
                if not isinstance(parameters, dict):
                    parameters = {}
                return {
                    "runtime_config_id": str(runtime_config.id),
                    "account_id": str(runtime_config.account_id),
                    "display_name": runtime_config.display_name,
                    "model": runtime_config.model_name,
                    "provider_style": (runtime_config.extra or {}).get("provider_style", "openai"),
                    "parameters": {
                        "temperature": _coerce_number(parameters.get("temperature"), 0.7, 0, 2),
                        "max_tokens": _coerce_int(parameters.get("max_tokens"), 1024, 1, 128000),
                    },
                }

        # 没有账号上下文时仅保留参数，禁止再生成固定 provider/model。
        parameters = origin_model_config.get("parameters", {})
        return {"parameters": parameters if isinstance(parameters, dict) else {}}

    def _process_and_validate_workflows(self, origin_workflows: list[UUID]) -> tuple[list[dict], list[UUID]]:
        """Resolve runnable Workflow tools while retaining every extant binding.

        A draft Workflow is intentionally not a runtime tool, but it is still a
        meaningful project/Spec binding.  Reading a chat-service config must
        never erase that binding merely because the Workflow is not published
        yet; only genuinely deleted Workflow IDs are removed from the stored
        configuration.
        """
        workflow_records = self.db.session.query(Workflow).filter(
            Workflow.id.in_(origin_workflows),
        ).all()
        workflow_dict = {str(workflow_record.id): workflow_record for workflow_record in workflow_records}

        # Keep existing draft and published IDs in their original order.  This
        # list is persisted by callers only to clean up deleted references.
        validate_workflows = [workflow_id for workflow_id in origin_workflows if str(workflow_id) in workflow_dict]

        # Only published Workflows are exposed to AgentRuntime as callable
        # tools; draft ones remain visible in the service/project configuration.
        workflows = []
        for workflow_id in validate_workflows:
            workflow = workflow_dict[str(workflow_id)]
            if workflow.status != WorkflowStatus.PUBLISHED:
                continue
            workflows.append({
                "id": str(workflow.id),
                "name": workflow.name,
                "tool_call_name": workflow.tool_call_name,
                "icon": workflow.icon,
                "description": workflow.description,
            })

        return workflows, validate_workflows

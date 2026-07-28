#!/usr/bin/env python
# pyright: reportIncompatibleVariableOverride=false, reportAssignmentType=false, reportArgumentType=false, reportIncompatibleMethodOverride=false, reportReturnType=false
# -*- coding: utf-8 -*-
"""
@Time    : 2024/12/18 19:55
@Author  : Open Source Contributors
@File    : tool_node.py
"""
import json
import time
from typing import Optional, Any
from uuid import UUID

from pydantic import PrivateAttr
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import BaseTool

from internal.core.tools.api_tools.entities import ToolEntity
from internal.core.tools.mcp_tools.entities import McpToolEntity
from internal.core.workflow.entities.node_entity import NodeResult, NodeStatus
from internal.core.workflow.entities.workflow_entity import WorkflowState
from internal.core.workflow.nodes import BaseNode
from internal.core.workflow.utils.helper import extract_variables_from_state
from internal.exception import FailException, NotFoundException
from internal.model import Tool
from .tool_entity import ToolNodeData


class ToolNode(BaseNode):
    """扩展插件节点"""
    node_data: ToolNodeData
    _tool: BaseTool = PrivateAttr(None)
    _account_id: UUID = PrivateAttr(None)

    def __init__(self, *args: Any, account_id: UUID, **kwargs: Any):
        """构造函数，完成对内置工具的初始化"""
        # 1.调用父类构造函数完成数据初始化
        super().__init__(*args, **kwargs)
        self._account_id = account_id

        # 2.导入依赖注入及工具提供者
        from app.http.module import injector

        # 3.判断是内置插件还是API插件，执行不同的操作
        if self.node_data.tool_type == "builtin_tool":
            from internal.core.tools.builtin_tools.providers import BuiltinProviderManager
            builtin_provider_manager = injector.get(BuiltinProviderManager)

            # 4.调用内置提供者获取内置插件
            _tool = builtin_provider_manager.get_tool(self.node_data.provider_id, self.node_data.tool_id)
            if not _tool:
                raise NotFoundException("该内置插件扩展不存在，请核实后重试")

            if self.node_data.provider_id == "local_files":
                from internal.service import FileArtifactService, UserConfigurationService

                configuration_service = injector.get(UserConfigurationService)
                file_artifact_service = injector.get(FileArtifactService)
                storage_root = configuration_service.get_local_files_base_directory()
                self._tool = _tool(
                    **self.node_data.params,
                    account_id=str(account_id),
                    storage_root=str(storage_root),
                    storage_key_prefix=f"accounts/{account_id}",
                    file_artifact_service=file_artifact_service,
                )
            elif self.node_data.provider_id == "data_asset":
                # 数据资产工具必须绑定当前 Workflow 账号，工具参数中不允许由用户伪造 account_id。
                self._tool = _tool(**self.node_data.params, account_id=str(account_id))
            else:
                self._tool = _tool(**self.node_data.params)
        elif self.node_data.tool_type == "provider_tool":
            # 5.统一协议工具：先按新 Tool ID 查询，再由 Provider source_type 选择适配器。
            from pkg.sqlalchemy import SQLAlchemy
            db = injector.get(SQLAlchemy)
            tool_record = db.session.query(Tool).filter(
                Tool.id == self.node_data.tool_id,
                Tool.provider_id == self.node_data.provider_id,
                Tool.account_id == account_id,
                Tool.enabled.is_(True),
                Tool.status == "active",
            ).one_or_none()
            if not tool_record or not tool_record.provider or tool_record.provider.status != "active":
                raise NotFoundException("该协议工具不存在、已失效或已禁用，请核实后重试")

            provider = tool_record.provider
            from internal.service import OfficialResourceExecutionBroker
            injector.get(OfficialResourceExecutionBroker).authorize_provider(provider, account_id)
            if provider.source_type == "api":
                from internal.core.tools.api_tools.providers import ApiProviderManager
                api_provider_manager = injector.get(ApiProviderManager)
                self._tool = api_provider_manager.get_tool(ToolEntity(
                    id=str(tool_record.id),
                    name=tool_record.name,
                    url=tool_record.url,
                    method=tool_record.method,
                    description=tool_record.description,
                    headers=provider.headers,
                    parameters=tool_record.parameters,
                ))
            elif provider.source_type == "mcp":
                from internal.core.tools.mcp_tools.providers import McpProviderManager
                mcp_provider_manager = injector.get(McpProviderManager)
                self._tool = mcp_provider_manager.get_tool(McpToolEntity(
                    provider_id=str(provider.id),
                    name=tool_record.name,
                    description=tool_record.description,
                    url=provider.url,
                    headers=provider.headers,
                    input_schema=tool_record.input_schema,
                    metadata=tool_record.tool_metadata,
                ))
            else:
                raise NotFoundException(f"暂不支持 {provider.source_type} 协议工具")
        else:
            raise NotFoundException("该扩展插件不存在，请核实后重试")

    def invoke(self, state: WorkflowState, config: Optional[RunnableConfig] = None) -> WorkflowState:
        """扩展插件执行节点，根据传递的信息调用预设的插件，涵盖内置插件及API插件"""
        # 1.提取节点中的输入数据
        start_at = time.perf_counter()
        inputs_dict = extract_variables_from_state(self.node_data.inputs, state)

        # 2.调用插件并获取结果
        try:
            result = self._tool.invoke(inputs_dict)
        except Exception as e:
            error_message = str(e).strip()[:300]
            if error_message:
                raise FailException(f"扩展插件执行失败：{error_message}")
            raise FailException("扩展插件执行失败，请稍后尝试")

        # 3.检测result是否为字符串，如果不是则转换
        if not isinstance(result, str):
            # 3.1[升级更新] 避免汉字被转义
            result = json.dumps(result, ensure_ascii=False)

        # 4.提取并构建输出数据结构
        outputs = {}
        if self.node_data.outputs:
            outputs[self.node_data.outputs[0].name] = result
        else:
            outputs["text"] = result

        # 5.构建响应状态并返回
        return {
            "node_results": [
                NodeResult(
                    node_data=self.node_data,
                    status=NodeStatus.SUCCEEDED,
                    inputs=inputs_dict,
                    outputs=outputs,
                    latency=(time.perf_counter() - start_at),
                )
            ]
        }

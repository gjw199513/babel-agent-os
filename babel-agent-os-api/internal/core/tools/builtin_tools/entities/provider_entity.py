#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/11 15:51
@Author  : Open Source Contributors
@File    : provider_entity.py
"""
import os
from typing import Any

import yaml
from pydantic import BaseModel, Field

from internal.core.tools.builtin_tools.entities.tool_entity import ToolEntity
from internal.lib.helper import dynamic_import


class ProviderEntity(BaseModel):
    """服务提供商实体，映射的数据是providers.yaml里的每条记录"""
    name: str  # 名字
    label: str  # 标签、展示给前端显示的
    description: str  # 描述
    background: str  # 图标的颜色
    category: str  # 分类信息
    created_at: int = 0  # 提供商/工具的创建时间戳
    source_kind: str = "builtin"  # builtin / github / mcp / api
    source_repo: str = ""  # 上游来源仓库
    source_commit: str = ""  # 集成时锁定的来源提交
    source_note_id: str = ""  # 知识库笔记 ID
    workflow_role: str = "node"  # node / component / template / agent_node


class Provider(BaseModel):
    """服务提供商，在该类下，可以获取到该服务提供商的所有工具、描述、图标等多个信息"""
    name: str  # 服务提供商的名字
    position: int  # 服务提供商的顺序
    provider_entity: ProviderEntity  # 服务提供商实体
    tool_entity_map: dict[str, ToolEntity] = Field(default_factory=dict)  # 工具实体映射表
    tool_func_map: dict[str, Any] = Field(default_factory=dict)  # 工具函数映射表

    def __init__(self, **kwargs):
        """构造函数，完成对应服务提供商的初始化"""
        super().__init__(**kwargs)
        self._provider_init()

    # class Config:
    #     """用到name属性就会报错"""
    #     protected_namespaces = ("name",)

    def get_tool(self, tool_name: str) -> Any:
        """根据工具的名字，来获取到该服务提供商下的指定工具"""
        return self.tool_func_map.get(tool_name)

    def get_tool_entity(self, tool_name: str) -> ToolEntity | None:
        """根据工具的名字，来获取到该服务提供商下的指定工具的实体/信息"""
        return self.tool_entity_map.get(tool_name)

    def get_tool_entities(self) -> list[ToolEntity]:
        """获取该服务提供商下的所有工具实体/信息列表"""
        return list(self.tool_entity_map.values())

    def _provider_init(self):
        """服务提供商初始化函数"""
        # 1.获取当前类的路径，计算的到对应服务提供商的地址/路径
        current_path = os.path.abspath(__file__)
        entities_path = os.path.dirname(current_path)
        provider_path = os.path.join(os.path.dirname(entities_path), "providers", self.name)

        # 2.组装获取positions.yaml数据
        positions_yaml_path = os.path.join(provider_path, "positions.yaml")
        with open(positions_yaml_path, encoding="utf-8") as f:
            positions_yaml_data = yaml.safe_load(f)

        # 3. Each entry may be a legacy flat tool name or a project package.
        # The package form keeps the provider id stable while isolating the
        # source metadata and implementation behind the upstream project.
        for entry in positions_yaml_data or []:
            if isinstance(entry, dict):
                package_id = str(entry["package_id"])
                tool_name = str(entry["tool_name"])
                package_path = os.path.join(provider_path, package_id)
                package_yaml_path = os.path.join(package_path, "package.yaml")
                with open(package_yaml_path, encoding="utf-8") as f:
                    package_data = yaml.safe_load(f) or {}
                tool_yaml_path = os.path.join(package_path, f"{tool_name}.yaml")
                module_name = f"internal.core.tools.builtin_tools.providers.{self.name}.{package_id}"
            else:
                package_id = ""
                tool_name = str(entry)
                package_data = {}
                package_path = provider_path
                tool_yaml_path = os.path.join(package_path, f"{tool_name}.yaml")
                module_name = f"internal.core.tools.builtin_tools.providers.{self.name}"

            with open(tool_yaml_path, encoding="utf-8") as f:
                tool_yaml_data = yaml.safe_load(f) or {}

            if package_id:
                tool_yaml_data.update({
                    "package_id": package_id,
                    "package_label": package_data.get("label", ""),
                    "package_description": package_data.get("description", ""),
                    "package_purpose": package_data.get("purpose", ""),
                    "package_service_surface": package_data.get("service_surface", ""),
                })

            self.tool_entity_map[tool_name] = ToolEntity(**tool_yaml_data)
            self.tool_func_map[tool_name] = dynamic_import(module_name, tool_name)

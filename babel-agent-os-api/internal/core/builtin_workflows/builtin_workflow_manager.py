#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""内置工作流管理器。"""
import os
import time

import yaml
from injector import inject, singleton
from pydantic import BaseModel, Field

from internal.core.builtin_chat_services.entities.category_entity import CategoryEntity
from internal.core.builtin_workflows.entities.builtin_workflow_entity import BuiltinWorkflowEntity
from internal.core.builtin_workflows.categories.categories import load_workflow_categories


@inject
@singleton
class BuiltinWorkflowManager(BaseModel):
    """内置工作流管理器"""
    builtin_workflow_map: dict[str, BuiltinWorkflowEntity] = Field(default_factory=dict)
    categories: list[CategoryEntity] = Field(default_factory=list)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._init_categories()
        self._init_builtin_workflow_map()

    def get_builtin_workflow(self, builtin_workflow_id: str) -> BuiltinWorkflowEntity | None:
        return self.builtin_workflow_map.get(builtin_workflow_id, None)

    def get_builtin_workflows(self) -> list[BuiltinWorkflowEntity]:
        return list(self.builtin_workflow_map.values())

    def get_categories(self) -> list[CategoryEntity]:
        return self.categories

    def _init_builtin_workflow_map(self):
        if self.builtin_workflow_map:
            return

        parent_path = os.path.dirname(os.path.abspath(__file__))
        builtin_workflows_yaml_path = os.path.join(parent_path, "builtin_workflows")
        if not os.path.exists(builtin_workflows_yaml_path):
            os.makedirs(builtin_workflows_yaml_path)
            return

        try:
            filenames = os.listdir(builtin_workflows_yaml_path)
        except OSError:
            return

        # Filesystem order differs across platforms; a stable catalogue keeps
        # API responses and category rendering deterministic between restarts.
        for filename in sorted(filenames):
            if not (filename.endswith(".yaml") or filename.endswith(".yml")):
                continue

            file_path = os.path.join(builtin_workflows_yaml_path, filename)
            if not os.path.isfile(file_path):
                continue

            try:
                with open(file_path, encoding="utf-8") as f:
                    yaml_content = f.read()
                    builtin_workflow = yaml.safe_load(yaml_content)
                if not builtin_workflow:
                    continue

                workflow_id = builtin_workflow.get("id") or os.path.splitext(filename)[0]
                name = builtin_workflow.get("name", workflow_id)
                self.builtin_workflow_map[workflow_id] = BuiltinWorkflowEntity(
                    id=workflow_id,
                    category=builtin_workflow.get("category", "general"),
                    name=name,
                    icon=builtin_workflow.get("icon", "https://cdn-icons-png.flaticon.com/512/2586/2586717.png"),
                    description=builtin_workflow.get("description", f"工作流: {name}"),
                    yaml_content=yaml_content,
                    created_at=builtin_workflow.get("created_at", int(time.time())),
                    source_kind=builtin_workflow.get("source_kind", "builtin"),
                    source_repo=builtin_workflow.get("source_repo", ""),
                    source_commit=builtin_workflow.get("source_commit", ""),
                    source_note_id=str(builtin_workflow.get("source_note_id", "")),
                    workflow_role=builtin_workflow.get("workflow_role", "node"),
                    github_tool_id=builtin_workflow.get("github_tool_id", ""),
                )
            except (OSError, TypeError, ValueError, yaml.YAMLError):
                continue

    def _init_categories(self):
        if not self.categories:
            self.categories = load_workflow_categories()

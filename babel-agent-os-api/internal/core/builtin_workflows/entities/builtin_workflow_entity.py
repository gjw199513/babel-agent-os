#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/10/9
@Author  : Open Source Contributors
@File    : builtin_workflow_entity.py
"""
from pydantic import BaseModel, ConfigDict, Field


class BuiltinWorkflowEntity(BaseModel):
    """内置工作流实体类"""
    id: str = Field(default="")
    category: str = Field(default="general")
    name: str = Field(default="")
    icon: str = Field(default="https://cdn-icons-png.flaticon.com/512/2586/2586717.png")
    description: str = Field(default="")
    yaml_content: str = Field(default="")
    created_at: int = Field(default=0)
    source_kind: str = Field(default="builtin")
    source_repo: str = Field(default="")
    source_commit: str = Field(default="")
    source_note_id: str = Field(default="")
    workflow_role: str = Field(default="node")
    github_tool_id: str = Field(default="")

    model_config = ConfigDict(arbitrary_types_allowed=True)

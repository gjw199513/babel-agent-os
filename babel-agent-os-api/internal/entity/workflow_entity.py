#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/12/21 09:27
@Author  : Open Source Contributors
@File    : workflow_entity.py
"""
from enum import Enum
from uuid import uuid4


class WorkflowStatus(str, Enum):
    """工作流状态类型枚举"""
    DRAFT = "draft"
    PUBLISHED = "published"


class WorkflowResultStatus(str, Enum):
    """工作流运行结果状态"""
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


# 工作流通用默认配置信息。新建工作流的草稿图由
# ``build_default_workflow_draft_graph`` 动态生成，避免多个工作流复用同一组节点 ID。
DEFAULT_WORKFLOW_CONFIG = {
    "graph": {},
    "draft_graph": {
        "nodes": [],
        "edges": []
    },
}


def build_default_workflow_draft_graph() -> dict:
    """生成一个尚未配置业务节点的、可见且连通的工作流骨架。"""
    start_id = str(uuid4())
    end_id = str(uuid4())
    return {
        "nodes": [
            {
                "id": start_id,
                "node_type": "start",
                "title": "开始",
                "description": "工作流入口",
                "position": {"x": 160, "y": 240},
                "inputs": [],
            },
            {
                "id": end_id,
                "node_type": "end",
                "title": "结束",
                "description": "工作流出口",
                "position": {"x": 560, "y": 240},
                "outputs": [],
            },
        ],
        "edges": [
            {
                "id": str(uuid4()),
                "source": start_id,
                "source_type": "start",
                "source_handle_id": None,
                "target": end_id,
                "target_type": "end",
            },
        ],
    }


def needs_default_workflow_draft_graph(graph: object) -> bool:
    """仅识别没有任何节点的历史草稿，绝不覆盖已有编排。"""
    return (
        not isinstance(graph, dict)
        or not isinstance(graph.get("nodes"), list)
        or not graph["nodes"]
    )

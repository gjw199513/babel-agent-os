#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/12/14 11:18
@Author  : Open Source Contributors
@File    : base_node.py
"""
from abc import ABC

from langchain_core.runnables import RunnableSerializable

from internal.core.workflow.entities.node_entity import BaseNodeData


class BaseNode(RunnableSerializable, ABC):
    """工作流节点基类"""
    node_data: BaseNodeData

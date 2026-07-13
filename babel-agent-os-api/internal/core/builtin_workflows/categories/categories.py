#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/10/9
@Author  : Open Source Contributors
@File    : categories.py
"""
import os
import yaml
from typing import List
from internal.core.builtin_chat_services.entities.category_entity import CategoryEntity


def load_workflow_categories() -> List[CategoryEntity]:
    """加载工作流分类"""
    current_path = os.path.abspath(__file__)
    parent_path = os.path.dirname(current_path)
    categories_yaml_path = os.path.join(parent_path, "categories.yaml")

    if not os.path.exists(categories_yaml_path):
        return [
            CategoryEntity(category="general", name="通用"),
            CategoryEntity(category="customer_service", name="客服"),
            CategoryEntity(category="data_analysis", name="数据分析"),
            CategoryEntity(category="content_generation", name="内容生成"),
            CategoryEntity(category="knowledge_assistant", name="知识库助手"),
            CategoryEntity(category="code_assistant", name="代码助手"),
            CategoryEntity(category="creative_writing", name="创意写作"),
        ]

    with open(categories_yaml_path, encoding="utf-8") as f:
        categories_data = yaml.safe_load(f) or []

    return [CategoryEntity(**category_data) for category_data in categories_data]


workflow_categories = load_workflow_categories()
workflow_category_dict = {category.category: category for category in workflow_categories}

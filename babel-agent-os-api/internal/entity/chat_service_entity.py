#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/11/15 21:41
@Author  : Open Source Contributors
@File    : chat_service_entity.py
"""
from enum import Enum

# 生成icon描述提示词模板
GENERATE_CHAT_SERVICE_ICON_PROMPT_TEMPLATE = """你是一个拥有10年经验的AI绘画工程师，可以将用户传递的`对话式服务名称`和`对话式服务描述`转换为对应对话式服务的icon描述。
该描述主要用于DallE AI绘画，并且该描述是英文，用户传递的数据如下:

对话式服务名称: {name}。
对话式服务描述: {description}。

并且除了icon描述提示词外，其他什么都不要生成"""


class ChatServiceStatus(str, Enum):
    """对话式服务状态枚举类"""
    DRAFT = "draft"
    PUBLISHED = "published"


class ChatServiceConfigType(str, Enum):
    """对话式服务配置类型枚举类"""
    DRAFT = "draft"
    PUBLISHED = "published"


# 应用默认配置信息
DEFAULT_CHAT_SERVICE_CONFIG = {
    "model_config": {
        "parameters": {
            "temperature": 0.5,
            "top_p": 0.85,
            "frequency_penalty": 0.2,
            "presence_penalty": 0.2,
            "max_tokens": 4000,
        },
    },
    "dialog_round": 3,
    "preset_prompt": "",  # 旧配置迁移字段；Agent 运行时使用 AGENTS.md
    "prompt_reference": {
        "enabled": False,
        "prompt_id": "",
        "version_id": "",
    },
    "tools": [],
    "workflows": [],
    "datasets": [],
    "retrieval_config": {
        "retrieval_strategy": "semantic",
        "k": 10,
        "score": 0.5,
    },
    "long_term_memory": {
        "enable": True,
    },
    "opening_statement": "",
    "opening_questions": [],
    "speech_to_text": {
        "enable": False,
    },
    "text_to_speech": {
        "enable": False,
        "voice": "echo",
        "auto_play": False,
    },
    "suggested_after_answer": {
        "enable": True,
    },
    "review_config": {
        "enable": False,
        "keywords": [],
        "inputs_config": {
            "enable": False,
            "preset_response": "",
        },
        "outputs_config": {
            "enable": False,
        },
    },
    "skill_reference_mode": "auto",
    "skill_references": [],
}

#!/usr/bin/env python
# -*- coding: utf-8 -*-
from langchain_anthropic import ChatAnthropic

from internal.core.language_model.entities.model_entity import BaseLanguageModel


class Chat(ChatAnthropic, BaseLanguageModel):
    """Anthropic聊天模型"""
    pass

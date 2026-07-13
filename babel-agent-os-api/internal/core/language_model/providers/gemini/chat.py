#!/usr/bin/env python
# -*- coding: utf-8 -*-
from langchain_google_genai import ChatGoogleGenerativeAI

from internal.core.language_model.entities.model_entity import BaseLanguageModel


class Chat(ChatGoogleGenerativeAI, BaseLanguageModel):
    """Gemini聊天模型"""
    pass

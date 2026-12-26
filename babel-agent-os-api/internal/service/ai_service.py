#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/11/23 15:41
@Author  : Open Source Contributors
@File    : ai_service.py
"""
import json
from dataclasses import dataclass
from typing import Generator
from uuid import UUID

from injector import inject
from internal.entity.ai_entity import OPTIMIZE_PROMPT_TEMPLATE
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from internal.exception import ForbiddenException
from internal.model import Account, ChatService, Message
from pkg.sqlalchemy import SQLAlchemy
from .base_service import BaseService
from .conversation_service import ConversationService
from .language_model_service import LanguageModelService


@inject
@dataclass
class AIService(BaseService):
    """AI服务"""
    db: SQLAlchemy
    conversation_service: ConversationService
    language_model_service: LanguageModelService

    def generate_suggested_questions_from_message_id(self, message_id: UUID, account: Account) -> list[str]:
        """根据传递的消息id+账号生成建议问题列表"""
        # 1.查询消息并校验权限信息
        message = self.get(Message, message_id)
        if not message or message.created_by != account.id:
            raise ForbiddenException("该条消息不存在或无权限")

        # 2.构建对话历史列表
        histories = f"Human: {message.query}\nAI: {message.answer}"

        # 3.公开 Web Chat 的访客 UUID 只用于消息归属，模型配置仍按服务所有者读取。
        model_account_id = account.id
        owner = self.get(ChatService, message.chat_service_id)
        if owner and owner.account_id != account.id:
            model_account_id = owner.account_id

        # 4.调用服务生成建议问题
        try:
            return self.conversation_service.generate_suggested_questions(histories, model_account_id)
        except TypeError as exc:
            # 保留旧的测试替身/扩展实现兼容性；正式实现始终走账号模型配置。
            if "positional argument" not in str(exc) and "positional arguments" not in str(exc):
                raise
            return self.conversation_service.generate_suggested_questions(histories)

    def optimize_prompt(self, prompt: str, account_id: UUID) -> Generator[str, None, None]:
        """根据传递的prompt进行优化生成"""
        # 1.构建优化prompt的提示词模板
        prompt_template = ChatPromptTemplate.from_messages([
            ("system", OPTIMIZE_PROMPT_TEMPLATE),
            ("human", "{prompt}")
        ])

        # 2.构建LLM
        llm = self.language_model_service.load_language_model({
            "account_id": str(account_id),
            "parameters": {"temperature": 0.5},
        })

        # 3.组装优化链
        optimize_chain = prompt_template | llm | StrOutputParser()

        # 4.调用链并流式事件返回
        for optimize_prompt in optimize_chain.stream({"prompt": prompt}):
            # 5.组装响应数据
            data = {"optimize_prompt": optimize_prompt}
            yield f"event: optimize_prompt\ndata: {json.dumps(data)}\n\n"

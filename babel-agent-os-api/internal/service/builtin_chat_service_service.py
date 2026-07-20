#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/12/11 16:57
@Author  : Open Source Contributors
@File    : builtin_chat_service_service.py
"""
from dataclasses import dataclass
from typing import cast
from uuid import UUID

from injector import inject

from internal.core.builtin_chat_services import BuiltinChatServiceManager
from internal.core.builtin_chat_services.entities.builtin_chat_service_entity import BuiltinChatServiceEntity
from internal.core.builtin_chat_services.entities.category_entity import CategoryEntity
from internal.entity.chat_service_entity import ChatServiceConfigType
from internal.entity.chat_service_entity import ChatServiceStatus
from internal.exception import NotFoundException
from internal.model import Account, ChatService, ChatServiceConfigVersion
from pkg.sqlalchemy import SQLAlchemy
from .base_service import BaseService
from .language_model_service import LanguageModelService
from .chat_service_memory_service import ChatServiceMemoryService


@inject
@dataclass
class BuiltinChatServiceService(BaseService):
    """内置对话式服务"""
    db: SQLAlchemy
    builtin_chat_service_manager: BuiltinChatServiceManager
    language_model_service: LanguageModelService
    chat_service_memory_service: ChatServiceMemoryService

    def get_categories(self) -> list[CategoryEntity]:
        """获取分类列表信息"""
        return self.builtin_chat_service_manager.get_categories()

    def get_builtin_chat_services(self) -> list[BuiltinChatServiceEntity]:
        """获取所有内置对话式服务模板实体信息列表"""
        return self.builtin_chat_service_manager.get_builtin_chat_services()

    def add_builtin_chat_service_to_space(self, builtin_chat_service_id: str, account: Account) -> ChatService:
        """将指定的内置对话式服务模板添加到个人空间下"""
        # 1.获取内置对话式服务模板信息，并检测是否存在
        builtin_chat_service = self.builtin_chat_service_manager.get_builtin_chat_service(builtin_chat_service_id)
        if not builtin_chat_service:
            raise NotFoundException("该内置对话式服务模板不存在，请核实后重试")

        model_config = self.language_model_service.resolve_model_config_for_account(
            builtin_chat_service.language_model_config,
            cast(UUID, account.id),
        )

        # 2.创建自定提交上下文
        with self.db.auto_commit():
            # 3.创建对话式服务信息
            app = ChatService(
                account_id=account.id,
                status=ChatServiceStatus.DRAFT,
                **builtin_chat_service.model_dump(include={"name", "icon", "description"})
            )
            self.db.session.add(app)
            self.db.session.flush()

            # 4.创建草稿配置信息
            draft_chat_service_config = ChatServiceConfigVersion(
                chat_service_id=app.id,
                model_config=model_config,
                config_type=ChatServiceConfigType.DRAFT,
                **builtin_chat_service.model_dump(include={
                    "dialog_round", "preset_prompt", "tools", "retrieval_config", "long_term_memory",
                    "opening_statement", "opening_questions", "speech_to_text", "text_to_speech",
                    "review_config", "suggested_after_answer",
                })
            )
            self.db.session.add(draft_chat_service_config)
            self.db.session.flush()

            # 5.更新对话式服务草稿配置
            app.draft_chat_service_config_id = draft_chat_service_config.id

        self.chat_service_memory_service.ensure_workspace(app)
        return app

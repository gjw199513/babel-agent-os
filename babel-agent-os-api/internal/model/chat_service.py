#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/6/19 上午11:16
@Author  : Open Source Contributors
@File    : chat_service.py
"""
from datetime import datetime

from sqlalchemy import (
    Column,
    String,
    Text,
    Integer,
    DateTime,
    PrimaryKeyConstraint,
    Index,
)

from internal.entity.chat_service_entity import DEFAULT_CHAT_SERVICE_CONFIG, ChatServiceConfigType, ChatServiceStatus
from internal.entity.conversation_entity import InvokeFrom
from internal.entity.platform_entity import WechatConfigStatus
from internal.extension.database_extension import db
from internal.lib.id_generator import uuid7
from pkg.sqlalchemy.types import JSONB, UUID
from .conversation import Conversation
from .platform import WechatConfig
from ..lib.helper import generate_random_string


class ChatService(db.Model):
    """对话式服务基础模型类"""
    __tablename__ = "chat_service"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_chat_service_id"),
        Index("chat_service_account_id_idx", "account_id"),
        Index("chat_service_token_idx", "token"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    account_id = Column(UUID, nullable=False)  # 创建账号id
    chat_service_config_id = Column(UUID, nullable=True)  # 发布配置id，当值为空时代表没有发布
    draft_chat_service_config_id = Column(UUID, nullable=True)  # 关联的草稿配置id
    debug_conversation_id = Column(UUID, nullable=True)  # 对话式服务调试会话id，为None则代表没有会话信息
    name = Column(String(255), nullable=False, default="")  # 对话式服务名称
    icon = Column(String(255), nullable=False, default="")  # 对话式服务图标
    description = Column(Text, nullable=False, default="")  # 对话式服务描述
    token = Column(String(255), nullable=True, default="")  # 对话式服务凭证信息
    status = Column(String(255), nullable=False, default="")  # 对话式服务状态
    updated_at = Column(
        DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
    )
    created_at = Column(DateTime, nullable=False, default=datetime.now)

    @property
    def draft_chat_service_config(self) -> "ChatServiceConfigVersion":
        """只读属性，返回当前对话式服务的草稿配置"""
        # 1.获取当前对话式服务的草稿配置
        chat_service_config_version = db.session.query(ChatServiceConfigVersion).filter(
            ChatServiceConfigVersion.chat_service_id == self.id,
            ChatServiceConfigVersion.config_type == ChatServiceConfigType.DRAFT,
        ).one_or_none()

        # 2.检测配置是否存在，如果不存在则创建一个默认值
        if not chat_service_config_version:
            chat_service_config_version = ChatServiceConfigVersion(
                chat_service_id=self.id,
                version=0,
                config_type=ChatServiceConfigType.DRAFT,
                **DEFAULT_CHAT_SERVICE_CONFIG
            )
            db.session.add(chat_service_config_version)
            db.session.commit()

        return chat_service_config_version

    @property
    def chat_service_config(self) -> "ChatServiceConfig":
        """只读属性，返回当前对话式服务的运行配置"""
        if not self.chat_service_config_id:
            return None
        return db.session.query(ChatServiceConfig).get(self.chat_service_config_id)

    @property
    def debug_conversation(self) -> "Conversation":
        """获取对话式服务的调试会话记录"""
        # 1.根据debug_conversation_id获取调试会话记录
        debug_conversation = None
        if self.debug_conversation_id is not None:
            debug_conversation = db.session.query(Conversation).filter(
                Conversation.id == self.debug_conversation_id,
                Conversation.invoke_from == InvokeFrom.DEBUGGER,
            ).one_or_none()

        # 2.检测数据是否存在，如果不存在则创建
        if not self.debug_conversation_id or not debug_conversation:
            # 3.开启数据库自动提交上下文
            with db.auto_commit():
                # 4.创建对话式服务调试会话记录并刷新获取会话id
                debug_conversation = Conversation(
                    chat_service_id=self.id,
                    name="New Conversation",
                    invoke_from=InvokeFrom.DEBUGGER,
                    created_by=self.account_id,
                )
                db.session.add(debug_conversation)
                db.session.flush()

                # 5.更新当前记录的debug_conversation_id
                self.debug_conversation_id = debug_conversation.id

        return debug_conversation

    @property
    def token_with_default(self) -> str:
        """获取带有默认值的token"""
        # 1.判断状态是否为已发布
        if self.status != ChatServiceStatus.PUBLISHED:
            # 2.非发布的情况下需要清空数据，并提交更新
            if self.token is not None or self.token != "":
                self.token = None
                db.session.commit()
            return ""

        # 3.已发布状态需要判断token是否存在，不存在则生成
        if self.token is None or self.token == "":
            self.token = generate_random_string(16)
            db.session.commit()

        return self.token

    @property
    def wechat_config(self) -> "WechatConfig":
        """获取对话式服务的微信发布配置信息"""
        # 1.获取当前对话式服务的微信配置信息
        config = db.session.query(WechatConfig).filter(
            WechatConfig.chat_service_id == self.id,
        ).one_or_none()

        # 2.检测配置是否存在，不存在则创建
        if not config:
            config = WechatConfig(chat_service_id=self.id, status=WechatConfigStatus.UNCONFIGURED)
            db.session.add(config)
            db.session.commit()

        # 3.检查wechat_config只要chat_service_id、app_secret和token有一个没填写则更新配置状态
        if config.status == WechatConfigStatus.CONFIGURED:
            if not config.wechat_app_id or not config.wechat_app_secret or not config.wechat_token:
                config.status = WechatConfigStatus.UNCONFIGURED
                db.session.commit()

        # 4.检测对话式服务发布状态与配置信息是否匹配，不匹配则更新
        if self.status == ChatServiceStatus.DRAFT:
            # 5.草稿配置，检查WechatConfig是否设置为已发布，是的话则更新
            if config.status == WechatConfigStatus.CONFIGURED:
                config.status = WechatConfigStatus.UNCONFIGURED
                db.session.commit()
        elif self.status == ChatServiceStatus.PUBLISHED:
            # 6.已发布配置，检测WechatConfig如果填写了chat_service_id、app_secret与token，则更新配置信息
            if config.status == WechatConfigStatus.UNCONFIGURED:
                if config.wechat_app_id and config.wechat_app_secret and config.wechat_token:
                    config.status = WechatConfigStatus.CONFIGURED
                    db.session.commit()

        return config


class ChatServiceConfig(db.Model):
    """对话式服务配置模型"""
    __tablename__ = "chat_service_config"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_chat_service_config_id"),
        Index("chat_service_config_chat_service_id_idx", "chat_service_id"),
    )

    id = Column(UUID, nullable=False, default=uuid7)  # 配置id
    chat_service_id = Column(UUID, nullable=False)  # 关联对话式服务id
    model_config = Column(JSONB, nullable=False, default=dict)  # 模型配置
    dialog_round = Column(Integer, nullable=False, default=0)  # 鞋带上下文轮数
    preset_prompt = Column(Text, nullable=False, default="")  # 预设prompt
    agents_hash = Column(String(128), nullable=False, default="")  # AGENTS.md 内容指纹
    prompt_reference = Column(JSONB, nullable=False, default=dict)  # 复用的提示词引用
    tools = Column(JSONB, nullable=False, default=list)  # 对话式服务关联工具列表
    workflows = Column(JSONB, nullable=False, default=list)  # 对话式服务关联的工作流列表
    retrieval_config = Column(JSONB, nullable=False, default=list)  # 检索配置
    long_term_memory = Column(JSONB, nullable=False, default=dict)  # 长期记忆配置
    opening_statement = Column(Text, nullable=False, default="")  # 开场白文案
    opening_questions = Column(JSONB, nullable=False, default=list)  # 开场白建议问题列表
    speech_to_text = Column(JSONB, nullable=False, default=dict)  # 语音转文本配置
    text_to_speech = Column(JSONB, nullable=False, default=dict)  # 文本转语音配置
    suggested_after_answer = Column(
        JSONB,
        nullable=False,
        default=lambda: {"enable": False},
    )  # 回答后生成建议问题
    review_config = Column(JSONB, nullable=False, default=dict)  # 审核配置
    skill_reference_mode = Column(String(16), nullable=False, default="auto")
    skill_references = Column(JSONB, nullable=False, default=list)
    updated_at = Column(
        DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
    )
    created_at = Column(DateTime, nullable=False, default=datetime.now)

    @property
    def chat_service_dataset_joins(self) -> list["ChatServiceDatasetJoin"]:
        """只读属性，获取配置的知识库关联记录"""
        return (
            db.session.query(ChatServiceDatasetJoin).filter(
                ChatServiceDatasetJoin.chat_service_id == self.chat_service_id
            ).all()
        )


class ChatServiceConfigVersion(db.Model):
    """对话式服务配置版本历史表，用于存储草稿配置+历史发布配置"""
    __tablename__ = "chat_service_config_version"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_chat_service_config_version_id"),
        Index("chat_service_config_version_chat_service_id_idx", "chat_service_id"),
    )

    id = Column(UUID, nullable=False, default=uuid7)  # 配置id
    chat_service_id = Column(UUID, nullable=False)  # 关联对话式服务id
    model_config = Column(JSONB, nullable=False, default=dict)  # 模型配置
    dialog_round = Column(Integer, nullable=False, default=0)  # 鞋带上下文轮数
    preset_prompt = Column(Text, nullable=False, default="")  # 人设与回复逻辑
    agents_hash = Column(String(128), nullable=False, default="")  # AGENTS.md 内容指纹
    prompt_reference = Column(JSONB, nullable=False, default=dict)  # 复用的提示词引用
    tools = Column(JSONB, nullable=False, default=list)  # 对话式服务关联的工具列表
    workflows = Column(JSONB, nullable=False, default=list)  # 对话式服务关联的工作流列表
    datasets = Column(JSONB, nullable=False, default=list)  # 对话式服务关联的知识库列表
    retrieval_config = Column(JSONB, nullable=False, default=dict)  # 检索配置
    long_term_memory = Column(JSONB, nullable=False, default=dict)  # 长期记忆配置
    opening_statement = Column(Text, nullable=False, default="")  # 开场白文案
    opening_questions = Column(JSONB, nullable=False, default=list)  # 开场白建议问题列表
    speech_to_text = Column(JSONB, nullable=False, default=dict)  # 语音转文本配置
    text_to_speech = Column(JSONB, nullable=False, default=dict)  # 文本转语音配置
    suggested_after_answer = Column(
        JSONB,
        nullable=False,
        default=lambda: {"enable": False},
    )  # 回答后生成建议问题
    review_config = Column(JSONB, nullable=False, default=dict)  # 审核配置
    skill_reference_mode = Column(String(16), nullable=False, default="auto")
    skill_references = Column(JSONB, nullable=False, default=list)
    version = Column(Integer, nullable=False, default=0)  # 发布版本号
    config_type = Column(String(255), nullable=False, default="")  # 配置类型
    updated_at = Column(
        DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
    )
    created_at = Column(DateTime, nullable=False, default=datetime.now)


class ChatServiceDatasetJoin(db.Model):
    """对话式服务知识库关联表模型"""
    __tablename__ = "chat_service_dataset_join"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_chat_service_dataset_join_id"),
        Index("chat_service_dataset_join_chat_service_id_dataset_id_idx", "chat_service_id", "dataset_id"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    chat_service_id = Column(UUID, nullable=False)
    dataset_id = Column(UUID, nullable=False)
    updated_at = Column(
        DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
    )
    created_at = Column(DateTime, nullable=False, default=datetime.now)


class ChatServiceSkill(db.Model):
    """对话服务 Skill 的物理副本与来源绑定。"""

    __tablename__ = "chat_service_skill"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_chat_service_skill_id"),
        Index("chat_service_skill_chat_service_id_idx", "chat_service_id"),
        Index("chat_service_skill_source_asset_id_idx", "source_asset_id"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    chat_service_id = Column(UUID, nullable=False)
    source_type = Column(String(16), nullable=False, default="local")
    source_asset_id = Column(UUID, nullable=True)
    source_asset_name = Column(String(255), nullable=False, default="")
    original_name = Column(String(255), nullable=False, default="")
    display_name = Column(String(255), nullable=False, default="")
    description = Column(Text, nullable=False, default="")
    storage_prefix = Column(String(512), nullable=False, default="")
    source_package_hash = Column(String(128), nullable=False, default="")
    local_package_hash = Column(String(128), nullable=False, default="")
    source_status = Column(String(32), nullable=False, default="local_only")
    enabled = Column(Integer, nullable=False, default=1)
    static_scan_report = Column(JSONB, nullable=False, default=dict)
    created_at = Column(DateTime, nullable=False, default=datetime.now)
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now)

#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2025/2/21 16:01
@Author  : Open Source Contributors
@File    : platform.py
"""
from datetime import datetime

from sqlalchemy import (
    Column,
    String,
    DateTime,
    Boolean,
    PrimaryKeyConstraint,
    Index,
)

from internal.entity.conversation_entity import InvokeFrom
from internal.extension.database_extension import db
from internal.lib.id_generator import uuid7
from pkg.sqlalchemy.types import UUID
from pkg.sqlalchemy.types import JSONB
from .conversation import Conversation


class WechatConfig(db.Model):
    """对话式服务微信配置信息"""
    __tablename__ = "wechat_config"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_wechat_config_id"),
        Index("wechat_config_chat_service_id_idx", "chat_service_id"),
    )

    id = Column(UUID, nullable=False, default=uuid7)  # 配置id
    chat_service_id = Column(UUID, nullable=False)  # 配置关联对话式服务id
    wechat_app_id = Column(String(255), nullable=True, default="")  # 微信公众号开发者id
    wechat_app_secret = Column(String(255), nullable=True, default="")  # 微信公众号开发者秘钥
    wechat_token = Column(String(255), nullable=True, default="")  # 微信公众号校验凭证
    status = Column(String(255), nullable=False, default="")  # 配置状态
    updated_at = Column(
        DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
    )  # 更新时间
    created_at = Column(DateTime, nullable=False, default=datetime.now)  # 创建时间


class ChatServiceChannelConfig(db.Model):
    """对话式服务发布渠道配置"""
    __tablename__ = "chat_service_channel_config"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_chat_service_channel_config_id"),
        Index("chat_service_channel_config_channel_idx", "chat_service_id", "channel_key"),
        Index("chat_service_channel_config_chat_service_id_idx", "chat_service_id"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    chat_service_id = Column(UUID, nullable=False)
    channel_key = Column(String(100), nullable=False, default="")
    account_id = Column(UUID, nullable=False)
    config = Column(JSONB, nullable=False, default=dict)
    status = Column(String(50), nullable=False, default="")
    enabled = Column(Boolean, nullable=False, default=False)
    capabilities = Column(JSONB, nullable=False, default=list)
    last_error = Column(String(1024), nullable=False, default="")
    updated_at = Column(
        DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
    )
    created_at = Column(DateTime, nullable=False, default=datetime.now)


class WechatEndUser(db.Model):
    """微信公众号与终端用户标识关联表"""
    __tablename__ = "wechat_end_user"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_wechat_end_user_id"),
        Index("wechat_end_user_openid_chat_service_id_idx", "openid", "chat_service_id"),
    )

    id = Column(UUID, nullable=False, default=uuid7)  # 记录id
    openid = Column(String, nullable=False)  # 发送方账号，数据其实是openid(FromUserName/source)
    chat_service_id = Column(UUID, nullable=False)  # 关联配置的对话式服务id
    end_user_id = Column(UUID, nullable=False)  # 关联的终端用户id
    updated_at = Column(
        DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
    )  # 更新时间
    created_at = Column(DateTime, nullable=False, default=datetime.now)  # 创建时间

    @property
    def conversation(self) -> "Conversation":
        """获取微信终端用户的会话记录，如果没有则创建"""
        # 1.查询会话记录
        conversation = db.session.query(Conversation).filter(
            Conversation.created_by == self.end_user_id,
            Conversation.invoke_from == InvokeFrom.SERVICE_API,
            ~Conversation.is_deleted,
        ).one_or_none()

        # 2.判断会话是否存在，不存在则创建
        if not conversation:
            with db.auto_commit():
                conversation = Conversation(
                    chat_service_id=self.chat_service_id,
                    name="New Conversation",
                    invoke_from=InvokeFrom.SERVICE_API,
                    created_by=self.end_user_id,
                )
                db.session.add(conversation)

        return conversation


class WechatMessage(db.Model):
    """微信公众号消息模型，用于记录未推送的消息记录"""
    __tablename__ = "wechat_message"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_wechat_message_id"),
        Index("wechat_message_wechat_end_user_id_idx", "wechat_end_user_id"),
    )

    id = Column(UUID, nullable=False, default=uuid7)  # 记录id
    wechat_end_user_id = Column(UUID, nullable=False)  # 关联的微信终端用户id
    message_id = Column(UUID, nullable=False)  # 关联的消息id
    is_pushed = Column(Boolean, nullable=False, default=False)  # 是否推送，默认为false表示未推送
    updated_at = Column(
        DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
    )  # 更新时间
    created_at = Column(DateTime, nullable=False, default=datetime.now)  # 创建时间

#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/12/4 19:16
@Author  : Open Source Contributors
@File    : end_user.py
"""
from datetime import datetime

from sqlalchemy import (
    Column,
    DateTime,
    PrimaryKeyConstraint,
    Index,
)

from internal.extension.database_extension import db
from internal.lib.id_generator import uuid7
from pkg.sqlalchemy.types import UUID


class EndUser(db.Model):
    """终端用户表模型"""
    __tablename__ = "end_user"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_end_user_id"),
        Index("end_user_tenant_id_idx", "tenant_id"),
        Index("end_user_chat_service_id_idx", "chat_service_id"),
    )

    id = Column(UUID, nullable=False, default=uuid7)  # 终端id
    tenant_id = Column(UUID, nullable=False)  # 归属的账号/空间id
    chat_service_id = Column(UUID, nullable=False)  # 归属对话式服务的id，终端用户只能在应用下使用
    updated_at = Column(
        DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
    )
    created_at = Column(DateTime, nullable=False, default=datetime.now)

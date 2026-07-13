#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/12/4 19:15
@Author  : Open Source Contributors
@File    : api_key.py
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

from internal.extension.database_extension import db
from internal.lib.id_generator import uuid7
from pkg.sqlalchemy.types import UUID
from .account import Account


class ApiKey(db.Model):
    """API秘钥模型"""
    __tablename__ = "api_key"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_api_key_id"),
        Index("api_key_account_id_idx", "account_id"),
        Index("api_key_api_key_idx", "api_key"),
    )

    id = Column(UUID, nullable=False, default=uuid7)  # 记录id
    account_id = Column(UUID, nullable=False)  # 关联账号id
    api_key = Column(String(255), nullable=False, default="")  # 加密后的api秘钥
    is_active = Column(Boolean, nullable=False, default=False)  # 是否激活，为true时可以使用
    remark = Column(String(255), nullable=False, default="")  # 备注信息
    updated_at = Column(
        DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
    )
    created_at = Column(DateTime, nullable=False, default=datetime.now)

    @property
    def account(self) -> "Account":
        """只读属性，返回该秘钥归属的账号信息"""
        return db.session.query(Account).get(self.account_id)

#!/usr/bin/env python
# -*- coding: utf-8 -*-
from datetime import datetime

from sqlalchemy import Column, DateTime, Index, PrimaryKeyConstraint, String, Text

from internal.extension.database_extension import db
from internal.lib.id_generator import uuid7
from pkg.sqlalchemy.types import JSONB, UUID


class LocalBootstrapState(db.Model):
    """本地启动初始化状态。"""

    __tablename__ = "local_bootstrap_state"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_local_bootstrap_state_id"),
        Index("local_bootstrap_state_key_idx", "key", unique=True),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    key = Column(String(255), nullable=False, default="")
    value = Column(String(255), nullable=False, default="")
    updated_at = Column(
        DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
    )
    created_at = Column(DateTime, nullable=False, default=datetime.now)


class UserRuntimeConfig(db.Model):
    """用户自定义运行配置。"""

    __tablename__ = "user_runtime_config"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_user_runtime_config_id"),
        Index("user_runtime_config_account_type_idx", "account_id", "config_type"),
        Index("user_runtime_config_account_name_idx", "account_id", "display_name"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    account_id = Column(UUID, nullable=False)
    config_type = Column(String(64), nullable=False, default="")
    display_name = Column(String(255), nullable=False, default="")
    url = Column(String(1024), nullable=False, default="")
    api_key = Column(Text, nullable=False, default="")
    model_name = Column(String(255), nullable=False, default="")
    extra = Column(JSONB, nullable=False, default=dict)
    updated_at = Column(
        DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
    )
    created_at = Column(DateTime, nullable=False, default=datetime.now)

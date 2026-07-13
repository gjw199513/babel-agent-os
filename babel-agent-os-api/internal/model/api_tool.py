#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/15 10:17
@Author  : Open Source Contributors
@File    : api_tool.py
"""
from datetime import datetime

from sqlalchemy import (
    Column,
    String,
    Text,
    DateTime,
    PrimaryKeyConstraint,
    Index,
)

from internal.extension.database_extension import db
from internal.lib.id_generator import uuid7
from pkg.sqlalchemy.types import JSONB, UUID


class ApiToolProvider(db.Model):
    """API工具提供者模型"""
    __tablename__ = "api_tool_provider"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_api_tool_provider_id"),
        Index("api_tool_provider_account_id_idx", "account_id"),
        Index("api_tool_name_idx", "name"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    account_id = Column(UUID, nullable=False)
    name = Column(String(255), nullable=False, default="")
    icon = Column(String(255), nullable=False, default="")
    description = Column(Text, nullable=False, default="")
    openapi_schema = Column(Text, nullable=False, default="")
    headers = Column(JSONB, nullable=False, default=list)
    updated_at = Column(
        DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
    )
    created_at = Column(DateTime, nullable=False, default=datetime.now)

    @property
    def tools(self) -> list["ApiTool"]:
        return db.session.query(ApiTool).filter_by(provider_id=self.id).all()


class ApiTool(db.Model):
    """API工具表"""
    __tablename__ = "api_tool"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_api_tool_id"),
        Index("api_tool_account_id_idx", "account_id"),
        Index("api_tool_provider_id_name_idx", "provider_id", "name"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    account_id = Column(UUID, nullable=False)
    provider_id = Column(UUID, nullable=False)
    name = Column(String(255), nullable=False, default="")
    description = Column(Text, nullable=False, default="")
    url = Column(String(255), nullable=False, default="")
    method = Column(String(255), nullable=False, default="")
    parameters = Column(JSONB, nullable=False, default=list)
    updated_at = Column(
        DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
    )
    created_at = Column(DateTime, nullable=False, default=datetime.now)

    @property
    def provider(self) -> "ApiToolProvider":
        """只读属性，返回当前工具关联/归属的工具提供者信息"""
        return db.session.query(ApiToolProvider).get(self.provider_id)

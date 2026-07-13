#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2026/5/3 16:00
@Author  : opensource@example.invalid
@File    : mcp_tool.py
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


class McpToolProvider(db.Model):
    """MCP工具提供者模型"""
    __tablename__ = "mcp_tool_provider"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_mcp_tool_provider_id"),
        Index("mcp_tool_provider_account_id_idx", "account_id"),
        Index("mcp_tool_provider_name_idx", "name"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    account_id = Column(UUID, nullable=False)
    name = Column(String(255), nullable=False, default="")
    description = Column(Text, nullable=False, default="")
    transport = Column(String(255), nullable=False, default="http")
    url = Column(String(1024), nullable=False, default="")
    headers = Column(JSONB, nullable=False, default=dict)
    config = Column(JSONB, nullable=False, default=dict)
    mcp_schema = Column(Text, nullable=False, default="")
    updated_at = Column(
        DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
    )
    created_at = Column(DateTime, nullable=False, default=datetime.now)

    @property
    def tools(self) -> list["McpTool"]:
        return db.session.query(McpTool).filter_by(provider_id=self.id).all()


class McpTool(db.Model):
    """MCP工具表"""
    __tablename__ = "mcp_tool"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_mcp_tool_id"),
        Index("mcp_tool_account_id_idx", "account_id"),
        Index("mcp_tool_provider_id_name_idx", "provider_id", "name"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    account_id = Column(UUID, nullable=False)
    provider_id = Column(UUID, nullable=False)
    name = Column(String(255), nullable=False, default="")
    description = Column(Text, nullable=False, default="")
    input_schema = Column(JSONB, nullable=False, default=dict)
    tool_metadata = Column(JSONB, nullable=False, default=dict)
    updated_at = Column(
        DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
    )
    created_at = Column(DateTime, nullable=False, default=datetime.now)

    @property
    def provider(self) -> McpToolProvider:
        """只读属性，返回当前工具关联/归属的MCP工具提供者信息"""
        return db.session.query(McpToolProvider).get(self.provider_id)

#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Unified database-backed protocol tool registry.

API, MCP and future protocol integrations share these two tables.  The
protocol-specific columns are intentionally nullable and kept on the same
records so the runtime can add adapters without adding another table.
"""
from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Index,
    PrimaryKeyConstraint,
    String,
    Text,
    UniqueConstraint,
)

from internal.extension.database_extension import db
from internal.lib.id_generator import uuid7
from pkg.sqlalchemy.types import JSONB, UUID


class ToolProvider(db.Model):
    """A protocol source that exposes one or more callable tools."""

    __tablename__ = "tool_provider"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_tool_provider_id"),
        Index("tool_provider_account_source_idx", "account_id", "source_type"),
        Index("tool_provider_name_idx", "name"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    account_id = Column(UUID, nullable=False)
    source_type = Column(String(64), nullable=False, default="api")
    name = Column(String(255), nullable=False, default="")
    description = Column(Text, nullable=False, default="")
    status = Column(String(32), nullable=False, default="active")

    # Protocol configuration is retained as-is.  These fields keep the
    # existing API/MCP runtime contract during the one-time migration.
    icon = Column(String(255), nullable=False, default="")
    transport = Column(String(255), nullable=False, default="http")
    url = Column(String(1024), nullable=False, default="")
    headers = Column(JSONB, nullable=False, default=dict)
    config = Column(JSONB, nullable=False, default=dict)
    openapi_schema = Column(Text, nullable=False, default="")
    mcp_schema = Column(Text, nullable=False, default="")
    overrides = Column(JSONB, nullable=False, default=dict)
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now)
    created_at = Column(DateTime, nullable=False, default=datetime.now)

    @property
    def tools(self) -> list["Tool"]:
        return db.session.query(Tool).filter(Tool.provider_id == self.id).order_by(Tool.created_at).all()


class Tool(db.Model):
    """A single callable operation exposed by a ToolProvider."""

    __tablename__ = "tool"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_tool_id"),
        UniqueConstraint("provider_id", "tool_key", name="uq_tool_provider_key"),
        Index("tool_account_source_idx", "account_id", "source_type"),
        Index("tool_provider_key_idx", "provider_id", "tool_key"),
        Index("tool_name_idx", "name"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    account_id = Column(UUID, nullable=False)
    provider_id = Column(UUID, nullable=False)
    source_type = Column(String(64), nullable=False, default="api")
    tool_key = Column(String(255), nullable=False, default="")
    name = Column(String(255), nullable=False, default="")
    description = Column(Text, nullable=False, default="")
    status = Column(String(32), nullable=False, default="active")
    enabled = Column(Boolean, nullable=False, default=True)

    # API fields
    url = Column(String(1024), nullable=False, default="")
    method = Column(String(32), nullable=False, default="")
    parameters = Column(JSONB, nullable=False, default=list)

    # MCP fields
    input_schema = Column(JSONB, nullable=False, default=dict)
    tool_metadata = Column(JSONB, nullable=False, default=dict)

    # User-editable values are kept apart from the source contract.
    overrides = Column(JSONB, nullable=False, default=dict)
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now)
    created_at = Column(DateTime, nullable=False, default=datetime.now)

    @property
    def provider(self) -> ToolProvider:
        return db.session.query(ToolProvider).filter(ToolProvider.id == self.provider_id).one_or_none()

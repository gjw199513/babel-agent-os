#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Control-plane metadata for a chat service's Markdown memory file."""

from datetime import datetime

from sqlalchemy import Column, DateTime, Index, Integer, JSON, String, PrimaryKeyConstraint

from internal.extension.database_extension import db
from internal.lib.id_generator import uuid7
from pkg.sqlalchemy.types import UUID


class ChatServiceMemoryMetadata(db.Model):
    """Version and audit metadata; ``MEMORY.md`` remains the content source of truth."""

    __tablename__ = "chat_service_memory_metadata"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_chat_service_memory_metadata_id"),
        Index("chat_service_memory_metadata_chat_service_id_idx", "chat_service_id", unique=True),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    chat_service_id = Column(UUID, nullable=False)
    content_hash = Column(String(128), nullable=False, default="")
    version = Column(Integer, nullable=False, default=0)
    source = Column(String(32), nullable=False, default="system")
    last_operations = Column(JSON, nullable=False, default=list)
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now)
    created_at = Column(DateTime, nullable=False, default=datetime.now)

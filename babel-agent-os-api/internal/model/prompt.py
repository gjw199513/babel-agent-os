#!/usr/bin/env python
# -*- coding: utf-8 -*-
from datetime import datetime

from sqlalchemy import Column, DateTime, Index, Integer, PrimaryKeyConstraint, String, Text

from internal.extension.database_extension import db
from internal.lib.id_generator import uuid7
from pkg.sqlalchemy.types import JSONB, UUID


class Prompt(db.Model):
    """用户级 Prompt 资产。"""

    __tablename__ = "prompt"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_prompt_id"),
        Index("prompt_account_id_idx", "account_id"),
        Index("prompt_status_idx", "status"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    account_id = Column(UUID, nullable=False)
    name = Column(String(255), nullable=False, default="")
    description = Column(Text, nullable=False, default="")
    tags = Column(JSONB, nullable=False, default=list)
    draft_content = Column(Text, nullable=False, default="")
    default_version_id = Column(UUID, nullable=True)
    status = Column(String(50), nullable=False, default="draft")
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now)
    created_at = Column(DateTime, nullable=False, default=datetime.now)


class PromptVersion(db.Model):
    """提交后的 Prompt 版本。"""

    __tablename__ = "prompt_version"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_prompt_version_id"),
        Index("prompt_version_prompt_id_idx", "prompt_id"),
        Index("prompt_version_account_id_idx", "account_id"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    prompt_id = Column(UUID, nullable=False)
    account_id = Column(UUID, nullable=False)
    version_number = Column(Integer, nullable=False, default=1)
    content = Column(Text, nullable=False, default="")
    commit_message = Column(String(255), nullable=False, default="")
    structure = Column(JSONB, nullable=False, default=list)
    created_at = Column(DateTime, nullable=False, default=datetime.now)

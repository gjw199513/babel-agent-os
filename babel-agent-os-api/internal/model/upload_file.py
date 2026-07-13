#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/10/10 10:20
@Author  : Open Source Contributors
@File    : upload_file.py
"""
from datetime import datetime

from sqlalchemy import (
    Column,
    String,
    Integer,
    DateTime,
    PrimaryKeyConstraint,
    Index,
)

from internal.extension.database_extension import db
from internal.lib.id_generator import uuid7
from pkg.sqlalchemy.types import UUID


class UploadFile(db.Model):
    """上传文件模型"""
    __tablename__ = "upload_file"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_upload_file_id"),
        Index("upload_file_account_id_idx", "account_id"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    account_id = Column(UUID, nullable=False)
    name = Column(String(255), nullable=False, default="")
    key = Column(String(255), nullable=False, default="")
    size = Column(Integer, nullable=False, default=0)
    extension = Column(String(255), nullable=False, default="")
    mime_type = Column(String(255), nullable=False, default="")
    hash = Column(String(255), nullable=False, default="")
    updated_at = Column(
        DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
    )
    created_at = Column(DateTime, nullable=False, default=datetime.now)

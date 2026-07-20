#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""用户隔离数据资产元数据与审计记录。"""
from datetime import datetime

from sqlalchemy import Column, DateTime, Index, Integer, PrimaryKeyConstraint, String, Text

from internal.extension.database_extension import db
from internal.lib.id_generator import uuid7
from pkg.sqlalchemy.types import JSONB, UUID


class UserDataAsset(db.Model):
    """当前账号可见的额外业务数据表。"""

    __tablename__ = "user_data_asset"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_user_data_asset_id"),
        Index("user_data_asset_account_id_idx", "account_id"),
        Index("user_data_asset_account_name_idx", "account_id", "name", unique=True),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    account_id = Column(UUID, nullable=False)
    name = Column(String(255), nullable=False, default="")
    physical_table_name = Column(String(255), nullable=False, unique=True)
    schema = Column(JSONB, nullable=False, default=list)
    status = Column(String(32), nullable=False, default="active")
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now)
    created_at = Column(DateTime, nullable=False, default=datetime.now)


class UserDataAssetAudit(db.Model):
    """用户数据表受控编辑的前后值审计记录。"""

    __tablename__ = "user_data_asset_audit"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_user_data_asset_audit_id"),
        Index("user_data_asset_audit_asset_id_idx", "asset_id"),
        Index("user_data_asset_audit_account_id_idx", "account_id"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    asset_id = Column(UUID, nullable=False)
    account_id = Column(UUID, nullable=False)
    row_id = Column(String(64), nullable=True)
    action = Column(String(32), nullable=False, default="")
    source = Column(String(32), nullable=False, default="management")
    source_workflow_id = Column(UUID, nullable=True)
    source_run_id = Column(UUID, nullable=True)
    before_data = Column(JSONB, nullable=False, default=dict)
    after_data = Column(JSONB, nullable=False, default=dict)
    created_at = Column(DateTime, nullable=False, default=datetime.now)

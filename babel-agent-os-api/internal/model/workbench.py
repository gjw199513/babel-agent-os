#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""账号级工作台：收藏、分类和跨资产项目引用。"""
from datetime import datetime

from sqlalchemy import (
    Column,
    DateTime,
    Index,
    Integer,
    PrimaryKeyConstraint,
    String,
    Text,
    UniqueConstraint,
)

from internal.extension.database_extension import db
from internal.lib.id_generator import uuid7
from pkg.sqlalchemy.types import UUID


class WorkbenchProject(db.Model):
    """跨资产类型的项目容器，只保存项目元数据。"""

    __tablename__ = "workbench_project"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_workbench_project_id"),
        Index("workbench_project_owner_idx", "owner_type", "owner_id"),
        Index("workbench_project_updated_at_idx", "updated_at"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    owner_type = Column(String(32), nullable=False, default="account")
    owner_id = Column(UUID, nullable=False)
    name = Column(String(255), nullable=False, default="")
    description = Column(Text, nullable=False, default="")
    status = Column(String(32), nullable=False, default="active")
    icon = Column(String(255), nullable=False, default="icon-folder")
    color = Column(String(32), nullable=False, default="#4F46E5")
    cover_file_id = Column(UUID, nullable=True)
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now)
    created_at = Column(DateTime, nullable=False, default=datetime.now)


class WorkbenchProjectAsset(db.Model):
    """项目中的多态资产引用，不复制原资产。"""

    __tablename__ = "workbench_project_asset"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_workbench_project_asset_id"),
        UniqueConstraint(
            "project_id",
            "asset_type",
            "asset_id",
            name="uq_workbench_project_asset_ref",
        ),
        Index("workbench_project_asset_project_idx", "project_id"),
        Index("workbench_project_asset_ref_idx", "asset_type", "asset_id"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    project_id = Column(UUID, nullable=False)
    asset_type = Column(String(64), nullable=False)
    asset_id = Column(UUID, nullable=False)
    role = Column(String(32), nullable=False, default="reference")
    sort_order = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, nullable=False, default=datetime.now)


class WorkbenchFavorite(db.Model):
    """账号级常用资产收藏。"""

    __tablename__ = "workbench_favorite"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_workbench_favorite_id"),
        UniqueConstraint(
            "owner_type",
            "owner_id",
            "asset_type",
            "asset_id",
            name="uq_workbench_favorite_ref",
        ),
        Index("workbench_favorite_owner_idx", "owner_type", "owner_id"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    owner_type = Column(String(32), nullable=False, default="account")
    owner_id = Column(UUID, nullable=False)
    asset_type = Column(String(64), nullable=False)
    asset_id = Column(UUID, nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.now)


class WorkbenchCategory(db.Model):
    """按资产类型隔离的用户自定义扁平标签。"""

    __tablename__ = "workbench_category"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_workbench_category_id"),
        UniqueConstraint(
            "owner_type",
            "owner_id",
            "asset_type",
            "name",
            name="uq_workbench_category_owner_type_name",
        ),
        Index("workbench_category_owner_type_idx", "owner_type", "owner_id", "asset_type"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    owner_type = Column(String(32), nullable=False, default="account")
    owner_id = Column(UUID, nullable=False)
    asset_type = Column(String(64), nullable=False)
    name = Column(String(100), nullable=False, default="")
    sort_order = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, nullable=False, default=datetime.now)
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now)


class WorkbenchCategoryAsset(db.Model):
    """分类与资产的多对多引用，保存实际资产类型以支持跨类型分类。"""

    __tablename__ = "workbench_category_asset"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_workbench_category_asset_id"),
        UniqueConstraint(
            "category_id",
            "asset_type",
            "asset_id",
            name="uq_workbench_category_asset_ref",
        ),
        Index("workbench_category_asset_category_idx", "category_id"),
        Index("workbench_category_asset_type_idx", "asset_type", "asset_id"),
        Index("workbench_category_asset_asset_idx", "asset_id"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    category_id = Column(UUID, nullable=False)
    asset_type = Column(String(64), nullable=False)
    asset_id = Column(UUID, nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.now)

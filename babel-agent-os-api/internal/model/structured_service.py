#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/6/12 10:00
@Author  : Open Source Contributors
@File    : structured_service.py
"""
from datetime import datetime

from sqlalchemy import (
    Column,
    String,
    Text,
    DateTime,
    Float,
    PrimaryKeyConstraint,
    Index,
)

from internal.extension.database_extension import db
from internal.lib.id_generator import uuid7
from pkg.sqlalchemy.types import JSONB, UUID


class StructuredService(db.Model):
    """结构化服务模型"""
    __tablename__ = "structured_service"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_structured_service_id"),
        Index("structured_service_account_id_idx", "account_id"),
        Index("structured_service_workflow_id_idx", "workflow_id"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    account_id = Column(UUID, nullable=False)  # 创建账号id
    name = Column(String(255), nullable=False, default="")  # 结构化服务名称
    description = Column(Text, nullable=True, default="")  # 结构化服务描述
    icon = Column(String(255), nullable=True, default="")  # 结构化服务图标
    workflow_id = Column(UUID, nullable=False)  # 关联工作流id
    config = Column(JSONB, nullable=False, default=dict)  # 已发布的表单与展示配置
    draft_config = Column(JSONB, nullable=False, default=dict)  # 草稿的表单与展示配置
    status = Column(String(255), nullable=False, default="")  # 状态
    published_at = Column(DateTime, nullable=True)  # 发布时间
    updated_at = Column(
        DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
    )
    created_at = Column(DateTime, nullable=False, default=datetime.now)


class StructuredServiceExecution(db.Model):
    """结构化服务执行记录模型"""
    __tablename__ = "structured_service_execution"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_structured_service_execution_id"),
        Index("structured_service_execution_structured_service_id_idx", "structured_service_id"),
        Index("structured_service_execution_account_id_idx", "account_id"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    structured_service_id = Column(UUID, nullable=False)  # 关联结构化服务id
    account_id = Column(UUID, nullable=True)  # 允许匿名用户
    user_ip = Column(String(50), nullable=True, default="")  # 用户IP
    input_data = Column(JSONB, nullable=False, default=dict)  # 输入数据
    output_data = Column(JSONB, nullable=True, default=None)  # 输出数据
    status = Column(String(50), nullable=False, default="pending")  # 执行状态
    execution_time = Column(Float, nullable=True, default=0.0)  # 执行耗时(秒)
    updated_at = Column(
        DateTime,
        nullable=False,
        default=datetime.now,
        onupdate=datetime.now,
    )
    created_at = Column(DateTime, nullable=False, default=datetime.now)
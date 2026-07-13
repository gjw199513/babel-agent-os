#!/usr/bin/env python
# -*- coding: utf-8 -*-
from datetime import datetime

from sqlalchemy import Column, DateTime, Index, Integer, PrimaryKeyConstraint, String, Text

from internal.extension.database_extension import db
from internal.lib.id_generator import uuid7
from pkg.sqlalchemy.types import JSONB, UUID


class SolutionAsset(db.Model):
    """AgentOS 解决方案资产。"""

    __tablename__ = "solution_asset"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_solution_asset_id"),
        Index("solution_asset_account_id_idx", "account_id"),
        Index("solution_asset_workflow_id_idx", "workflow_id"),
        Index("solution_asset_status_idx", "status"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    account_id = Column(UUID, nullable=False)
    workflow_id = Column(UUID, nullable=True)
    current_version_id = Column(UUID, nullable=True)
    name = Column(String(255), nullable=False, default="")
    asset_type = Column(String(50), nullable=False, default="workflow")
    source_type = Column(String(50), nullable=False, default="text")
    status = Column(String(50), nullable=False, default="draft")
    description = Column(Text, nullable=False, default="")
    asset_metadata = Column("metadata", JSONB, nullable=False, default=dict)
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now)
    created_at = Column(DateTime, nullable=False, default=datetime.now)


class SolutionAssetVersion(db.Model):
    """AgentOS 解决方案资产版本快照。"""

    __tablename__ = "solution_asset_version"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_solution_asset_version_id"),
        Index("solution_asset_version_asset_id_idx", "asset_id"),
        Index("solution_asset_version_account_id_idx", "account_id"),
        Index("solution_asset_version_workflow_id_idx", "workflow_id"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    asset_id = Column(UUID, nullable=False)
    account_id = Column(UUID, nullable=False)
    workflow_id = Column(UUID, nullable=True)
    version_number = Column(Integer, nullable=False, default=1)
    source_text = Column(Text, nullable=False, default="")
    supplement_text = Column(Text, nullable=False, default="")
    spec = Column(JSONB, nullable=False, default=dict)
    mermaid = Column(Text, nullable=False, default="")
    node_summaries = Column(JSONB, nullable=False, default=list)
    node_notes = Column(JSONB, nullable=False, default=list)
    change_summary = Column(JSONB, nullable=False, default=list)
    draft_graph = Column(JSONB, nullable=False, default=dict)
    generation_source = Column(String(50), nullable=False, default="spec_to_graph")
    snapshot = Column(JSONB, nullable=False, default=dict)
    created_at = Column(DateTime, nullable=False, default=datetime.now)

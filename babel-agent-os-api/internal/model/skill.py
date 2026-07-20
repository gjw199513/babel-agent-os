#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Skill asset and immutable version snapshots."""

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
from pkg.sqlalchemy.types import JSONB, UUID


class Skill(db.Model):
    __tablename__ = "skill"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_skill_id"),
        Index("skill_account_id_idx", "account_id"),
        Index("skill_status_idx", "status"),
        UniqueConstraint("display_name", name="uq_skill_display_name"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    account_id = Column(UUID, nullable=False)
    display_name = Column(String(255), nullable=False, default="")
    original_name = Column(String(255), nullable=False, default="")
    description = Column(Text, nullable=False, default="")
    storage_prefix = Column(String(512), nullable=False, default="")
    draft_files = Column(JSONB, nullable=False, default=list)
    draft_manifest = Column(JSONB, nullable=False, default=list)
    working_tree_status = Column(String(32), nullable=False, default="synced")
    working_tree_skill_md_hash = Column(String(128), nullable=False, default="")
    working_tree_package_hash = Column(String(128), nullable=False, default="")
    default_version_id = Column(UUID, nullable=True)
    status = Column(String(50), nullable=False, default="draft")
    skill_md_hash = Column(String(128), nullable=False, default="")
    package_hash = Column(String(128), nullable=False, default="")
    static_scan_status = Column(String(50), nullable=False, default="pending")
    static_scan_report = Column(JSONB, nullable=False, default=dict)
    llm_scan_status = Column(String(50), nullable=False, default="not_run")
    llm_scan_report = Column(JSONB, nullable=False, default=dict)
    llm_report_language = Column(String(32), nullable=True)
    llm_report_package_hash = Column(String(128), nullable=True)
    updated_at = Column(
        DateTime, nullable=False, default=datetime.now, onupdate=datetime.now
    )
    created_at = Column(DateTime, nullable=False, default=datetime.now)


class SkillVersion(db.Model):
    __tablename__ = "skill_version"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_skill_version_id"),
        Index("skill_version_skill_id_idx", "skill_id"),
        Index("skill_version_account_id_idx", "account_id"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    skill_id = Column(UUID, nullable=False)
    account_id = Column(UUID, nullable=False)
    version_number = Column(Integer, nullable=False, default=1)
    parent_version_id = Column(UUID, nullable=True)
    files = Column(JSONB, nullable=False, default=list)
    manifest = Column(JSONB, nullable=False, default=list)
    skill_md_hash = Column(String(128), nullable=False, default="")
    package_hash = Column(String(128), nullable=False, default="")
    commit_message = Column(String(255), nullable=False, default="")
    static_scan_report = Column(JSONB, nullable=False, default=dict)
    llm_scan_report = Column(JSONB, nullable=False, default=dict)
    llm_report_language = Column(String(32), nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.now)

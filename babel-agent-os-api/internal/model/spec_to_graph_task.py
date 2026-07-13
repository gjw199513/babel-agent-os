#!/usr/bin/env python
# -*- coding: utf-8 -*-
from datetime import datetime

from sqlalchemy import Column, DateTime, Index, Integer, PrimaryKeyConstraint, String, Text

from internal.extension.database_extension import db
from internal.lib.id_generator import uuid7
from pkg.sqlalchemy.types import JSONB, UUID


class SpecToGraphTask(db.Model):
    """Durable Spec-to-Graph preview execution and stage checkpoint."""

    __tablename__ = "spec_to_graph_task"
    __table_args__ = (
        PrimaryKeyConstraint("id", name="pk_spec_to_graph_task_id"),
        Index("spec_to_graph_task_account_id_idx", "account_id"),
        Index("spec_to_graph_task_status_idx", "status"),
        Index("spec_to_graph_task_updated_at_idx", "updated_at"),
    )

    id = Column(UUID, nullable=False, default=uuid7)
    account_id = Column(UUID, nullable=False)
    status = Column(String(50), nullable=False, default="queued")
    current_step = Column(String(50), nullable=False, default="requirement")
    request_payload = Column(JSONB, nullable=False, default=dict)
    checkpoint = Column(JSONB, nullable=False, default=dict)
    progress = Column(JSONB, nullable=False, default=dict)
    result = Column(JSONB, nullable=False, default=dict)
    error = Column(Text, nullable=False, default="")
    attempt_count = Column(Integer, nullable=False, default=0)
    started_at = Column(DateTime, nullable=True)
    finished_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, nullable=False, default=datetime.now, onupdate=datetime.now)
    created_at = Column(DateTime, nullable=False, default=datetime.now)

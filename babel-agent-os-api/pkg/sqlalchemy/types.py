#!/usr/bin/env python
# -*- coding: utf-8 -*-
import uuid
from typing import Any

from sqlalchemy.dialects.postgresql import JSONB as PG_JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.types import JSON, TEXT, TypeDecorator


class UUID(TypeDecorator):
    """Backend-compatible UUID type."""

    impl = TEXT
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(PG_UUID(as_uuid=True))
        return dialect.type_descriptor(TEXT())

    def process_bind_param(self, value: Any, dialect):
        if value is None:
            return None
        if not isinstance(value, uuid.UUID):
            value = uuid.UUID(str(value))
        if dialect.name == "postgresql":
            return value
        return str(value)

    def process_result_value(self, value: Any, dialect):
        if value is None or isinstance(value, uuid.UUID):
            return value
        return uuid.UUID(str(value))


class JSONB(TypeDecorator):
    """Backend-compatible JSON type.

    Postgres stores JSONB. SQLite stores JSON through SQLAlchemy's generic JSON
    type so local metadata can create all tables without Postgres extensions.
    """

    impl = JSON
    cache_ok = True
    is_babel_agent_os_json = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(PG_JSONB())
        return dialect.type_descriptor(JSON())


def is_json_type(column_type: Any) -> bool:
    return bool(
        getattr(column_type, "is_babel_agent_os_json", False)
        or isinstance(column_type, JSON)
        or str(column_type).upper() in {"JSON", "JSONB"}
    )

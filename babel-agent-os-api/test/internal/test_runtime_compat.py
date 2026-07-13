#!/usr/bin/env python
# -*- coding: utf-8 -*-
import uuid

from sqlalchemy import Column, MetaData, Table, create_engine, inspect, select
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.schema import CreateTable

from internal.extension.database_extension import db
from internal.lib.id_generator import uuid7
from pkg.sqlalchemy.types import JSONB, UUID


def test_uuid7_is_valid_and_monotonic():
    values = [uuid7() for _ in range(1000)]

    assert all(isinstance(value, uuid.UUID) for value in values)
    assert all(value.version == 7 for value in values)
    assert [str(value) for value in values] == sorted(str(value) for value in values)


def test_sqlite_uuid_and_json_roundtrip():
    engine = create_engine("sqlite:///:memory:")
    metadata = MetaData()
    sample = Table(
        "sample",
        metadata,
        Column("id", UUID, primary_key=True, default=uuid7),
        Column("payload", JSONB, nullable=False, default=dict),
    )
    metadata.create_all(engine)

    row_id = uuid7()
    with engine.begin() as conn:
        conn.execute(sample.insert().values(id=row_id, payload={"items": ["a", "b"]}))
        row = conn.execute(select(sample.c.id, sample.c.payload)).one()

    assert row.id == row_id
    assert isinstance(row.id, uuid.UUID)
    assert row.payload == {"items": ["a", "b"]}


def test_postgres_dialect_uses_native_uuid_and_jsonb():
    metadata = MetaData()
    sample = Table(
        "sample",
        metadata,
        Column("id", UUID, primary_key=True),
        Column("payload", JSONB, nullable=False),
    )

    ddl = str(CreateTable(sample).compile(dialect=postgresql.dialect()))

    assert "id UUID" in ddl
    assert "payload JSONB" in ddl


def test_all_models_create_sqlite_metadata():
    import internal.model  # noqa: F401

    engine = create_engine("sqlite:///:memory:")
    ddl = "\n".join(
        str(CreateTable(table).compile(dialect=sqlite.dialect()))
        for table in db.Model.metadata.sorted_tables
    )

    assert "uuid_generate_v4" not in ddl
    assert "::jsonb" not in ddl
    assert "::character varying" not in ddl

    db.Model.metadata.create_all(engine)

    tables = set(inspect(engine).get_table_names())
    assert {"account", "app", "dataset", "document", "segment"}.issubset(tables)

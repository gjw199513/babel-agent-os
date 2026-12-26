#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Import Postgres data into local SQLite through current SQLAlchemy models.

The importer writes to the current service-oriented table names. It can also
read from older app/assistant table names so local sync still works while a
source database is behind the rename migration.
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import dotenv
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import MetaData, Table, create_engine, inspect, select
from sqlalchemy.engine import Engine
from sqlalchemy.engine.url import make_url

from internal.extension.database_extension import db
import internal.model  # noqa: F401


DEFAULT_LOCAL_DATA_DIR = PROJECT_ROOT / "storage" / "local"

LEGACY_SOURCE_TABLE_ALIASES = {
    "chat_service": "app",
    "chat_service_config": "app_config",
    "chat_service_config_version": "app_config_version",
    "chat_service_dataset_join": "app_dataset_join",
    "structured_service": "assistant",
    "structured_service_execution": "assistant_execution",
    "chat_service_channel_config": "app_channel_config",
}

APP_ID_RENAMED_TABLES = {
    "chat_service_config",
    "chat_service_config_version",
    "chat_service_dataset_join",
    "conversation",
    "message",
    "message_agent_thought",
    "workflow_result",
    "workflow_node_debug_record",
    "workflow_model_comparison",
    "workflow_run_trace",
    "end_user",
    "wechat_config",
    "wechat_end_user",
    "chat_service_channel_config",
}

LEGACY_SOURCE_COLUMN_ALIASES = {
    "chat_service": {
        "app_config_id": "chat_service_config_id",
        "draft_app_config_id": "draft_chat_service_config_id",
    },
    "structured_service_execution": {
        "assistant_id": "structured_service_id",
    },
}

for _table_name in APP_ID_RENAMED_TABLES:
    LEGACY_SOURCE_COLUMN_ALIASES.setdefault(_table_name, {})["app_id"] = "chat_service_id"


def _resolve_path(path: str | Path) -> Path:
    resolved = Path(path).expanduser()
    if not resolved.is_absolute():
        resolved = PROJECT_ROOT / resolved
    return resolved.resolve()


def _sqlite_uri(sqlite_path: Path) -> str:
    return f"sqlite:///{sqlite_path}"


def _safe_uri(uri: str) -> str:
    url = make_url(uri)
    return url.render_as_string(hide_password=True)


def _create_engine(uri: str) -> Engine:
    if uri.startswith("sqlite"):
        return create_engine(uri, connect_args={"check_same_thread": False})
    return create_engine(uri)


def _backup_sqlite(sqlite_path: Path) -> Path | None:
    if not sqlite_path.exists():
        return None
    backup_path = sqlite_path.with_suffix(
        f".{datetime.now().strftime('%Y%m%d-%H%M%S')}.bak"
    )
    shutil.copy2(sqlite_path, backup_path)
    return backup_path


def _copy_table(
    table: Any,
    source_engine: Engine,
    target_engine: Engine,
    batch_size: int,
    source_table: Any | None = None,
    column_aliases: dict[str, str] | None = None,
) -> int:
    copied = 0
    source_table = source_table or table
    target_columns = {column.name for column in table.columns}
    column_aliases = column_aliases or {}
    with source_engine.connect() as source_conn, target_engine.begin() as target_conn:
        result = source_conn.execute(select(source_table)).mappings()
        for partition in result.partitions(batch_size):
            rows = []
            for row in partition:
                mapped_row = {}
                for column_name, value in dict(row).items():
                    target_column_name = column_aliases.get(column_name, column_name)
                    if target_column_name in target_columns:
                        mapped_row[target_column_name] = value
                rows.append(mapped_row)
            if not rows:
                continue
            target_conn.execute(table.insert(), rows)
            copied += len(rows)
    return copied


def _clear_target(target_engine: Engine) -> None:
    with target_engine.begin() as conn:
        for table in reversed(db.Model.metadata.sorted_tables):
            conn.execute(table.delete())


def import_pg_to_sqlite(
    source_uri: str,
    sqlite_path: Path,
    clear_target: bool,
    batch_size: int,
) -> dict[str, int]:
    sqlite_path.parent.mkdir(parents=True, exist_ok=True)
    source_engine = _create_engine(source_uri)
    target_engine = _create_engine(_sqlite_uri(sqlite_path))
    source_metadata = MetaData()

    db.Model.metadata.create_all(target_engine)

    source_tables = set(inspect(source_engine).get_table_names())
    model_tables = db.Model.metadata.sorted_tables
    source_table_names: dict[str, str] = {}
    missing_tables = []
    for table in model_tables:
        if table.name in source_tables:
            source_table_names[table.name] = table.name
            continue

        legacy_table_name = LEGACY_SOURCE_TABLE_ALIASES.get(table.name)
        if legacy_table_name and legacy_table_name in source_tables:
            source_table_names[table.name] = legacy_table_name
            continue

        missing_tables.append(table.name)

    if missing_tables:
        raise RuntimeError(f"Postgres is missing model tables: {', '.join(missing_tables)}")

    backup_path = None
    if clear_target:
        backup_path = _backup_sqlite(sqlite_path)
        _clear_target(target_engine)

    counts: dict[str, int] = {}
    for table in model_tables:
        source_table_name = source_table_names[table.name]
        source_table = table
        column_aliases = {}
        if source_table_name != table.name:
            source_table = Table(source_table_name, source_metadata, autoload_with=source_engine)
            column_aliases = LEGACY_SOURCE_COLUMN_ALIASES.get(table.name, {})
        counts[table.name] = _copy_table(
            table,
            source_engine,
            target_engine,
            batch_size,
            source_table=source_table,
            column_aliases=column_aliases,
        )

    target_counts: dict[str, int] = {}
    with target_engine.connect() as conn:
        for table in model_tables:
            target_counts[table.name] = conn.execute(
                select(db.func.count()).select_from(table)
            ).scalar_one()

    mismatches = [
        table_name
        for table_name, source_count in counts.items()
        if target_counts[table_name] != source_count
    ]
    if mismatches:
        raise RuntimeError(f"Row count mismatch after import: {', '.join(mismatches)}")

    if backup_path:
        print(f"SQLite backup: {backup_path.relative_to(PROJECT_ROOT)}")
    return counts


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Import Postgres model data into local SQLite with service-name table mapping."
    )
    parser.add_argument(
        "--source-uri",
        default=None,
        help="Postgres SQLAlchemy URI. Defaults to SQLALCHEMY_DATABASE_URI from .env.",
    )
    parser.add_argument(
        "--sqlite-path",
        default=None,
        help="Target SQLite file. Defaults to storage/local/sqlite/babel-agent-os.db.",
    )
    parser.add_argument(
        "--append",
        action="store_true",
        help="Append to target tables instead of backing up and clearing SQLite first.",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=500,
        help="Rows inserted per SQLAlchemy API batch.",
    )
    return parser.parse_args()


def main() -> None:
    dotenv.load_dotenv(PROJECT_ROOT / ".env")
    args = parse_args()

    source_uri = args.source_uri or os.getenv("SQLALCHEMY_DATABASE_URI")
    if not source_uri:
        raise RuntimeError("SQLALCHEMY_DATABASE_URI is required.")
    if source_uri.startswith("sqlite"):
        raise RuntimeError("Source URI must be Postgres, not SQLite.")

    local_data_dir = _resolve_path(os.getenv("BABEL_AGENT_OS_LOCAL_DATA_DIR", DEFAULT_LOCAL_DATA_DIR))
    sqlite_path = _resolve_path(args.sqlite_path) if args.sqlite_path else (
        local_data_dir / "sqlite" / "babel-agent-os.db"
    )

    print(f"Source: {_safe_uri(source_uri)}")
    print(f"Target: {sqlite_path.relative_to(PROJECT_ROOT)}")
    print(f"Mode: {'append' if args.append else 'backup-and-replace'}")

    counts = import_pg_to_sqlite(
        source_uri=source_uri,
        sqlite_path=sqlite_path,
        clear_target=not args.append,
        batch_size=args.batch_size,
    )

    total = sum(counts.values())
    print(f"Imported {total} rows across {len(counts)} model tables.")
    for table_name, count in counts.items():
        print(f"{table_name}: {count}")


if __name__ == "__main__":
    main()

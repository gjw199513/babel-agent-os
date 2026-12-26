#!/usr/bin/env python
"""Copy legacy app/assistant SQLite data into the renamed service tables.

This script is intentionally idempotent. It is for local databases that already
auto-created the new tables before Alembic could rename the old ones.
"""
from __future__ import annotations

import argparse
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path


TABLE_ALIASES: dict[str, str] = {
    "app": "chat_service",
    "app_config": "chat_service_config",
    "app_config_version": "chat_service_config_version",
    "app_dataset_join": "chat_service_dataset_join",
    "assistant": "structured_service",
    "assistant_execution": "structured_service_execution",
    "app_channel_config": "chat_service_channel_config",
}

COLUMN_ALIASES: dict[str, dict[str, str]] = {
    "chat_service": {
        "app_config_id": "chat_service_config_id",
        "draft_app_config_id": "draft_chat_service_config_id",
    },
    "structured_service_execution": {
        "assistant_id": "structured_service_id",
    },
}

APP_ID_RENAMED_TABLES = [
    "chat_service_config",
    "chat_service_config_version",
    "chat_service_dataset_join",
    "chat_service_channel_config",
]

RELATED_APP_ID_TABLES = [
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
]


def _quote(identifier: str) -> str:
    return '"' + identifier.replace('"', '""') + '"'


def _table_exists(conn: sqlite3.Connection, table_name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (table_name,),
    ).fetchone()
    return row is not None


def _columns(conn: sqlite3.Connection, table_name: str) -> list[str]:
    return [row[1] for row in conn.execute(f"PRAGMA table_info({_quote(table_name)})")]


def _index_exists(conn: sqlite3.Connection, index_name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='index' AND name=?",
        (index_name,),
    ).fetchone()
    return row is not None


def _drop_index_if_exists(conn: sqlite3.Connection, index_name: str) -> bool:
    if not _index_exists(conn, index_name):
        return False
    conn.execute(f"DROP INDEX {_quote(index_name)}")
    return True


def _create_index_if_needed(
    conn: sqlite3.Connection,
    table_name: str,
    index_name: str,
    columns: list[str],
) -> bool:
    if not _table_exists(conn, table_name) or _index_exists(conn, index_name):
        return False
    cols = set(_columns(conn, table_name))
    if not all(column in cols for column in columns):
        return False
    conn.execute(
        f"CREATE INDEX {_quote(index_name)} ON {_quote(table_name)} "
        f"({', '.join(_quote(column) for column in columns)})"
    )
    return True


def _rename_column_if_needed(conn: sqlite3.Connection, table_name: str, old_name: str, new_name: str) -> bool:
    if not _table_exists(conn, table_name):
        return False
    cols = set(_columns(conn, table_name))
    if old_name not in cols or new_name in cols:
        return False
    conn.execute(
        f"ALTER TABLE {_quote(table_name)} RENAME COLUMN {_quote(old_name)} TO {_quote(new_name)}"
    )
    return True


def _copy_table(conn: sqlite3.Connection, source_table: str, target_table: str) -> int:
    if not _table_exists(conn, source_table) or not _table_exists(conn, target_table):
        return 0

    source_cols = set(_columns(conn, source_table))
    target_cols = _columns(conn, target_table)
    aliases = COLUMN_ALIASES.get(target_table, {}).copy()
    if target_table in APP_ID_RENAMED_TABLES:
        aliases["app_id"] = "chat_service_id"

    insert_cols: list[str] = []
    select_exprs: list[str] = []
    for target_col in target_cols:
        source_col = next((old for old, new in aliases.items() if new == target_col), target_col)
        if source_col in source_cols:
            insert_cols.append(target_col)
            select_exprs.append(_quote(source_col))

    if not insert_cols:
        return 0

    before = conn.execute(f"SELECT COUNT(*) FROM {_quote(target_table)}").fetchone()[0]
    conn.execute(
        f"""
        INSERT OR IGNORE INTO {_quote(target_table)} ({", ".join(_quote(col) for col in insert_cols)})
        SELECT {", ".join(select_exprs)}
        FROM {_quote(source_table)}
        """
    )
    after = conn.execute(f"SELECT COUNT(*) FROM {_quote(target_table)}").fetchone()[0]
    return int(after - before)


def migrate(db_path: Path, *, backup: bool = True) -> None:
    if not db_path.exists():
        raise FileNotFoundError(f"SQLite database not found: {db_path}")

    if backup:
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup_path = db_path.with_suffix(f".{timestamp}.bak")
        shutil.copy2(db_path, backup_path)
        print(f"backup: {backup_path}")

    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute("PRAGMA foreign_keys=OFF")
        conn.execute("BEGIN")

        for source_table, target_table in TABLE_ALIASES.items():
            inserted = _copy_table(conn, source_table, target_table)
            print(f"copy {source_table} -> {target_table}: +{inserted}")

        for table_name in RELATED_APP_ID_TABLES:
            if _rename_column_if_needed(conn, table_name, "app_id", "chat_service_id"):
                print(f"rename {table_name}.app_id -> chat_service_id")

        if _table_exists(conn, "structured_service_execution"):
            _rename_column_if_needed(
                conn,
                "structured_service_execution",
                "assistant_id",
                "structured_service_id",
            )

        if _rename_column_if_needed(conn, "dataset_query", "source_app_id", "source_chat_service_id"):
            print("rename dataset_query.source_app_id -> source_chat_service_id")
        if _drop_index_if_exists(conn, "dataset_source_app_id_idx"):
            print("drop index dataset_source_app_id_idx")
        if _create_index_if_needed(
            conn,
            "dataset_query",
            "dataset_source_chat_service_id_idx",
            ["source_chat_service_id"],
        ):
            print("create index dataset_source_chat_service_id_idx")

        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--db",
        default=str(Path(__file__).resolve().parents[1] / "storage/local/sqlite/babel-agent-os.db"),
        help="Path to the local SQLite database.",
    )
    parser.add_argument("--no-backup", action="store_true", help="Do not create a .bak copy before migrating.")
    args = parser.parse_args()
    migrate(Path(args.db).resolve(), backup=not args.no_backup)


if __name__ == "__main__":
    main()

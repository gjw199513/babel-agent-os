from flask import Flask
from sqlalchemy import Boolean, Column, MetaData, String, Table, inspect, text
from typing import cast

from internal.server.http import Http, sync_local_sqlite_schema
from pkg.sqlalchemy import SQLAlchemy


def test_local_sqlite_upgrades_legacy_dataset_embedding_columns(tmp_path):
    app = Flask(__name__)
    app.config.update(
        SQLALCHEMY_DATABASE_URI=f"sqlite:///{tmp_path / 'legacy.db'}",
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        BABEL_AGENT_OS_DATABASE_PROVIDER="sqlite",
        BABEL_AGENT_OS_LOCAL_DATA_DIR=str(tmp_path / "storage"),
        BABEL_AGENT_OS_SQLITE_PATH=str(tmp_path / "legacy.db"),
    )
    db = SQLAlchemy()
    db.init_app(app)

    with app.app_context():
        db.session.execute(
            text(
                "CREATE TABLE dataset ("
                "id VARCHAR(36) PRIMARY KEY, account_id VARCHAR(36) NOT NULL, "
                "name VARCHAR(255) NOT NULL DEFAULT '', icon VARCHAR(255) NOT NULL DEFAULT '', "
                "description TEXT NOT NULL DEFAULT '', updated_at DATETIME NOT NULL, "
                "created_at DATETIME NOT NULL)"
            )
        )
        db.session.commit()

    Http._init_local_database(cast(Http, app), db)

    with app.app_context():
        columns = {column["name"] for column in inspect(db.engine).get_columns("dataset")}
        assert {"embedding_fingerprint", "embedding_reindex_required", "index_manifest"} <= columns


def test_local_sqlite_sync_adds_new_model_columns_and_indexes(tmp_path):
    app = Flask(__name__)
    app.config.update(
        SQLALCHEMY_DATABASE_URI=f"sqlite:///{tmp_path / 'schema-sync.db'}",
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
    )
    db = SQLAlchemy()
    db.init_app(app)
    metadata = MetaData()
    Table(
        "workspace_item",
        metadata,
        Column("id", String(36), primary_key=True),
        Column("title", String(255), nullable=False, default=""),
        Column("enabled", Boolean, nullable=False, default=False, index=True),
    )

    with app.app_context():
        db.session.execute(text("CREATE TABLE workspace_item (id VARCHAR(36) PRIMARY KEY)"))
        db.session.commit()
        changed = sync_local_sqlite_schema(db, metadata)
        columns = {column["name"] for column in inspect(db.engine).get_columns("workspace_item")}
        indexes = {index["name"] for index in inspect(db.engine).get_indexes("workspace_item")}

    assert changed == ["workspace_item.title", "workspace_item.enabled"]
    assert {"title", "enabled"} <= columns
    assert "ix_workspace_item_enabled" in indexes

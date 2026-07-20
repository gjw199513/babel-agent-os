#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/6/18 下午6:37
@Author  : Open Source Contributors
@File    : http.py
"""

import logging
import os
from pathlib import Path

from flask import Flask, send_from_directory
from flask_cors import CORS
from flask_login import LoginManager
from flask_migrate import Migrate
from flask_weaviate import FlaskWeaviate
from sqlalchemy import inspect, text

from config import Config
from internal.cli import register_cli
from internal.exception import CustomException
from internal.extension import (
    agent_checkpointer_extension,
    agent_event_extension,
    logging_extension,
    redis_extension,
    celery_extension,
)
from internal.middleware import Middleware
from internal.router import Router
from internal.runtime import DatabaseProvider, StorageProvider, VectorProvider
from pkg.response import Response, json, HttpCode
from pkg.sqlalchemy import SQLAlchemy


class Http(Flask):
    """Http服务引擎"""

    def __init__(
        self,
        *args,
        conf: Config,
        db: SQLAlchemy,
        weaviate: FlaskWeaviate,
        migrate: Migrate,
        login_manager: LoginManager,
        # 中间件
        middleware: Middleware,
        router: Router,
        **kwargs,
    ):  # 1.调用父类构造函数初始化
        super().__init__(*args, **kwargs)

        # 2.初始化对话式服务配置
        self.config.from_object(conf)

        # 3.注册绑定异常错误处理
        self.register_error_handler(Exception, self._register_error_handler)

        # 4.初始化flask扩展
        db.init_app(self)
        if (
            self.config.get("BABEL_AGENT_OS_VECTOR_PROVIDER")
            == VectorProvider.WEAVIATE.value
        ):
            weaviate.init_app(self)
        migrate.init_app(self, db, directory="internal/migration")
        redis_extension.init_app(self)
        agent_checkpointer_extension.init_app(self)
        agent_event_extension.init_app(self)
        celery_extension.init_app(self)
        logging_extension.init_app(self)
        login_manager.init_app(self)

        self._init_local_database(db)
        self._register_local_storage_route()

        # 5.解决前后端跨域问题
        CORS(
            self,
            resources={
                r"/*": {
                    "origins": self.config.get("BABEL_AGENT_OS_CORS_ORIGINS"),
                    "supports_credentials": True,
                    "methods": ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
                    "allow_headers": "*",
                    "expose_headers": ["Content-Disposition"],
                    "vary_header": True,
                }
            },
        )

        # 6.注册应用中间件
        login_manager.request_loader(middleware.request_loader)

        # 7.注册应用路由
        router.register_router(self)

        # 8.注册内部CLI命令
        register_cli(self)

    def _init_local_database(self, db: SQLAlchemy) -> None:
        if (
            self.config.get("BABEL_AGENT_OS_DATABASE_PROVIDER")
            != DatabaseProvider.SQLITE.value
        ):
            return

        Path(self.config["BABEL_AGENT_OS_LOCAL_DATA_DIR"]).mkdir(
            parents=True, exist_ok=True
        )
        sqlite_path = self.config.get("BABEL_AGENT_OS_SQLITE_PATH")
        if sqlite_path:
            Path(sqlite_path).parent.mkdir(parents=True, exist_ok=True)

        with self.app_context():
            import internal.model  # noqa: F401

            db.create_all()
            # 分类可以同时承载 API 工具和 MCP 工具；旧本地库需要补齐关联行的实际类型。
            if "workbench_category_asset" in inspect(db.engine).get_table_names():
                category_asset_columns = {
                    column["name"]
                    for column in inspect(db.engine).get_columns("workbench_category_asset")
                }
                if "asset_type" not in category_asset_columns:
                    db.session.execute(
                        text("ALTER TABLE workbench_category_asset ADD COLUMN asset_type VARCHAR(64)")
                    )
                    db.session.execute(text(
                        "UPDATE workbench_category_asset "
                        "SET asset_type = (SELECT asset_type FROM workbench_category "
                        "WHERE workbench_category.id = workbench_category_asset.category_id)"
                    ))
                    db.session.commit()
            # Local SQLite databases are intentionally initialized without Alembic.
            # Keep an existing developer database usable when a new Skill version
            # column is introduced between local runs.
            if "skill_version" in inspect(db.engine).get_table_names():
                columns = {
                    column["name"]
                    for column in inspect(db.engine).get_columns("skill_version")
                }
                if "parent_version_id" not in columns:
                    db.session.execute(
                        text(
                            "ALTER TABLE skill_version ADD COLUMN parent_version_id VARCHAR(36)"
                        )
                    )
                    db.session.commit()
            if "skill" in inspect(db.engine).get_table_names():
                skill_columns = {
                    column["name"] for column in inspect(db.engine).get_columns("skill")
                }
                additions = {
                    "storage_prefix": "VARCHAR(512)",
                    "draft_manifest": "JSON",
                    "working_tree_status": "VARCHAR(32)",
                    "working_tree_skill_md_hash": "VARCHAR(128)",
                    "working_tree_package_hash": "VARCHAR(128)",
                }
                for column, sql_type in additions.items():
                    if column not in skill_columns:
                        db.session.execute(
                            text(f"ALTER TABLE skill ADD COLUMN {column} {sql_type}")
                        )
                if any(column not in skill_columns for column in additions):
                    db.session.execute(
                        text(
                            "UPDATE skill SET storage_prefix = COALESCE(storage_prefix, ''), "
                            "draft_manifest = COALESCE(draft_manifest, '[]'), "
                            "working_tree_status = COALESCE(working_tree_status, 'synced'), "
                            "working_tree_skill_md_hash = COALESCE(working_tree_skill_md_hash, ''), "
                            "working_tree_package_hash = COALESCE(working_tree_package_hash, '')"
                        )
                    )
                    db.session.commit()
            # 兼容已有本地 SQLite：Skill 引用策略列随模型升级时补齐。
            for table, additions in {
                "chat_service_config": {
                    "skill_reference_mode": "VARCHAR(16)",
                    "skill_references": "JSON",
                },
                "chat_service_config_version": {
                    "skill_reference_mode": "VARCHAR(16)",
                    "skill_references": "JSON",
                },
                }.items():
                if table not in inspect(db.engine).get_table_names():
                    continue
                columns = {column["name"] for column in inspect(db.engine).get_columns(table)}
                for column, sql_type in additions.items():
                    if column in columns:
                        continue
                    db.session.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {sql_type}"))
                    default = "'auto'" if column == "skill_reference_mode" else "'[]'"
                    db.session.execute(text(f"UPDATE {table} SET {column} = {default}"))
                db.session.commit()
            # Agent 工作区发布指纹和 Memory 控制面元数据。
            for table, additions in {
                "chat_service_config": {"agents_hash": "VARCHAR(128)"},
                "chat_service_config_version": {"agents_hash": "VARCHAR(128)"},
            }.items():
                if table not in inspect(db.engine).get_table_names():
                    continue
                columns = {column["name"] for column in inspect(db.engine).get_columns(table)}
                for column, sql_type in additions.items():
                    if column not in columns:
                        db.session.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {sql_type}"))
                        db.session.execute(text(f"UPDATE {table} SET {column} = ''"))
                db.session.commit()

    def _register_local_storage_route(self) -> None:
        if (
            self.config.get("BABEL_AGENT_OS_STORAGE_PROVIDER")
            != StorageProvider.LOCAL.value
        ):
            return

        local_files_dir = self.config["BABEL_AGENT_OS_LOCAL_FILES_DIR"]
        Path(local_files_dir).mkdir(parents=True, exist_ok=True)

        def static_local_file(key: str):
            return send_from_directory(local_files_dir, key)

        self.add_url_rule(
            "/upload-files/local/<path:key>",
            endpoint="static_local_file",
            view_func=static_local_file,
        )

    def _register_error_handler(self, error: Exception):
        # 1.异常信息是不是我们的自定义异常，如果是可以提取message和code等信息
        if isinstance(error, CustomException):
            return json(
                Response(
                    code=error.code,
                    message=error.message,
                    data=error.data if error.data is not None else {},
                )
            )

        # 2.日志记录非预期异常信息
        logging.error("An error occurred: %(error)s", {"error": error}, exc_info=True)

        # 3.如果不是我们的自定义异常，则有可能是程序、数据库抛出的异常，也可以提取信息，设置为FAIL状态码
        if self.debug or os.getenv("FLASK_ENV") == "development":
            raise error
        else:
            return json(
                Response(
                    code=HttpCode.FAIL,
                    message=str(error),
                    data={},
                )
            )

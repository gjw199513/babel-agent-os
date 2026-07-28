#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/6/18 下午8:55
@Author  : Open Source Contributors
@File    : config.py
"""
import os
from enum import StrEnum
from pathlib import Path
from typing import Any

from internal.runtime import (
    AgentEventProvider,
    AgentCheckpointerProvider,
    DatabaseProvider,
    RedisProvider,
    RuntimeProfile,
    StorageProvider,
    TaskProvider,
    VectorProvider,
)

from .default_config import DEFAULT_CONFIG


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _get_env(key: str) -> Any:
    """从环境变量中获取配置项，如果找不到则返回默认值"""
    return os.getenv(key, DEFAULT_CONFIG.get(key))


def _get_bool_env(key: str) -> bool:
    """从环境变量中获取布尔值型的配置项，如果找不到则返回默认值"""
    value: str = _get_env(key)
    return value.lower() == "true" if value is not None else False


def _get_list_env(key: str, default: list[str]) -> list[str]:
    value = os.getenv(key)
    if value is None:
        return default
    return [item.strip() for item in value.split(",") if item.strip()]


def _normalize_enum_value(value: Any, enum_cls: type[StrEnum], default: str) -> str:
    value = str(value or default).lower()
    allowed_values = {item.value for item in enum_cls.__members__.values()}
    if value not in allowed_values:
        return default
    return value


def _normalize_profile(value: Any) -> str:
    profile = str(value or RuntimeProfile.ENTERPRISE.value).strip().lower()
    return profile or RuntimeProfile.ENTERPRISE.value


def _profile_env_prefix(profile: str) -> str:
    return "".join(char.upper() if char.isalnum() else "_" for char in profile)


def _profile_provider_env(profile: str, provider_name: str) -> str:
    return f"BABEL_AGENT_OS_{_profile_env_prefix(profile)}_{provider_name.upper()}_PROVIDER"


def _get_profile_provider(profile: str, provider_name: str, enum_cls: type[StrEnum], default: str) -> str:
    profile_key = _profile_provider_env(profile, provider_name)
    legacy_key = f"BABEL_AGENT_OS_{provider_name.upper()}_PROVIDER"
    value = os.getenv(profile_key)
    if value is None:
        value = os.getenv(legacy_key)
    if value is None:
        value = DEFAULT_CONFIG.get(profile_key) or DEFAULT_CONFIG.get(legacy_key) or default
    return _normalize_enum_value(value, enum_cls, default)


def _resolve_project_path(path: str) -> Path:
    local_path = Path(path).expanduser()
    if not local_path.is_absolute():
        local_path = PROJECT_ROOT / local_path
    return local_path.resolve()


class Config:
    def __init__(self):
        self.BABEL_AGENT_OS_PROFILE = _normalize_profile(_get_env("BABEL_AGENT_OS_PROFILE"))
        self.BABEL_AGENT_OS_LOCAL_DATA_DIR = str(_resolve_project_path(_get_env("BABEL_AGENT_OS_LOCAL_DATA_DIR")))
        self.BABEL_AGENT_OS_CORS_ORIGINS = _get_list_env("BABEL_AGENT_OS_CORS_ORIGINS", [
            "http://localhost:52300",
            "http://127.0.0.1:52300",
            "http://localhost:4173",
            "http://127.0.0.1:4173",
        ])
        self.BABEL_AGENT_OS_DATABASE_PROVIDER = _get_profile_provider(
            self.BABEL_AGENT_OS_PROFILE,
            "database",
            DatabaseProvider,
            DatabaseProvider.POSTGRES.value,
        )
        self.BABEL_AGENT_OS_VECTOR_PROVIDER = _get_profile_provider(
            self.BABEL_AGENT_OS_PROFILE,
            "vector",
            VectorProvider,
            VectorProvider.WEAVIATE.value,
        )
        self.BABEL_AGENT_OS_STORAGE_PROVIDER = _get_profile_provider(
            self.BABEL_AGENT_OS_PROFILE,
            "storage",
            StorageProvider,
            StorageProvider.MINIO.value,
        )
        self.BABEL_AGENT_OS_TASK_PROVIDER = _get_profile_provider(
            self.BABEL_AGENT_OS_PROFILE,
            "task",
            TaskProvider,
            TaskProvider.CELERY.value,
        )
        self.BABEL_AGENT_OS_REDIS_PROVIDER = _get_profile_provider(
            self.BABEL_AGENT_OS_PROFILE,
            "redis",
            RedisProvider,
            RedisProvider.REDIS.value,
        )
        self.BABEL_AGENT_OS_AGENT_EVENT_PROVIDER = _get_profile_provider(
            self.BABEL_AGENT_OS_PROFILE,
            "agent_event",
            AgentEventProvider,
            AgentEventProvider.LOCAL.value,
        )
        self.BABEL_AGENT_OS_AGENT_CHECKPOINTER_PROVIDER = _get_profile_provider(
            self.BABEL_AGENT_OS_PROFILE,
            "agent_checkpointer",
            AgentCheckpointerProvider,
            AgentCheckpointerProvider.SQLITE.value,
        )
        qdrant_path = os.getenv("BABEL_AGENT_OS_QDRANT_PATH") or str(Path(self.BABEL_AGENT_OS_LOCAL_DATA_DIR) / "qdrant")
        local_files_dir = os.getenv("BABEL_AGENT_OS_LOCAL_FILES_DIR") or str(Path(self.BABEL_AGENT_OS_LOCAL_DATA_DIR) / "files")
        local_embedding_cache_dir = (
            os.getenv("BABEL_AGENT_OS_LOCAL_EMBEDDING_CACHE_DIR")
            or str(Path(self.BABEL_AGENT_OS_LOCAL_DATA_DIR) / "embedding_cache")
        )
        local_account_file = (
            os.getenv("BABEL_AGENT_OS_LOCAL_ACCOUNT_FILE")
            or str(Path(self.BABEL_AGENT_OS_LOCAL_DATA_DIR) / "local-account.json")
        )
        self.BABEL_AGENT_OS_LOCAL_ACCOUNT_ID = _get_env("BABEL_AGENT_OS_LOCAL_ACCOUNT_ID") or ""
        self.BABEL_AGENT_OS_LOCAL_ACCOUNT_FILE = str(_resolve_project_path(local_account_file))
        self.BABEL_AGENT_OS_QDRANT_PATH = str(_resolve_project_path(qdrant_path))
        self.BABEL_AGENT_OS_LOCAL_FILES_DIR = str(_resolve_project_path(local_files_dir))
        package_root = os.getenv("BABEL_AGENT_OS_PACKAGE_ROOT") or str(Path(self.BABEL_AGENT_OS_LOCAL_DATA_DIR) / "packages")
        self.BABEL_AGENT_OS_PACKAGE_ROOT = str(_resolve_project_path(package_root))
        runtime_root = os.getenv("BABEL_AGENT_OS_RUNTIME_ROOT") or str(Path(self.BABEL_AGENT_OS_LOCAL_DATA_DIR) / "runtime")
        self.BABEL_AGENT_OS_RUNTIME_ROOT = str(_resolve_project_path(runtime_root))
        self.BABEL_AGENT_OS_ENTITLEMENT_API_URL = os.getenv("BABEL_AGENT_OS_ENTITLEMENT_API_URL") or ""
        self.BABEL_AGENT_OS_ENTITLEMENT_CHALLENGE_API_URL = os.getenv("BABEL_AGENT_OS_ENTITLEMENT_CHALLENGE_API_URL") or ""
        self.BABEL_AGENT_OS_OFFICIAL_SIGNING_PUBLIC_KEYS = os.getenv("BABEL_AGENT_OS_OFFICIAL_SIGNING_PUBLIC_KEYS") or ""
        self.BABEL_AGENT_OS_OFFICIAL_SIGNING_PUBLIC_KEY = os.getenv("BABEL_AGENT_OS_OFFICIAL_SIGNING_PUBLIC_KEY") or ""
        self.BABEL_AGENT_OS_OFFICIAL_SIGNING_KEY_ID = os.getenv("BABEL_AGENT_OS_OFFICIAL_SIGNING_KEY_ID") or "primary"
        self.BABEL_AGENT_OS_LOCAL_EMBEDDING_CACHE_DIR = str(_resolve_project_path(local_embedding_cache_dir))
        # 关闭wtf的csrf保护
        self.WTF_CSRF_ENABLED = _get_bool_env("WTF_CSRF_ENABLED")

        # 配置数据库配置
        if self.BABEL_AGENT_OS_DATABASE_PROVIDER == DatabaseProvider.SQLITE.value:
            sqlite_database_uri = (
                os.getenv("BABEL_AGENT_OS_SQLITE_DATABASE_URI")
                or os.getenv("BABEL_AGENT_OS_LOCAL_DATABASE_URI")
            )
            if sqlite_database_uri:
                self.BABEL_AGENT_OS_SQLITE_PATH = ""
                self.SQLALCHEMY_DATABASE_URI = sqlite_database_uri
            else:
                sqlite_path = Path(self.BABEL_AGENT_OS_LOCAL_DATA_DIR) / "sqlite" / "babel-agent-os.db"
                self.BABEL_AGENT_OS_SQLITE_PATH = str(sqlite_path)
                self.SQLALCHEMY_DATABASE_URI = f"sqlite:///{sqlite_path}"
        else:
            self.BABEL_AGENT_OS_SQLITE_PATH = ""
            self.SQLALCHEMY_DATABASE_URI = (
                os.getenv("BABEL_AGENT_OS_POSTGRES_DATABASE_URI")
                or _get_env("SQLALCHEMY_DATABASE_URI")
            )

        if str(self.SQLALCHEMY_DATABASE_URI).startswith("sqlite"):
            self.SQLALCHEMY_ENGINE_OPTIONS = {
                "connect_args": {"check_same_thread": False},
            }
        else:
            self.SQLALCHEMY_ENGINE_OPTIONS = {
                "pool_size": int(_get_env("SQLALCHEMY_POOL_SIZE")),
                "pool_recycle": int(_get_env("SQLALCHEMY_POOL_RECYCLE")),
            }
        self.SQLALCHEMY_ECHO = _get_bool_env("SQLALCHEMY_ECHO")

        # Weaviate向量数据库配置
        self.WEAVIATE_HTTP_HOST = _get_env("WEAVIATE_HTTP_HOST")
        self.WEAVIATE_HTTP_PORT = _get_env("WEAVIATE_HTTP_PORT")
        self.WEAVIATE_GRPC_HOST = _get_env("WEAVIATE_GRPC_HOST")
        self.WEAVIATE_GRPC_PORT = _get_env("WEAVIATE_GRPC_PORT")
        weaviate_api_key = _get_env("WEAVIATE_API_KEY")
        if (weaviate_api_key is not None and weaviate_api_key != ""):
            self.WEAVIATE_API_KEY = weaviate_api_key

        # Redis配置
        self.REDIS_HOST = _get_env("REDIS_HOST")
        self.REDIS_PORT = _get_env("REDIS_PORT")
        self.REDIS_USERNAME = _get_env("REDIS_USERNAME")
        self.REDIS_PASSWORD = _get_env("REDIS_PASSWORD")
        self.REDIS_DB = _get_env("REDIS_DB")
        self.REDIS_USE_SSL = _get_bool_env("REDIS_USE_SSL")

        self.BABEL_AGENT_OS_AGENT_CHECKPOINTER_SQLITE_PATH = str(
            _resolve_project_path(
                os.getenv("BABEL_AGENT_OS_AGENT_CHECKPOINTER_SQLITE_PATH")
                or self.BABEL_AGENT_OS_SQLITE_PATH
                or str(Path(self.BABEL_AGENT_OS_LOCAL_DATA_DIR) / "sqlite" / "agent-checkpoints.db")
            )
        )
        self.BABEL_AGENT_OS_AGENT_CHECKPOINTER_POSTGRES_URI = (
            os.getenv("BABEL_AGENT_OS_AGENT_CHECKPOINTER_POSTGRES_URI")
            or self.SQLALCHEMY_DATABASE_URI
        )
        self.BABEL_AGENT_OS_AGENT_CHECKPOINTER_REDIS_URL = (
            os.getenv("BABEL_AGENT_OS_AGENT_CHECKPOINTER_REDIS_URL")
            or (
                f"redis://{self.REDIS_USERNAME}:{self.REDIS_PASSWORD}@"
                f"{self.REDIS_HOST}:{self.REDIS_PORT}/{int(self.REDIS_DB)}"
            )
        )

        # Celery配置
        self.CELERY = {
            "broker_url": f"redis://{self.REDIS_USERNAME}:{self.REDIS_PASSWORD}@{self.REDIS_HOST}:{self.REDIS_PORT}/{int(_get_env('CELERY_BROKER_DB'))}",
            "result_backend": f"redis://{self.REDIS_USERNAME}:{self.REDIS_PASSWORD}@{self.REDIS_HOST}:{self.REDIS_PORT}/{int(_get_env('CELERY_RESULT_BACKEND_DB'))}",
            "task_ignore_result": _get_bool_env("CELERY_TASK_IGNORE_RESULT"),
            "result_expires": int(_get_env("CELERY_RESULT_EXPIRES")),
            "broker_connection_retry_on_startup": _get_bool_env("CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP"),
        }

        # 辅助Agent应用id标识
        self.ASSISTANT_AGENT_ID = _get_env("ASSISTANT_AGENT_ID")

#!/usr/bin/env python
# -*- coding: utf-8 -*-
from config import Config
from internal.service.storage import LocalStorageService, get_runtime_storage_service


PROFILE_KEYS = [
    "BABEL_AGENT_OS_PROFILE",
    "BABEL_AGENT_OS_LOCAL_DATA_DIR",
    "BABEL_AGENT_OS_DATABASE_PROVIDER",
    "BABEL_AGENT_OS_STORAGE_PROVIDER",
    "BABEL_AGENT_OS_VECTOR_PROVIDER",
    "BABEL_AGENT_OS_TASK_PROVIDER",
    "BABEL_AGENT_OS_REDIS_PROVIDER",
    "BABEL_AGENT_OS_AGENT_EVENT_PROVIDER",
    "BABEL_AGENT_OS_LOCAL_DATABASE_PROVIDER",
    "BABEL_AGENT_OS_LOCAL_STORAGE_PROVIDER",
    "BABEL_AGENT_OS_LOCAL_VECTOR_PROVIDER",
    "BABEL_AGENT_OS_LOCAL_TASK_PROVIDER",
    "BABEL_AGENT_OS_LOCAL_REDIS_PROVIDER",
    "BABEL_AGENT_OS_LOCAL_AGENT_EVENT_PROVIDER",
    "BABEL_AGENT_OS_ENTERPRISE_DATABASE_PROVIDER",
    "BABEL_AGENT_OS_ENTERPRISE_STORAGE_PROVIDER",
    "BABEL_AGENT_OS_ENTERPRISE_VECTOR_PROVIDER",
    "BABEL_AGENT_OS_ENTERPRISE_TASK_PROVIDER",
    "BABEL_AGENT_OS_ENTERPRISE_REDIS_PROVIDER",
    "BABEL_AGENT_OS_ENTERPRISE_AGENT_EVENT_PROVIDER",
    "BABEL_AGENT_OS_DEV_DATABASE_PROVIDER",
    "BABEL_AGENT_OS_DEV_STORAGE_PROVIDER",
    "BABEL_AGENT_OS_DEV_VECTOR_PROVIDER",
    "BABEL_AGENT_OS_DEV_TASK_PROVIDER",
    "BABEL_AGENT_OS_DEV_REDIS_PROVIDER",
    "BABEL_AGENT_OS_DEV_AGENT_EVENT_PROVIDER",
    "BABEL_AGENT_OS_SQLITE_DATABASE_URI",
    "BABEL_AGENT_OS_POSTGRES_DATABASE_URI",
    "BABEL_AGENT_OS_LOCAL_DATABASE_URI",
    "BABEL_AGENT_OS_LOCAL_EMBEDDING_CACHE_DIR",
]


def _clear_profile_env(monkeypatch):
    for key in PROFILE_KEYS:
        monkeypatch.delenv(key, raising=False)


def test_local_profile_uses_profile_mapping_defaults(monkeypatch, tmp_path):
    _clear_profile_env(monkeypatch)
    monkeypatch.setenv("BABEL_AGENT_OS_PROFILE", "local")
    monkeypatch.setenv("BABEL_AGENT_OS_LOCAL_DATA_DIR", str(tmp_path))

    config = Config()

    assert config.BABEL_AGENT_OS_DATABASE_PROVIDER == "sqlite"
    assert config.BABEL_AGENT_OS_STORAGE_PROVIDER == "local"
    assert config.BABEL_AGENT_OS_VECTOR_PROVIDER == "qdrant"
    assert config.BABEL_AGENT_OS_TASK_PROVIDER == "local"
    assert config.BABEL_AGENT_OS_REDIS_PROVIDER == "local"
    assert config.BABEL_AGENT_OS_AGENT_EVENT_PROVIDER == "local"
    assert config.SQLALCHEMY_DATABASE_URI.startswith("sqlite:///")
    assert config.BABEL_AGENT_OS_LOCAL_EMBEDDING_CACHE_DIR == str(tmp_path / "embedding_cache")


def test_custom_profile_can_be_defined_by_mapping(monkeypatch, tmp_path):
    _clear_profile_env(monkeypatch)
    monkeypatch.setenv("BABEL_AGENT_OS_PROFILE", "dev")
    monkeypatch.setenv("BABEL_AGENT_OS_LOCAL_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BABEL_AGENT_OS_DEV_DATABASE_PROVIDER", "postgres")
    monkeypatch.setenv("BABEL_AGENT_OS_DEV_STORAGE_PROVIDER", "local")
    monkeypatch.setenv("BABEL_AGENT_OS_DEV_VECTOR_PROVIDER", "qdrant")
    monkeypatch.setenv("BABEL_AGENT_OS_DEV_TASK_PROVIDER", "local")
    monkeypatch.setenv("BABEL_AGENT_OS_DEV_REDIS_PROVIDER", "redis")
    monkeypatch.setenv("BABEL_AGENT_OS_DEV_AGENT_EVENT_PROVIDER", "local")
    monkeypatch.setenv("BABEL_AGENT_OS_POSTGRES_DATABASE_URI", "postgresql://dev:dev@localhost:5432/dev")

    config = Config()

    assert config.BABEL_AGENT_OS_PROFILE == "dev"
    assert config.BABEL_AGENT_OS_DATABASE_PROVIDER == "postgres"
    assert config.BABEL_AGENT_OS_STORAGE_PROVIDER == "local"
    assert config.BABEL_AGENT_OS_VECTOR_PROVIDER == "qdrant"
    assert config.BABEL_AGENT_OS_TASK_PROVIDER == "local"
    assert config.BABEL_AGENT_OS_AGENT_EVENT_PROVIDER == "local"
    assert config.SQLALCHEMY_DATABASE_URI == "postgresql://dev:dev@localhost:5432/dev"


def test_legacy_global_provider_override_still_works(monkeypatch, tmp_path):
    _clear_profile_env(monkeypatch)
    monkeypatch.setenv("BABEL_AGENT_OS_PROFILE", "enterprise")
    monkeypatch.setenv("BABEL_AGENT_OS_LOCAL_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BABEL_AGENT_OS_STORAGE_PROVIDER", "cos")
    monkeypatch.setenv("BABEL_AGENT_OS_VECTOR_PROVIDER", "qdrant")
    monkeypatch.setenv("BABEL_AGENT_OS_TASK_PROVIDER", "local")
    monkeypatch.setenv("BABEL_AGENT_OS_AGENT_EVENT_PROVIDER", "local")

    config = Config()

    assert config.BABEL_AGENT_OS_STORAGE_PROVIDER == "cos"
    assert config.BABEL_AGENT_OS_VECTOR_PROVIDER == "qdrant"
    assert config.BABEL_AGENT_OS_TASK_PROVIDER == "local"
    assert config.BABEL_AGENT_OS_AGENT_EVENT_PROVIDER == "local"


def test_runtime_storage_service_uses_profile_mapping_without_flask_context(monkeypatch, tmp_path):
    _clear_profile_env(monkeypatch)
    monkeypatch.setenv("BABEL_AGENT_OS_PROFILE", "local")
    monkeypatch.setenv("BABEL_AGENT_OS_LOCAL_DATA_DIR", str(tmp_path))

    service = get_runtime_storage_service()

    assert isinstance(service, LocalStorageService)

#!/usr/bin/env python
# -*- coding: utf-8 -*-
from enum import StrEnum


class RuntimeProfile(StrEnum):
    LOCAL = "local"
    ENTERPRISE = "enterprise"


class DatabaseProvider(StrEnum):
    SQLITE = "sqlite"
    POSTGRES = "postgres"


class VectorProvider(StrEnum):
    QDRANT = "qdrant"
    WEAVIATE = "weaviate"
    MILVUS = "milvus"


class StorageProvider(StrEnum):
    LOCAL = "local"
    MINIO = "minio"
    COS = "cos"


class TaskProvider(StrEnum):
    LOCAL = "local"
    CELERY = "celery"


class RedisProvider(StrEnum):
    LOCAL = "local"
    REDIS = "redis"


class AgentEventProvider(StrEnum):
    LOCAL = "local"
    REDIS = "redis"

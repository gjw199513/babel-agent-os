#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/10/10 19:36
@Author  : Open Source Contributors
@File    : redis_extension.py
"""
import redis
from flask import Flask
from redis.connection import Connection, SSLConnection

from internal.runtime import RedisProvider
from internal.runtime.state_store import (
    LocalRuntimeStateStore,
    RedisRuntimeStateStore,
    RuntimeStateProxy,
)

# redis客户端
redis_client = redis.Redis()
runtime_state_store = RuntimeStateProxy()


def init_app(app: Flask):
    """初始化运行态状态存储；local profile 默认不依赖 Redis。"""
    redis_provider = app.config.get("BABEL_AGENT_OS_REDIS_PROVIDER", RedisProvider.REDIS.value)

    if redis_provider == RedisProvider.LOCAL.value:
        local_store = LocalRuntimeStateStore()
        runtime_state_store.set_store(local_store)
        app.extensions["redis"] = None
        app.extensions["runtime_state"] = local_store
        return

    # 1.检测不同的场景使用不同的连接方式
    connection_class = Connection
    if app.config.get("REDIS_USE_SSL", False):
        connection_class = SSLConnection

    # 2.创建redis连接池
    redis_client.connection_pool = redis.ConnectionPool(**{
        "host": app.config.get("REDIS_HOST", "127.0.0.1"),
        "port": app.config.get("REDIS_PORT", 6379),
        "username": app.config.get("REDIS_USERNAME", None),
        "password": app.config.get("REDIS_PASSWORD", None),
        "db": app.config.get("REDIS_DB", 0),
        "encoding": "utf-8",
        "encoding_errors": "strict",
        "decode_responses": False
    }, connection_class=connection_class)

    redis_store = RedisRuntimeStateStore(redis_client)
    runtime_state_store.set_store(redis_store)
    app.extensions["redis"] = redis_client
    app.extensions["runtime_state"] = redis_store

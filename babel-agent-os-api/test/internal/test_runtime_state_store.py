#!/usr/bin/env python
# -*- coding: utf-8 -*-
from flask import Flask

from internal.extension import redis_extension
from internal.runtime.state_store import LocalRuntimeStateStore


def test_local_runtime_state_store_supports_redis_like_cache_semantics(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr("internal.runtime.state_store.time.monotonic", lambda: now[0])
    store = LocalRuntimeStateStore()

    store.setex("task", 10, "value")

    assert store.exists("task") == 1
    assert store.get("task") == b"value"

    now[0] += 11

    assert store.get("task") is None
    assert store.exists("task") == 0


def test_local_runtime_state_store_lock_context():
    store = LocalRuntimeStateStore()

    with store.lock("resource", timeout=60):
        store.setex("resource:seen", 60, 1)

    assert store.get("resource:seen") == b"1"


def test_local_redis_provider_does_not_initialize_redis_client():
    app = Flask(__name__)
    app.config["BABEL_AGENT_OS_REDIS_PROVIDER"] = "local"

    redis_extension.init_app(app)

    assert app.extensions["redis"] is None
    assert isinstance(app.extensions["runtime_state"], LocalRuntimeStateStore)
    assert isinstance(redis_extension.runtime_state_store.store, LocalRuntimeStateStore)

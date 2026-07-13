#!/usr/bin/env python
# -*- coding: utf-8 -*-
from __future__ import annotations

import threading
import time
from contextlib import AbstractContextManager
from typing import Any

from redis import Redis


class RuntimeStateStore:
    """Runtime cache/lock interface used by local and Redis-backed profiles."""

    def get(self, key: str) -> bytes | None:
        raise NotImplementedError

    def setex(self, key: str, ttl: int, value: Any) -> None:
        raise NotImplementedError

    def delete(self, *keys: str) -> int:
        raise NotImplementedError

    def exists(self, *keys: str) -> int:
        raise NotImplementedError

    def lock(self, key: str, timeout: int | None = None) -> AbstractContextManager:
        raise NotImplementedError


class _LocalLock(AbstractContextManager):
    def __init__(self, lock: threading.RLock):
        self._lock = lock

    def __enter__(self):
        self._lock.acquire()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self._lock.release()
        return False


class LocalRuntimeStateStore(RuntimeStateStore):
    """In-process TTL cache and locks for local single-process runs."""

    def __init__(self):
        self._values: dict[str, tuple[bytes, float | None]] = {}
        self._locks: dict[str, threading.RLock] = {}
        self._mutex = threading.RLock()

    def get(self, key: str) -> bytes | None:
        with self._mutex:
            self._delete_if_expired(key)
            value = self._values.get(key)
            if value is None:
                return None
            return value[0]

    def setex(self, key: str, ttl: int, value: Any) -> None:
        expires_at = time.monotonic() + int(ttl)
        with self._mutex:
            self._values[key] = (self._to_bytes(value), expires_at)

    def delete(self, *keys: str) -> int:
        deleted = 0
        with self._mutex:
            for key in keys:
                if key in self._values:
                    deleted += 1
                    del self._values[key]
        return deleted

    def exists(self, *keys: str) -> int:
        count = 0
        with self._mutex:
            for key in keys:
                self._delete_if_expired(key)
                if key in self._values:
                    count += 1
        return count

    def lock(self, key: str, timeout: int | None = None) -> AbstractContextManager:
        # TODO: add expiring/distributed lock parity when local/Redis lock switching is hardened.
        with self._mutex:
            lock = self._locks.setdefault(key, threading.RLock())
        return _LocalLock(lock)

    def _delete_if_expired(self, key: str) -> None:
        value = self._values.get(key)
        if value is None:
            return
        _, expires_at = value
        if expires_at is not None and expires_at <= time.monotonic():
            del self._values[key]

    @staticmethod
    def _to_bytes(value: Any) -> bytes:
        if isinstance(value, bytes):
            return value
        if isinstance(value, bytearray):
            return bytes(value)
        return str(value).encode("utf-8")


class RedisRuntimeStateStore(RuntimeStateStore):
    """Redis-backed implementation with the same API as the local store."""

    def __init__(self, redis_client: Redis):
        self._redis_client = redis_client

    def get(self, key: str) -> bytes | None:
        return self._redis_client.get(key)

    def setex(self, key: str, ttl: int, value: Any) -> None:
        self._redis_client.setex(key, ttl, value)

    def delete(self, *keys: str) -> int:
        return self._redis_client.delete(*keys)

    def exists(self, *keys: str) -> int:
        return self._redis_client.exists(*keys)

    def lock(self, key: str, timeout: int | None = None) -> AbstractContextManager:
        return self._redis_client.lock(key, timeout=timeout)


class RuntimeStateProxy(RuntimeStateStore):
    """Stable injectable object that delegates to the app-configured backend."""

    def __init__(self):
        self._store: RuntimeStateStore = LocalRuntimeStateStore()

    def set_store(self, store: RuntimeStateStore) -> None:
        self._store = store

    @property
    def store(self) -> RuntimeStateStore:
        return self._store

    def get(self, key: str) -> bytes | None:
        return self._store.get(key)

    def setex(self, key: str, ttl: int, value: Any) -> None:
        self._store.setex(key, ttl, value)

    def delete(self, *keys: str) -> int:
        return self._store.delete(*keys)

    def exists(self, *keys: str) -> int:
        return self._store.exists(*keys)

    def lock(self, key: str, timeout: int | None = None) -> AbstractContextManager:
        return self._store.lock(key, timeout=timeout)

#!/usr/bin/env python
# -*- coding: utf-8 -*-
import secrets
import threading
import time
import uuid

_UUID7_RANDOM_BITS = 74
_UUID7_RANDOM_MASK = (1 << _UUID7_RANDOM_BITS) - 1
_UUID7_LOCK = threading.Lock()
_last_ms = -1
_last_random = 0


def uuid7() -> uuid.UUID:
    """Generate a monotonic UUIDv7 value.

    Python 3.12 does not include uuid.uuid7(), so this keeps generation in app
    code until the runtime can rely on a newer stdlib or a dedicated package.
    """
    global _last_ms, _last_random

    with _UUID7_LOCK:
        now_ms = time.time_ns() // 1_000_000
        if now_ms > _last_ms:
            _last_ms = now_ms
            _last_random = secrets.randbits(_UUID7_RANDOM_BITS)
        else:
            _last_random = (_last_random + 1) & _UUID7_RANDOM_MASK
            if _last_random == 0:
                while now_ms <= _last_ms:
                    now_ms = time.time_ns() // 1_000_000
                _last_ms = now_ms
                _last_random = secrets.randbits(_UUID7_RANDOM_BITS)

        rand_a = (_last_random >> 62) & 0xFFF
        rand_b = _last_random & ((1 << 62) - 1)
        uuid_int = (
            (_last_ms & ((1 << 48) - 1)) << 80
            | (0x7 << 76)
            | (rand_a << 64)
            | (0b10 << 62)
            | rand_b
        )
        return uuid.UUID(int=uuid_int)

#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Application-scoped LangGraph checkpointer lifecycle.

The conversation summary remains the product's editable long-term memory.  This
extension only persists create_agent's thread state (messages/tool steps), so a
process restart cannot silently reset a conversation when a durable backend is
configured.
"""

from __future__ import annotations

import atexit
import logging
from contextlib import ExitStack
from pathlib import Path
from typing import Any

from flask import Flask, current_app

from internal.runtime import AgentCheckpointerProvider


_EXTENSION_KEY = "agent_checkpointer"
_STACK_KEY = "agent_checkpointer_exit_stack"


def _redis_url(app: Flask) -> str:
    configured = str(app.config.get("BABEL_AGENT_OS_AGENT_CHECKPOINTER_REDIS_URL") or "").strip()
    if configured:
        return configured
    scheme = "rediss" if app.config.get("REDIS_USE_SSL") else "redis"
    username = app.config.get("REDIS_USERNAME") or ""
    password = app.config.get("REDIS_PASSWORD") or ""
    auth = ""
    if username or password:
        auth = f"{username}:{password}@"
    return (
        f"{scheme}://{auth}{app.config.get('REDIS_HOST', '127.0.0.1')}"
        f":{app.config.get('REDIS_PORT', 6379)}/{int(app.config.get('REDIS_DB', 0))}"
    )


def _create_checkpointer(app: Flask) -> tuple[Any, ExitStack]:
    provider = str(
        app.config.get("BABEL_AGENT_OS_AGENT_CHECKPOINTER_PROVIDER")
        or AgentCheckpointerProvider.SQLITE.value
    ).lower()
    stack = ExitStack()

    try:
        if provider == AgentCheckpointerProvider.SQLITE.value:
            from langgraph.checkpoint.sqlite import SqliteSaver

            path = Path(str(app.config["BABEL_AGENT_OS_AGENT_CHECKPOINTER_SQLITE_PATH"])).expanduser()
            path.parent.mkdir(parents=True, exist_ok=True)
            checkpointer = stack.enter_context(SqliteSaver.from_conn_string(str(path)))
        elif provider == AgentCheckpointerProvider.POSTGRES.value:
            from langgraph.checkpoint.postgres import PostgresSaver

            uri = str(app.config.get("BABEL_AGENT_OS_AGENT_CHECKPOINTER_POSTGRES_URI") or "").strip()
            if not uri:
                raise RuntimeError("未配置 BABEL_AGENT_OS_AGENT_CHECKPOINTER_POSTGRES_URI")
            checkpointer = stack.enter_context(PostgresSaver.from_conn_string(uri))
        elif provider == AgentCheckpointerProvider.REDIS.value:
            from langgraph.checkpoint.redis import RedisSaver

            checkpointer = stack.enter_context(RedisSaver.from_conn_string(_redis_url(app)))
        elif provider == AgentCheckpointerProvider.MEMORY.value:
            # 仅允许测试/临时开发显式选择，绝不作为默认值。
            from langgraph.checkpoint.memory import InMemorySaver

            checkpointer = InMemorySaver()
        else:
            raise RuntimeError(f"不支持的 Agent checkpointer provider: {provider}")

        # SQLite/Postgres/Redis 首次使用都需要初始化 LangGraph 自己的表/索引。
        if hasattr(checkpointer, "setup"):
            checkpointer.setup()
        return checkpointer, stack
    except Exception:
        stack.close()
        raise


def init_app(app: Flask) -> None:
    """为当前 Flask 进程初始化一个可复用的持久化 checkpointer。"""
    if _EXTENSION_KEY in app.extensions:
        return

    try:
        checkpointer, stack = _create_checkpointer(app)
    except Exception as exc:
        provider = app.config.get("BABEL_AGENT_OS_AGENT_CHECKPOINTER_PROVIDER")
        logging.exception("Agent checkpointer 初始化失败 provider=%s", provider)
        raise RuntimeError(
            f"Agent checkpointer 初始化失败(provider={provider})，"
            "请检查对应的 SQLite/PostgreSQL/Redis 配置和服务状态"
        ) from exc

    app.extensions[_EXTENSION_KEY] = checkpointer
    app.extensions[_STACK_KEY] = stack
    atexit.register(stack.close)


def get_checkpointer() -> Any | None:
    """获取当前 Flask 应用的 checkpointer；显式 AgentConfig 可覆盖它。"""
    try:
        return current_app.extensions.get(_EXTENSION_KEY)
    except RuntimeError:
        return None

#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/6/19 上午10:40
@Author  : Open Source Contributors
@File    : module.py
"""
from flask_login import LoginManager
from flask_migrate import Migrate
from flask_weaviate import FlaskWeaviate
from injector import Binder, Module, Injector
from redis import Redis

from internal.extension.database_extension import db
from internal.extension.agent_event_extension import agent_event_channel
from internal.extension.login_extension import login_manager
from internal.extension.migrate_extension import migrate
from internal.extension.redis_extension import redis_client, runtime_state_store
from internal.extension.weaviate_extension import weaviate
from internal.runtime.agent_event import AgentEventChannel
from internal.runtime.state_store import RuntimeStateStore
from pkg.sqlalchemy import SQLAlchemy


class ExtensionModule(Module):
    """扩展模块的依赖注入"""

    def configure(self, binder: Binder) -> None:
        binder.bind(SQLAlchemy, to=db)
        binder.bind(FlaskWeaviate, to=weaviate)
        binder.bind(Migrate, to=migrate)
        binder.bind(Redis, to=redis_client)
        binder.bind(RuntimeStateStore, to=runtime_state_store)
        binder.bind(AgentEventChannel, to=agent_event_channel)
        binder.bind(LoginManager, to=login_manager)


injector = Injector([ExtensionModule])

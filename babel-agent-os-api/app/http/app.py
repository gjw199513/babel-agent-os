#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/6/18 下午6:46
@Author  : Open Source Contributors
@File    : app.py
"""

# import os
#
# # 1.为开发环境配置猴子补丁
# if os.environ.get("FLASK_DEBUG") == "0" or os.environ.get("FLASK_ENV") == "production":
#     from gevent import monkey
#
#     monkey.patch_all()
#
#     import grpc.experimental.gevent
#
#     grpc.experimental.gevent.init_gevent()

import dotenv

# Load the project-local .env before importing application modules.  Some
# optional AI libraries read cache-related environment variables during their
# own import, so loading it later can send model downloads to a user-global
# cache instead of this project's .runtime directory.
dotenv.load_dotenv()

from flask_login import LoginManager
from flask_migrate import Migrate
from flask_weaviate import FlaskWeaviate

from .startup_warnings import configure_startup_warnings

configure_startup_warnings()

from config import Config
from internal.middleware import Middleware
from internal.router import Router
from internal.server import Http
from pkg.sqlalchemy import SQLAlchemy
from .module import injector

# 1.构建Babel Agent OS项目配置
conf = Config()

app = Http(
    __name__,
    conf=conf,
    db=injector.get(SQLAlchemy),
    weaviate=injector.get(FlaskWeaviate),
    migrate=injector.get(Migrate),
    login_manager=injector.get(LoginManager),
    middleware=injector.get(Middleware),
    router=injector.get(Router),
)

celery = app.extensions["celery"]

if __name__ == "__main__":
    app.run()

#!/usr/bin/env python
# -*- coding: utf-8 -*-
import base64
import os
import secrets
from datetime import datetime, timedelta

import pytest
from dotenv import load_dotenv
from sqlalchemy.orm import scoped_session, sessionmaker

load_dotenv()
os.environ["FLASK_ENV"] = os.getenv("PYTEST_FLASK_ENV", "testing")
os.environ["FLASK_DEBUG"] = "0"
os.environ["LANGCHAIN_TRACING_V2"] = os.getenv("PYTEST_LANGCHAIN_TRACING", "false")
os.environ["LANGSMITH_TRACING"] = os.getenv("PYTEST_LANGCHAIN_TRACING", "false")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret")
os.environ.setdefault(
    "SQLALCHEMY_DATABASE_URI",
    "postgresql://postgres:postgres@localhost:5432/babel-agent-os?client_encoding=utf8",
)
os.environ.setdefault("WTF_CSRF_ENABLED", "false")
os.environ.setdefault("REDIS_HOST", "localhost")
os.environ.setdefault("REDIS_PORT", "6379")
os.environ.setdefault("WEAVIATE_HTTP_HOST", "localhost")
os.environ.setdefault("WEAVIATE_HTTP_PORT", "8080")
os.environ.setdefault("WEAVIATE_GRPC_HOST", "localhost")
os.environ.setdefault("WEAVIATE_GRPC_PORT", "50051")

from app.http.app import app as _app
from internal.extension.database_extension import db as _db
from internal.model import Account
from internal.service import JwtService
from pkg.password import hash_password


@pytest.fixture
def app():
    """获取Flask应用并返回"""
    _app.config["TESTING"] = True
    _app.config["WTF_CSRF_ENABLED"] = False
    return _app


@pytest.fixture
def db(app):
    """创建临时数据库会话，测试结束后回滚事务。"""
    with app.app_context():
        connection = _db.engine.connect()
        transaction = connection.begin()

        session_factory = sessionmaker(bind=connection)
        session = scoped_session(session_factory)
        _db.session = session

        yield _db

        transaction.rollback()
        connection.close()
        session.remove()


@pytest.fixture
def test_account(db):
    """创建或更新接口测试账号。"""
    email = os.getenv("DEFAULT_ACCOUNT_EMAIL", "test@example.com")
    password = os.getenv("DEFAULT_ACCOUNT_PASSWORD", "Test1234")
    account = db.session.query(Account).filter(Account.email == email).one_or_none()

    if account is None:
        account = Account(email=email, name=email.split("@", 1)[0], avatar="")
        db.session.add(account)
        db.session.flush()

    salt = secrets.token_bytes(16)
    account.password_salt = base64.b64encode(salt).decode()
    account.password = base64.b64encode(hash_password(password, salt)).decode()
    db.session.flush()

    return account


@pytest.fixture
def access_token(test_account):
    """为测试账号生成有效JWT。"""
    expire_at = int((datetime.now() + timedelta(days=30)).timestamp())
    return JwtService.generate_token({
        "sub": str(test_account.id),
        "iss": "babel-agent-os",
        "exp": expire_at,
    })


@pytest.fixture
def anonymous_client(app):
    """未登录测试客户端。"""
    with app.test_client() as client:
        yield client


@pytest.fixture
def client(app, access_token):
    """已登录测试客户端。"""
    with app.test_client() as client:
        client.environ_base["HTTP_AUTHORIZATION"] = f"Bearer {access_token}"
        yield client

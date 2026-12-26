#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/11/8 15:38
@Author  : Open Source Contributors
@File    : middleware.py
"""
from dataclasses import dataclass
from typing import Optional
from uuid import UUID

from flask import Request
from injector import inject

from internal.exception import UnauthorizedException
from internal.model import Account
from internal.service import JwtService, AccountService, ApiKeyService


@dataclass(frozen=True)
class WebChatVisitor:
    """公开 Web Chat 使用的浏览器访客身份。"""

    id: UUID

    @property
    def is_authenticated(self) -> bool:
        return True

    @property
    def is_active(self) -> bool:
        return True

    @property
    def is_anonymous(self) -> bool:
        return False

    def get_id(self) -> str:
        return str(self.id)


@inject
@dataclass
class Middleware:
    """应用中间件，可以重写request_loader与unauthorized_handler"""
    jwt_service: JwtService
    account_service: AccountService
    api_key_service: ApiKeyService

    def request_loader(self, request: Request) -> Optional[Account]:
        """登录管理器的请求加载器"""
        # 1.单独为babel-agent-os路由蓝图创建请求加载器
        if request.blueprint == "babel-agent-os":
            visitor_id = self._get_web_chat_visitor_id(request)
            if visitor_id:
                return WebChatVisitor(visitor_id)

            # 2.校验获取access_token
            access_token = self._validate_credential(request)

            # 3.解析token信息得到用户信息并返回
            payload = self.jwt_service.parse_token(access_token)
            account_id = payload.get("sub")
            account = self.account_service.get_account(account_id)

            if not account:
                raise UnauthorizedException("当前账户不存在，请重新登录")
            return account

        elif request.blueprint == "openapi":
            # 4.校验获取api_key
            api_key = self._validate_credential(request)

            # 5.解析得到APi秘钥记录
            api_key_record = self.api_key_service.get_api_by_by_credential(api_key)

            # 6.判断Api秘钥记录是否存在，如果不存在则抛出错误
            if not api_key_record or not api_key_record.is_active:
                raise UnauthorizedException("该秘钥不存在或未激活")

            # 7.获取秘钥账号信息并返回
            return api_key_record.account
        else:
            return None

    @staticmethod
    def _get_web_chat_visitor_id(request: Request) -> UUID | None:
        """读取公开 Web Chat 与其通用会话接口使用的访客 UUID。"""
        path = request.path
        is_public_web_chat = path.startswith("/web-chat-services/")
        is_public_conversation = path.startswith("/conversations/")
        is_public_upload = path.startswith("/upload-files/")
        is_public_suggested_questions = path == "/ai/suggested-questions"
        if not (
            is_public_web_chat
            or is_public_conversation
            or is_public_upload
            or is_public_suggested_questions
        ):
            return None

        raw_visitor_id = request.headers.get("X-Web-Chat-Visitor-Id", "").strip()
        if not raw_visitor_id:
            return None
        try:
            return UUID(raw_visitor_id)
        except ValueError as error:
            raise UnauthorizedException("公开会话访客标识无效，请刷新页面后重试") from error

    @classmethod
    def _validate_credential(cls, request: Request) -> str:
        """校验请求头中的凭证信息，涵盖access_token和api_key"""
        # 1.提取请求头headers中的信息
        auth_header = request.headers.get("Authorization")
        if not auth_header:
            raise UnauthorizedException("该接口需要授权才能访问，请登录后尝试")

        # 2.请求信息中没有空格分隔符，则验证失败，Authorization: Bearer access_token
        if " " not in auth_header:
            raise UnauthorizedException("该接口需要授权才能访问，验证格式失败")

        # 4.分割授权信息，必须符合Bearer access_token
        auth_schema, credential = auth_header.split(None, 1)
        if auth_schema.lower() != "bearer":
            raise UnauthorizedException("该接口需要授权才能访问，验证格式失败")

        return credential

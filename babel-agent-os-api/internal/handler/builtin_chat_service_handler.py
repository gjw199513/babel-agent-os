#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/12/11 16:56
@Author  : Open Source Contributors
@File    : builtin_chat_service_handler.py
"""
from dataclasses import dataclass

from flask_login import login_required, current_user
from injector import inject
from internal.schema.builtin_chat_service_schema import (
    GetBuiltinChatServiceCategoriesResp,
    GetBuiltinChatServicesResp,
    AddBuiltinChatServiceToSpaceReq,
)

from internal.service import BuiltinChatServiceService
from pkg.response import success_json, validate_error_json


@inject
@dataclass
class BuiltinChatServiceHandler:
    """Babel Agent OS内置对话式服务模板处理器"""
    builtin_chat_service_service: BuiltinChatServiceService

    @login_required
    def get_builtin_chat_service_categories(self):
        """获取内置对话式服务模板分类列表信息"""
        categories = self.builtin_chat_service_service.get_categories()
        resp = GetBuiltinChatServiceCategoriesResp(many=True)
        return success_json(resp.dump(categories))

    @login_required
    def get_builtin_chat_services(self):
        """获取所有内置对话式服务列表信息"""
        builtin_chat_services = self.builtin_chat_service_service.get_builtin_chat_services()
        resp = GetBuiltinChatServicesResp(many=True)
        return success_json(resp.dump(builtin_chat_services))

    @login_required
    def add_builtin_chat_service_to_space(self):
        """将指定的内置对话式服务模板添加到个人空间"""
        # 1.提取请求并校验
        req = AddBuiltinChatServiceToSpaceReq()
        if not req.validate():
            return validate_error_json(req.errors)

        # 2.将指定内置对话式服务模板添加到个人空间
        app = self.builtin_chat_service_service.add_builtin_chat_service_to_space(req.builtin_chat_service_id.data, current_user)

        return success_json({"id": app.id})

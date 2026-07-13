#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/12/11 16:57
@Author  : Open Source Contributors
@File    : builtin_chat_service_schema.py
"""
from flask_wtf import FlaskForm
from marshmallow import Schema, fields, pre_dump
from wtforms import StringField
from wtforms.validators import DataRequired, UUID

from internal.core.builtin_chat_services.entities.builtin_chat_service_entity import BuiltinChatServiceEntity
from internal.core.builtin_chat_services.entities.category_entity import CategoryEntity


class GetBuiltinChatServiceCategoriesResp(Schema):
    """获取内置对话式服务模板分类列表响应"""
    category = fields.String(dump_default="")
    name = fields.String(dump_default="")

    @pre_dump
    def process_data(self, data: CategoryEntity, **kwargs):
        return data.model_dump()


class GetBuiltinChatServicesResp(Schema):
    """获取内置对话式服务模板实体列表响应"""
    id = fields.String(dump_default="")
    category = fields.String(dump_default="")
    name = fields.String(dump_default="")
    icon = fields.String(dump_default="")
    description = fields.String(dump_default="")
    model_config = fields.Dict(dump_default={})
    created_at = fields.Integer(dump_default=0)

    @pre_dump
    def process_data(self, data: BuiltinChatServiceEntity, **kwargs):
        return {
            **data.model_dump(include={"id", "category", "name", "icon", "description", "created_at"}),
            "model_config": {
                "provider": data.language_model_config.get("provider", ""),
                "model": data.language_model_config.get("model", ""),
            }
        }


class AddBuiltinChatServiceToSpaceReq(FlaskForm):
    """添加内置对话式服务模板到个人空间请求"""
    builtin_chat_service_id = StringField("builtin_chat_service_id", default="", validators=[
        DataRequired("内置对话式服务 ID不能为空"),
        UUID("内置工具id格式必须为UUID"),
    ])

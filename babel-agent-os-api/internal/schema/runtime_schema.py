#!/usr/bin/env python
# -*- coding: utf-8 -*-
from marshmallow import Schema, fields, pre_dump
from wtforms import StringField
from wtforms.validators import DataRequired, Length, Optional

from flask_wtf import FlaskForm

from internal.lib.helper import datetime_to_timestamp
from internal.model import UserRuntimeConfig
from internal.schema.schema import DictField


class GetBootstrapStatusResp(Schema):
    """本地启动状态响应。"""

    profile = fields.String(dump_default="local")
    local = fields.Boolean(dump_default=True)
    registration_available = fields.Boolean(dump_default=False)
    registration_locked = fields.Boolean(dump_default=True)
    registered_account = fields.Dict(dump_default=dict)


class CreateUserRuntimeConfigReq(FlaskForm):
    """创建用户运行配置请求。"""

    config_type = StringField("config_type", validators=[
        DataRequired("配置类型不能为空"),
        Length(max=64, message="配置类型长度不能超过64个字符"),
    ])
    display_name = StringField("display_name", validators=[
        DataRequired("配置名称不能为空"),
        Length(max=255, message="配置名称长度不能超过255个字符"),
    ])
    url = StringField("url", validators=[
        Optional(),
        Length(max=1024, message="URL长度不能超过1024个字符"),
    ])
    api_key = StringField("api_key", validators=[Optional()])
    model_name = StringField("model_name", validators=[
        Optional(),
        Length(max=255, message="模型名称长度不能超过255个字符"),
    ])
    extra = DictField("extra")


class UpdateUserRuntimeConfigReq(CreateUserRuntimeConfigReq):
    """更新用户运行配置请求。"""


class GetUserRuntimeConfigResp(Schema):
    """用户运行配置响应。"""

    id = fields.UUID(dump_default="")
    config_type = fields.String(dump_default="")
    display_name = fields.String(dump_default="")
    url = fields.String(dump_default="")
    api_key = fields.String(dump_default="")
    api_key_masked = fields.Boolean(dump_default=False)
    model_name = fields.String(dump_default="")
    extra = fields.Dict(dump_default=dict)
    updated_at = fields.Integer(dump_default=0)
    created_at = fields.Integer(dump_default=0)

    @pre_dump
    def process_data(self, data: UserRuntimeConfig, **kwargs):
        api_key = data.api_key or ""
        return {
            "id": data.id,
            "config_type": data.config_type,
            "display_name": data.display_name,
            "url": data.url,
            "api_key": _mask_secret(api_key),
            "api_key_masked": bool(api_key),
            "model_name": data.model_name,
            "extra": data.extra or {},
            "updated_at": datetime_to_timestamp(data.updated_at),
            "created_at": datetime_to_timestamp(data.created_at),
        }


def _mask_secret(value: str) -> str:
    if not value:
        return ""
    if len(value) <= 8:
        return "*" * len(value)
    return f"{value[:4]}{'*' * 8}{value[-4:]}"

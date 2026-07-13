#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/6/12 12:00
@Author  : Open Source Contributors
@File    : structured_service_schema.py
"""
from flask_wtf import FlaskForm
from marshmallow import Schema, fields, pre_dump
from werkzeug.datastructures import MultiDict
from wtforms import StringField, Field, validators
from wtforms.validators import DataRequired, Length, Optional

from internal.lib.helper import datetime_to_timestamp
from internal.model import StructuredService, StructuredServiceExecution
from pkg.paginator import PaginatorReq


def _with_frontend_page_aliases(formdata):
    if formdata is None:
        return formdata

    data = MultiDict(formdata)
    if "current_page" not in data and "page" in data:
        data["current_page"] = data.get("page")
    if "page_size" not in data and "size" in data:
        data["page_size"] = data.get("size")
    return data


class CreateStructuredServiceReq(FlaskForm):
    """创建结构化服务请求"""
    name = StringField("name", validators=[
        DataRequired("结构化服务名称不能为空"),
        Length(max=50, message="结构化服务名称长度不能超过50"),
    ])
    description = StringField("description", validators=[
        Optional(),
        Length(max=1024, message="结构化服务描述不能超过1024个字符")
    ])
    icon = StringField("icon", validators=[
        Optional(),
        Length(max=255, message="结构化服务图标URL长度不能超过255个字符")
    ])
    workflow_id = StringField("workflow_id", validators=[
        DataRequired("关联工作流ID不能为空"),
    ])
    config = Field("config", default={})


class UpdateStructuredServiceReq(FlaskForm):
    """更新结构化服务请求"""
    name = StringField("name", validators=[
        DataRequired("结构化服务名称不能为空"),
        Length(max=50, message="结构化服务名称长度不能超过50"),
    ])
    description = StringField("description", validators=[
        Optional(),
        Length(max=1024, message="结构化服务描述不能超过1024个字符")
    ])
    icon = StringField("icon", validators=[
        Optional(),
        Length(max=255, message="结构化服务图标URL长度不能超过255个字符")
    ])
    workflow_id = StringField("workflow_id", validators=[
        DataRequired("关联工作流ID不能为空"),
    ])
    config = Field("config", default={})
    status = StringField("status", validators=[Optional()])


class GetStructuredServiceResp(Schema):
    """获取结构化服务详情响应"""
    id = fields.UUID(dump_default="")
    name = fields.String(dump_default="")
    description = fields.String(dump_default="")
    icon = fields.String(dump_default="")
    workflow_id = fields.UUID(dump_default="")
    config = fields.Dict(dump_default={})
    draft_config = fields.Dict(dump_default={})
    status = fields.String(dump_default="")
    published_at = fields.Integer(dump_default=0)
    updated_at = fields.Integer(dump_default=0)
    created_at = fields.Integer(dump_default=0)

    @pre_dump
    def process_data(self, data: StructuredService, **kwargs):
        return {
            "id": data.id,
            "name": data.name,
            "description": data.description,
            "icon": data.icon,
            "workflow_id": data.workflow_id,
            "config": data.config,
            "draft_config": data.draft_config,
            "status": data.status,
            "published_at": datetime_to_timestamp(data.published_at),
            "updated_at": datetime_to_timestamp(data.updated_at),
            "created_at": datetime_to_timestamp(data.created_at),
        }


class GetStructuredServicesWithPageReq(PaginatorReq):
    """获取结构化服务分页列表请求"""
    def __init__(self, formdata=None, *args, **kwargs):
        super().__init__(_with_frontend_page_aliases(formdata), *args, **kwargs)

    search_word = StringField("search_word", default="", validators=[Optional()])


class GetStructuredServicesWithPageResp(Schema):
    """获取结构化服务分页列表响应"""
    id = fields.UUID(dump_default="")
    name = fields.String(dump_default="")
    description = fields.String(dump_default="")
    icon = fields.String(dump_default="")
    workflow_id = fields.UUID(dump_default="")
    status = fields.String(dump_default="")
    published_at = fields.Integer(dump_default=0)
    updated_at = fields.Integer(dump_default=0)
    created_at = fields.Integer(dump_default=0)

    @pre_dump
    def process_data(self, data: StructuredService, **kwargs):
        return {
            "id": data.id,
            "name": data.name,
            "description": data.description,
            "icon": data.icon,
            "workflow_id": data.workflow_id,
            "status": data.status,
            "published_at": datetime_to_timestamp(data.published_at),
            "updated_at": datetime_to_timestamp(data.updated_at),
            "created_at": datetime_to_timestamp(data.created_at),
        }


class CreateExecutionReq(FlaskForm):
    """创建执行记录请求"""
    input_data = Field("input_data", default={})


class GetExecutionResp(Schema):
    """获取执行记录详情响应"""
    id = fields.UUID(dump_default="")
    structured_service_id = fields.UUID(dump_default="")
    account_id = fields.UUID(dump_default=None)
    user_ip = fields.String(dump_default="")
    input_data = fields.Dict(dump_default={})
    output_data = fields.Dict(dump_default={})
    status = fields.String(dump_default="")
    execution_time = fields.Float(dump_default=0.0)
    updated_at = fields.Integer(dump_default=0)
    created_at = fields.Integer(dump_default=0)

    @pre_dump
    def process_data(self, data: StructuredServiceExecution, **kwargs):
        return {
            "id": data.id,
            "structured_service_id": data.structured_service_id,
            "account_id": data.account_id,
            "user_ip": data.user_ip,
            "input_data": data.input_data,
            "output_data": data.output_data,
            "status": data.status,
            "execution_time": data.execution_time,
            "updated_at": datetime_to_timestamp(data.updated_at),
            "created_at": datetime_to_timestamp(data.created_at),
        }


class GetExecutionsWithPageReq(PaginatorReq):
    """获取执行记录分页列表请求"""
    def __init__(self, formdata=None, *args, **kwargs):
        super().__init__(_with_frontend_page_aliases(formdata), *args, **kwargs)


class GetExecutionsWithPageResp(Schema):
    """获取执行记录分页列表响应"""
    id = fields.UUID(dump_default="")
    structured_service_id = fields.UUID(dump_default="")
    account_id = fields.UUID(dump_default=None)
    input_data = fields.Dict(dump_default={})
    status = fields.String(dump_default="")
    execution_time = fields.Float(dump_default=0.0)
    created_at = fields.Integer(dump_default=0)

    @pre_dump
    def process_data(self, data: StructuredServiceExecution, **kwargs):
        return {
            "id": data.id,
            "structured_service_id": data.structured_service_id,
            "account_id": data.account_id,
            "input_data": data.input_data,
            "status": data.status,
            "execution_time": data.execution_time,
            "created_at": datetime_to_timestamp(data.created_at),
        }

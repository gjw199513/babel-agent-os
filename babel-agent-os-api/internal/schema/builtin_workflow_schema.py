#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/10/9
@Author  : Open Source Contributors
@File    : builtin_workflow_schema.py
"""
from flask_wtf import FlaskForm
from marshmallow import Schema, fields
from wtforms import StringField
from wtforms.validators import DataRequired
from wtforms.validators import UUID


class CategorySchema(Schema):
    """分类Schema"""
    category = fields.Str(required=True)
    name = fields.Str(required=True)


class BuiltinWorkflowSchema(Schema):
    """内置工作流Schema"""
    id = fields.Str(required=True)
    category = fields.Str(required=True)
    name = fields.Str(required=True)
    icon = fields.Str(required=True)
    description = fields.Str(required=True)
    created_at = fields.Int(required=True)
    yaml_content = fields.Str(required=True)


class WorkspaceWorkflowSchema(Schema):
    """工作区工作流Schema"""
    id = fields.Str(required=True)
    name = fields.Str(required=True)
    description = fields.Str(required=True)
    created_at = fields.Int(required=True)
    updated_at = fields.Int(required=True)


class GetBuiltinWorkflowCategoriesRespSchema(Schema):
    """获取内置工作流分类列表响应Schema"""
    data = fields.Nested(CategorySchema, many=True)


class GetBuiltinWorkflowsRespSchema(Schema):
    """获取内置工作流列表响应Schema"""
    data = fields.Nested(BuiltinWorkflowSchema, many=True)


class GetBuiltinWorkflowDetailRespSchema(Schema):
    """获取内置工作流详情响应Schema"""
    data = fields.Nested(BuiltinWorkflowSchema)


class AddBuiltinWorkflowToSpaceReq(FlaskForm):
    """添加内置工作流到个人空间请求"""
    builtin_workflow_id = StringField("builtin_workflow_id", default="", validators=[
        DataRequired("内置工作流id不能为空"),
        UUID("内置工具id格式必须为UUID"),
    ])

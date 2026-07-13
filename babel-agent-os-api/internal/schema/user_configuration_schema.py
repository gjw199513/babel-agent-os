#!/usr/bin/env python
# -*- coding: utf-8 -*-
from marshmallow import Schema, fields
from wtforms import BooleanField, StringField
from wtforms.validators import DataRequired, Length, Optional

from flask_wtf import FlaskForm

from internal.schema.schema import DictField


class CreateUserConfigurationProfileReq(FlaskForm):
    namespace = StringField("namespace", validators=[DataRequired("配置模板不能为空"), Length(max=100)])
    display_name = StringField("display_name", validators=[DataRequired("配置名称不能为空"), Length(max=255)])
    enabled = BooleanField("enabled", default=True)
    values = DictField("values")


class UpdateUserConfigurationProfileReq(FlaskForm):
    display_name = StringField("display_name", validators=[Optional(), Length(max=255)])
    enabled = BooleanField("enabled", default=None)
    values = DictField("values")


class UserConfigurationTemplateResp(Schema):
    id = fields.String()
    namespace = fields.String()
    version = fields.Integer()
    display_name = fields.String()
    description = fields.String()
    documentation_url = fields.String()
    owner_type = fields.String()
    owner_key = fields.String()
    fields = fields.List(fields.Dict())


class UserConfigurationProfileResp(Schema):
    id = fields.String()
    namespace = fields.String()
    template_id = fields.String()
    template_version = fields.Integer()
    display_name = fields.String()
    enabled = fields.Boolean()
    values = fields.Dict()

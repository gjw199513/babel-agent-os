#!/usr/bin/env python
# -*- coding: utf-8 -*-
from flask_wtf import FlaskForm
from marshmallow import Schema, fields, pre_dump
from wtforms import BooleanField, StringField, validators
from wtforms.validators import DataRequired, Length, Optional

from internal.lib.helper import datetime_to_timestamp
from internal.model import Prompt, PromptVersion
from internal.schema import ListField
from pkg.paginator import PaginatorReq


class CreatePromptReq(FlaskForm):
    name = StringField("name", validators=[
        DataRequired("Prompt 名称不能为空"),
        Length(max=100, message="Prompt 名称不能超过100个字符"),
    ])
    description = StringField("description", validators=[
        Optional(),
        Length(max=1024, message="Prompt 描述不能超过1024个字符"),
    ])
    tags = ListField("tags", default=[])
    draft_content = StringField("draft_content", validators=[Optional()])


class UpdatePromptReq(CreatePromptReq):
    status = StringField("status", validators=[Optional(), validators.AnyOf(
        ["draft", "published", "archived"],
        message="Prompt 状态只能是 draft、published 或 archived",
    )])


class SavePromptDraftReq(FlaskForm):
    draft_content = StringField("draft_content", validators=[Optional()])


class CommitPromptVersionReq(FlaskForm):
    content = StringField("content", validators=[Optional()])
    commit_message = StringField("commit_message", validators=[
        Optional(),
        Length(max=255, message="提交说明不能超过255个字符"),
    ])
    set_default = BooleanField("set_default", default=True)


class GetPromptsWithPageReq(PaginatorReq):
    search_word = StringField("search_word", default="", validators=[Optional()])
    status = StringField("status", default="", validators=[Optional()])


class GetPromptDiffReq(FlaskForm):
    from_version_id = StringField("from_version_id", validators=[DataRequired("起始版本不能为空")])
    to_version_id = StringField("to_version_id", validators=[DataRequired("目标版本不能为空")])


class PromptResp(Schema):
    id = fields.UUID(dump_default="")
    name = fields.String(dump_default="")
    description = fields.String(dump_default="")
    tags = fields.List(fields.String(), dump_default=[])
    draft_content = fields.String(dump_default="")
    default_version_id = fields.UUID(dump_default=None)
    status = fields.String(dump_default="draft")
    version_count = fields.Integer(dump_default=0)
    reference_count = fields.Integer(dump_default=0)
    references = fields.List(fields.Dict(), dump_default=[])
    updated_at = fields.Integer(dump_default=0)
    created_at = fields.Integer(dump_default=0)

    @pre_dump
    def process_data(self, data: Prompt, **kwargs):
        return {
            "id": data.id,
            "name": data.name,
            "description": data.description,
            "tags": data.tags or [],
            "draft_content": data.draft_content,
            "default_version_id": data.default_version_id,
            "status": data.status,
            "version_count": getattr(data, "version_count", 0),
            "reference_count": len(getattr(data, "references", [])),
            "references": getattr(data, "references", []),
            "updated_at": datetime_to_timestamp(data.updated_at),
            "created_at": datetime_to_timestamp(data.created_at),
        }


class PromptListResp(Schema):
    id = fields.UUID(dump_default="")
    name = fields.String(dump_default="")
    description = fields.String(dump_default="")
    tags = fields.List(fields.String(), dump_default=[])
    default_version_id = fields.UUID(dump_default=None)
    status = fields.String(dump_default="draft")
    version_count = fields.Integer(dump_default=0)
    reference_count = fields.Integer(dump_default=0)
    updated_at = fields.Integer(dump_default=0)
    created_at = fields.Integer(dump_default=0)

    @pre_dump
    def process_data(self, data: Prompt, **kwargs):
        return {
            "id": data.id,
            "name": data.name,
            "description": data.description,
            "tags": data.tags or [],
            "default_version_id": data.default_version_id,
            "status": data.status,
            "version_count": getattr(data, "version_count", 0),
            "reference_count": len(getattr(data, "references", [])),
            "updated_at": datetime_to_timestamp(data.updated_at),
            "created_at": datetime_to_timestamp(data.created_at),
        }


class PromptVersionResp(Schema):
    id = fields.UUID(dump_default="")
    prompt_id = fields.UUID(dump_default="")
    version_number = fields.Integer(dump_default=0)
    content = fields.String(dump_default="")
    commit_message = fields.String(dump_default="")
    structure = fields.List(fields.Dict(), dump_default=[])
    is_default = fields.Boolean(dump_default=False)
    created_at = fields.Integer(dump_default=0)

    @pre_dump
    def process_data(self, data: PromptVersion, **kwargs):
        default_version_id = getattr(data, "default_version_id", None)
        return {
            "id": data.id,
            "prompt_id": data.prompt_id,
            "version_number": data.version_number,
            "content": data.content,
            "commit_message": data.commit_message,
            "structure": data.structure or [],
            "is_default": default_version_id == data.id,
            "created_at": datetime_to_timestamp(data.created_at),
        }

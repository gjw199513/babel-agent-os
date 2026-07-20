#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/6/18 下午8:52
@Author  : Open Source Contributors
@File    : chat_service_schema.py
"""

from urllib.parse import urlparse
from uuid import UUID

from flask_wtf import FlaskForm
from marshmallow import Schema, fields, pre_dump
from wtforms import StringField, IntegerField
from wtforms.validators import AnyOf, DataRequired, Length, URL, ValidationError, Optional, NumberRange

from internal.entity.chat_service_entity import ChatServiceStatus
from internal.lib.helper import datetime_to_timestamp
from internal.model import ChatService, ChatServiceConfigVersion, ChatServiceSkill, Message
from internal.schema import ListField
from pkg.paginator import PaginatorReq


class CreateChatServiceReq(FlaskForm):
    """创建对话式服务请求结构体"""
    name = StringField("name", validators=[
        DataRequired("对话式服务名称不能为空"),
        Length(max=40, message="对话式服务名称长度最大不能超过40个字符"),
    ])
    icon = StringField("icon", validators=[
        Optional(),
        URL(message="对话式服务图标必须是图片URL链接"),
    ], default="")
    description = StringField("description", validators=[
        Length(max=800, message="对话式服务描述的长度不能超过800个字符")
    ])


class UpdateChatServiceReq(FlaskForm):
    """更新对话式服务请求结构体"""
    name = StringField("name", validators=[
        DataRequired("对话式服务名称不能为空"),
        Length(max=40, message="对话式服务名称长度最大不能超过40个字符"),
    ])
    icon = StringField("icon", validators=[
        Optional(),
        URL(message="对话式服务图标必须是图片URL链接"),
    ], default="")
    description = StringField("description", validators=[
        Length(max=800, message="对话式服务描述的长度不能超过800个字符")
    ])


class GetChatServicesWithPageReq(PaginatorReq):
    """获取对话式服务分页列表数据请求"""
    search_word = StringField("search_word", default="", validators=[Optional()])
    status = StringField("status", default="", validators=[
        Optional(),
        AnyOf(
            values=[ChatServiceStatus.DRAFT.value, ChatServiceStatus.PUBLISHED.value],
            message="对话式服务状态只支持draft或published",
        ),
    ])


class GetChatServicesWithPageResp(Schema):
    """获取对话式服务分页列表数据响应结构"""
    id = fields.UUID(dump_default="")
    name = fields.String(dump_default="")
    icon = fields.String(dump_default="")
    description = fields.String(dump_default="")
    preset_prompt = fields.String(dump_default="")
    model_config = fields.Dict(dump_default={})
    status = fields.String(dump_default="")
    updated_at = fields.Integer(dump_default=0)
    created_at = fields.Integer(dump_default=0)

    @pre_dump
    def process_data(self, data: ChatService, **kwargs):
        chat_service_config = data.chat_service_config if data.status == ChatServiceStatus.PUBLISHED else data.draft_chat_service_config
        return {
            "id": data.id,
            "name": data.name,
            "icon": data.icon,
            "description": data.description,
            "preset_prompt": chat_service_config.preset_prompt,
            "model_config": chat_service_config.model_config or {},
            "status": data.status,
            "updated_at": datetime_to_timestamp(data.updated_at),
            "created_at": datetime_to_timestamp(data.created_at),
        }


class GetChatServiceResp(Schema):
    """获取对话式服务基础信息响应结构"""
    id = fields.UUID(dump_default="")
    debug_conversation_id = fields.UUID(dump_default="")
    name = fields.String(dump_default="")
    icon = fields.String(dump_default="")
    description = fields.String(dump_default="")
    status = fields.String(dump_default="")
    draft_updated_at = fields.Integer(dump_default=0)
    updated_at = fields.Integer(dump_default=0)
    created_at = fields.Integer(dump_default=0)

    @pre_dump
    def process_data(self, data: ChatService, **kwargs):
        return {
            "id": data.id,
            "debug_conversation_id": data.debug_conversation_id if data.debug_conversation_id else "",
            "name": data.name,
            "icon": data.icon,
            "description": data.description,
            "status": data.status,
            "draft_updated_at": datetime_to_timestamp(data.draft_chat_service_config.updated_at),
            "updated_at": datetime_to_timestamp(data.updated_at),
            "created_at": datetime_to_timestamp(data.created_at),
        }


class GetPublishHistoriesWithPageReq(PaginatorReq):
    """获取对话式服务发布历史配置分页列表请求"""
    ...


class GetPublishHistoriesWithPageResp(Schema):
    """获取对话式服务发布历史配置列表分页数据"""
    id = fields.UUID(dump_default="")
    version = fields.Integer(dump_default=0)
    model_config = fields.Dict(dump_default=dict)
    dialog_round = fields.Integer(dump_default=0)
    preset_prompt = fields.String(dump_default="")
    prompt_reference = fields.Dict(dump_default=dict)
    tools = fields.List(fields.Raw(), dump_default=list)
    workflows = fields.List(fields.Raw(), dump_default=list)
    datasets = fields.List(fields.Raw(), dump_default=list)
    retrieval_config = fields.Dict(dump_default=dict)
    long_term_memory = fields.Dict(dump_default=dict)
    opening_statement = fields.String(dump_default="")
    opening_questions = fields.List(fields.String(), dump_default=list)
    speech_to_text = fields.Dict(dump_default=dict)
    text_to_speech = fields.Dict(dump_default=dict)
    suggested_after_answer = fields.Dict(dump_default=dict)
    review_config = fields.Dict(dump_default=dict)
    skill_reference_mode = fields.String(dump_default="auto")
    skill_references = fields.List(fields.String(), dump_default=list)
    resource_details = fields.Dict(dump_default=dict)
    updated_at = fields.Integer(dump_default=0)
    created_at = fields.Integer(dump_default=0)

    @pre_dump
    def process_data(self, data: ChatServiceConfigVersion, **kwargs):
        return {
            "id": data.id,
            "version": data.version,
            "model_config": data.model_config or {},
            "dialog_round": data.dialog_round,
            "preset_prompt": data.preset_prompt,
            "prompt_reference": data.prompt_reference or {},
            "tools": data.tools or [],
            "workflows": data.workflows or [],
            "datasets": data.datasets or [],
            "retrieval_config": data.retrieval_config or {},
            "long_term_memory": data.long_term_memory or {},
            "opening_statement": data.opening_statement,
            "opening_questions": data.opening_questions or [],
            "speech_to_text": data.speech_to_text or {},
            "text_to_speech": data.text_to_speech or {},
            "suggested_after_answer": data.suggested_after_answer or {},
            "review_config": data.review_config or {},
            "skill_reference_mode": getattr(data, "skill_reference_mode", "auto") or "auto",
            "skill_references": [str(item) for item in (getattr(data, "skill_references", []) or [])],
            "resource_details": getattr(data, "resource_details", {}) or {},
            "updated_at": datetime_to_timestamp(data.updated_at),
            "created_at": datetime_to_timestamp(data.created_at),
        }


class FallbackHistoryToDraftReq(FlaskForm):
    """回退历史版本到草稿请求结构体"""
    chat_service_config_version_id = StringField("chat_service_config_version_id", validators=[
        DataRequired("回退配置版本id不能为空")
    ])

    def validate_chat_service_config_version_id(self, field: StringField) -> None:
        """校验回退配置版本id"""
        try:
            UUID(field.data)
        except Exception:
            raise ValidationError("回退配置版本id必须为UUID")


class UpdateDebugConversationSummaryReq(FlaskForm):
    """更新对话式服务调试会话长期记忆请求体"""
    summary = StringField("summary", default="")


class DebugChatReq(FlaskForm):
    """对话式服务调试会话请求结构体"""
    image_urls = ListField("image_urls", default=[])
    file_urls = ListField("file_urls", default=[])
    query = StringField("query", validators=[
        DataRequired("用户提问query不能为空"),
    ])

    def validate_image_urls(self, field: ListField) -> None:
        """校验传递的图片URL链接列表"""
        # 1.校验数据类型如果为None则设置默认值空列表
        if not isinstance(field.data, list):
            return []

        # 2.校验数据的长度，最多不能超过5条URL记录
        if len(field.data) > 5:
            raise ValidationError("上传的图片数量不能超过5，请核实后重试")

        # 3.循环校验image_url是否为URL
        for image_url in field.data:
            result = urlparse(image_url)
            if not all([result.scheme, result.netloc]):
                raise ValidationError("上传的图片URL地址格式错误，请核实后重试")

    def validate_file_urls(self, field: ListField) -> None:
        """校验传递的文件URL链接列表"""
        # 1.校验数据类型如果为None则设置默认值空列表
        if not isinstance(field.data, list):
            return []

        # 2.校验数据的长度，最多不能超过5条URL记录
        if len(field.data) > 5:
            raise ValidationError("上传的文件数量不能超过5，请核实后重试")

        # 3.循环校验file_url是否为URL
        for file_url in field.data:
            result = urlparse(file_url)
            if not all([result.scheme, result.netloc]):
                raise ValidationError("上传的文件URL地址格式错误，请核实后重试")


class GetDebugConversationMessagesWithPageReq(PaginatorReq):
    """获取调试会话消息列表分页请求结构体"""
    created_at = IntegerField("created_at", default=0, validators=[
        Optional(),
        NumberRange(min=0, message="created_at游标最小值为0")
    ])


class GetDebugConversationMessagesWithPageResp(Schema):
    """获取调试会话消息列表分页响应结构体"""
    id = fields.UUID(dump_default="")
    conversation_id = fields.UUID(dump_default="")
    query = fields.String(dump_default="")
    image_urls = fields.List(fields.String, dump_default=[])
    file_urls = fields.List(fields.String, dump_default=[])
    answer = fields.String(dump_default="")
    total_token_count = fields.Integer(dump_default=0)
    latency = fields.Float(dump_default=0)
    agent_thoughts = fields.List(fields.Dict, dump_default=[])
    created_at = fields.Integer(dump_default=0)

    @pre_dump
    def process_data(self, data: Message, **kwargs):
        skill_ids = {
            str((agent_thought.tool_input or {}).get("skill_id") or "")
            for agent_thought in data.agent_thoughts
            if agent_thought.tool == "read_skill_file"
        }
        skill_names = {
            str(skill.id): str(skill.display_name or skill.original_name or "")
            for skill in ChatServiceSkill.query.filter(
                ChatServiceSkill.chat_service_id == data.chat_service_id,
                ChatServiceSkill.id.in_(skill_ids),
            ).all()
        } if skill_ids else {}

        return {
            "id": data.id,
            "conversation_id": data.conversation_id,
            "query": data.query,
            "image_urls": data.image_urls,
            "file_urls": data.file_urls,
            "answer": data.answer,
            "total_token_count": data.total_token_count,
            "latency": data.latency,
            "agent_thoughts": [{
                "id": agent_thought.id,
                "position": agent_thought.position,
                "event": agent_thought.event,
                "thought": agent_thought.thought,
                "observation": agent_thought.observation,
                "tool": agent_thought.tool,
                "tool_input": agent_thought.tool_input,
                "skill_usage": (
                    {
                        "status": (
                            "error"
                            if str(agent_thought.observation or "").lstrip().lower().startswith(("error", "错误", "skill 文件"))
                            else ("used" if str(agent_thought.observation or "").strip() else "empty")
                        ),
                        "skill_id": str((agent_thought.tool_input or {}).get("skill_id") or ""),
                        "skill_name": str(
                            (agent_thought.tool_input or {}).get("skill_name")
                            or skill_names.get(str((agent_thought.tool_input or {}).get("skill_id") or ""), "")
                        ),
                        "path": str((agent_thought.tool_input or {}).get("path") or "SKILL.md"),
                    }
                    if agent_thought.tool == "read_skill_file"
                    else {}
                ),
                "latency": agent_thought.latency,
                "created_at": datetime_to_timestamp(agent_thought.created_at),
            } for agent_thought in data.agent_thoughts],
            "created_at": datetime_to_timestamp(data.created_at),
        }

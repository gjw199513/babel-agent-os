#!/usr/bin/env python
# -*- coding: utf-8 -*-
from dataclasses import dataclass
from uuid import UUID

from flask import request
from flask_login import current_user, login_required
from injector import inject
from marshmallow import Schema, fields, pre_dump

from internal.model import ChatServiceSkill
from internal.service import ChatServiceSkillService
from pkg.response import success_json, success_message, validate_error_json


class ChatServiceSkillResp(Schema):
    id = fields.UUID()
    chat_service_id = fields.UUID()
    source_type = fields.String()
    source_asset_id = fields.UUID(allow_none=True)
    source_asset_name = fields.String()
    original_name = fields.String()
    display_name = fields.String()
    description = fields.String()
    source_package_hash = fields.String()
    local_package_hash = fields.String()
    source_status = fields.String()
    enabled = fields.Boolean()
    created_at = fields.Integer()
    updated_at = fields.Integer()

    @pre_dump
    def serialize(self, data: ChatServiceSkill, **kwargs):
        return {
            "id": data.id,
            "chat_service_id": data.chat_service_id,
            "source_type": data.source_type,
            "source_asset_id": data.source_asset_id,
            "source_asset_name": data.source_asset_name,
            "original_name": data.original_name,
            "display_name": data.display_name,
            "description": data.description,
            "source_package_hash": data.source_package_hash,
            "local_package_hash": data.local_package_hash,
            "source_status": data.source_status,
            "enabled": bool(data.enabled),
            "created_at": int(data.created_at.timestamp()) if data.created_at else 0,
            "updated_at": int(data.updated_at.timestamp()) if data.updated_at else 0,
        }


@inject
@dataclass
class ChatServiceSkillHandler:
    chat_service_skill_service: ChatServiceSkillService

    @login_required
    def list(self, chat_service_id: UUID):
        rows = self.chat_service_skill_service.list(chat_service_id, current_user)
        return success_json(ChatServiceSkillResp(many=True).dump(rows))

    @login_required
    def add_from_asset(self, chat_service_id: UUID):
        payload = request.get_json(silent=True) or {}
        try:
            row = self.chat_service_skill_service.add_from_asset(
                chat_service_id, UUID(str(payload.get("skill_id"))), current_user
            )
        except (ValueError, TypeError):
            return validate_error_json({"skill_id": ["Skill 资产 ID 格式错误"]})
        return success_json(ChatServiceSkillResp().dump(row))

    @login_required
    def upload(self, chat_service_id: UUID):
        primary = request.files.get("file")
        if not primary:
            return validate_error_json({"file": ["请上传 SKILL.md、Skill 文件夹或 ZIP 压缩包"]})
        extras = request.files.getlist("files")
        save_to_assets = str(request.form.get("save_to_assets", "false")).lower() in {"1", "true", "yes"}
        row = self.chat_service_skill_service.add_upload(
            chat_service_id,
            primary,
            [item for item in extras if item is not primary],
            current_user,
            display_name=request.form.get("display_name", ""),
            save_to_assets=save_to_assets,
        )
        return success_json(ChatServiceSkillResp().dump(row))

    @login_required
    def remove(self, chat_service_id: UUID, binding_id: UUID):
        self.chat_service_skill_service.remove(chat_service_id, binding_id, current_user)
        return success_message("已移除对话服务 Skill")

    @login_required
    def sync(self, chat_service_id: UUID, binding_id: UUID):
        row = self.chat_service_skill_service.sync(chat_service_id, binding_id, current_user)
        return success_json(ChatServiceSkillResp().dump(row))


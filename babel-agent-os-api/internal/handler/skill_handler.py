#!/usr/bin/env python
# -*- coding: utf-8 -*-
import io
import mimetypes
from dataclasses import dataclass
from uuid import UUID

from flask import request, send_file
from flask_login import current_user, login_required
from injector import inject

from internal.schema.skill_schema import GetSkillsWithPageReq, SkillListResp, SkillResp, SkillVersionResp
from internal.service import SkillService
from pkg.paginator import PageModel
from pkg.response import success_json, success_message, validate_error_json


@inject
@dataclass
class SkillHandler:
    skill_service: SkillService

    @login_required
    def create_skill(self):
        primary = request.files.get("file")
        if not primary:
            return validate_error_json({"file": ["请上传 SKILL.md、Skill 文件夹或 ZIP 压缩包"]})
        extras = request.files.getlist("files")
        run_llm = str(request.form.get("run_llm_scan", "false")).lower() in {"1", "true", "yes"}
        language = request.form.get("language", "zh-CN")
        if run_llm and str(request.form.get("confirm_token_usage", "false")).lower() not in {"1", "true", "yes"}:
            return validate_error_json({"confirm_token_usage": ["LLM 语义分析需要确认 Token 消耗"]})
        skill = self.skill_service.create_from_upload(primary, [x for x in extras if x is not primary], request.form.get("display_name", ""), run_llm, language, current_user)
        return success_json(SkillResp().dump(skill))

    @login_required
    def get_skills(self):
        req = GetSkillsWithPageReq(request.args)
        if not req.validate():
            return validate_error_json(req.errors)
        rows, paginator = self.skill_service.list(req.current_page.data, req.page_size.data, req.search_word.data, req.status.data, current_user)
        return success_json(PageModel(list=SkillListResp(many=True).dump(rows), paginator=paginator))

    @login_required
    def get_skill(self, skill_id: UUID):
        return success_json(SkillResp().dump(self.skill_service.get_detail(skill_id, current_user)))

    @login_required
    def update_skill(self, skill_id: UUID):
        return success_json(SkillResp().dump(self.skill_service.update_metadata(skill_id, request.get_json(silent=True) or {}, current_user)))

    @login_required
    def open_folder(self, skill_id: UUID):
        return success_json(self.skill_service.open_workspace(skill_id, current_user))

    @login_required
    def archive_skill(self, skill_id: UUID):
        detail = self.skill_service.get_detail(skill_id, current_user)
        if getattr(detail, "references", []) and request.args.get("confirm_referenced") != "1":
            return validate_error_json({"confirm_referenced": ["该 Skill 已被对话服务引用，归档后副本仍保留"]})
        self.skill_service.update_metadata(skill_id, {"display_name": self.skill_service.get_detail(skill_id, current_user).display_name}, current_user)
        skill = self.skill_service.get_detail(skill_id, current_user)
        self.skill_service.update(skill, status="archived")
        return success_message("归档 Skill 成功")

    @login_required
    def delete_skill(self, skill_id: UUID):
        payload = request.get_json(silent=True) or {}
        skill = self.skill_service.delete_asset(
            skill_id,
            current_user,
            confirmed=payload.get("confirm_referenced") is True,
        )
        return success_json(SkillResp().dump(skill))

    @login_required
    def save_draft(self, skill_id: UUID):
        payload = request.get_json(silent=True) or {}
        detail = self.skill_service.get_detail(skill_id, current_user)
        if getattr(detail, "references", []) and payload.get("confirm_referenced_update") is not True:
            return validate_error_json({"confirm_referenced_update": ["该 Skill 已被对话服务引用，确认后才会修改源文件"]})
        return success_json(SkillResp().dump(self.skill_service.save_draft(skill_id, payload, current_user)))

    @login_required
    def get_versions(self, skill_id: UUID):
        return success_json(SkillVersionResp(many=True).dump(self.skill_service.versions(skill_id, current_user)))

    @login_required
    def commit_version(self, skill_id: UUID):
        payload = request.get_json(silent=True) or {}
        detail = self.skill_service.get_detail(skill_id, current_user)
        if getattr(detail, "references", []) and payload.get("confirm_referenced_update") is not True:
            return validate_error_json({"confirm_referenced_update": ["该 Skill 已被对话服务引用，确认后才会修改源文件"]})
        return success_json(SkillVersionResp().dump(self.skill_service.commit(skill_id, payload, current_user)))

    @login_required
    def set_default(self, skill_id: UUID, version_id: UUID):
        return success_json(SkillResp().dump(self.skill_service.set_default(skill_id, version_id, current_user)))

    @login_required
    def rollback_version(self, skill_id: UUID, version_id: UUID):
        payload = request.get_json(silent=True) or {}
        if payload.get("confirm_overwrite") is not True:
            return validate_error_json({"confirm_overwrite": ["回退版本会覆盖当前本地文件夹，请先确认"]})
        skill = self.skill_service.rollback_to_version(
            skill_id, version_id, current_user, confirmed=True
        )
        return success_json(SkillResp().dump(skill))

    @login_required
    def diff(self, skill_id: UUID):
        from_id, to_id = request.args.get("from_version_id"), request.args.get("to_version_id")
        if not from_id or not to_id:
            return validate_error_json({"version_id": ["必须提供起始和目标版本"]})
        return success_json(self.skill_service.diff(skill_id, UUID(from_id), UUID(to_id), current_user))

    @login_required
    def scan_static(self, skill_id: UUID):
        return success_json(SkillResp().dump(self.skill_service.run_static_scan(skill_id, current_user)))

    @login_required
    def scan_llm(self, skill_id: UUID):
        payload = request.get_json(silent=True) or {}
        if payload.get("confirm_token_usage") is not True:
            return validate_error_json({"confirm_token_usage": ["LLM 语义分析需要确认 Token 消耗"]})
        return success_json(SkillResp().dump(self.skill_service.run_llm_scan(skill_id, current_user, payload.get("language", "zh-CN"), True)))

    @login_required
    def export_skill(self, skill_id: UUID, version_id: UUID | None = None):
        content, filename = self.skill_service.export_zip(skill_id, current_user, version_id)
        return send_file(io.BytesIO(content), mimetype="application/zip", as_attachment=True, download_name=filename)

    @login_required
    def get_file(self, skill_id: UUID, path: str):
        version_id = request.args.get("version_id")
        content, filename = self.skill_service.get_file(skill_id, path, current_user, UUID(version_id) if version_id else None)
        mimetype = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        return send_file(io.BytesIO(content), mimetype=mimetype, as_attachment=request.args.get("download") == "1", download_name=filename)

#!/usr/bin/env python
# -*- coding: utf-8 -*-
from dataclasses import dataclass
from uuid import UUID

from flask import request
from flask_login import current_user, login_required
from injector import inject

from internal.schema.prompt_schema import (
    CommitPromptVersionReq,
    CreatePromptReq,
    GetPromptDiffReq,
    GetPromptsWithPageReq,
    PromptListResp,
    PromptResp,
    PromptVersionResp,
    SavePromptDraftReq,
    UpdatePromptReq,
)
from internal.service import PromptService
from pkg.paginator import PageModel
from pkg.response import success_json, success_message, validate_error_json


@inject
@dataclass
class PromptHandler:
    prompt_service: PromptService

    @login_required
    def create_prompt(self):
        req = CreatePromptReq()
        if not req.validate():
            return validate_error_json(req.errors)
        prompt = self.prompt_service.create_prompt(req.data, current_user)
        return success_json(PromptResp().dump(prompt))

    @login_required
    def update_prompt(self, prompt_id: UUID):
        req = UpdatePromptReq()
        if not req.validate():
            return validate_error_json(req.errors)
        prompt = self.prompt_service.update_prompt(prompt_id, current_user, req.data)
        return success_json(PromptResp().dump(prompt))

    @login_required
    def archive_prompt(self, prompt_id: UUID):
        self.prompt_service.archive_prompt(prompt_id, current_user)
        return success_message("归档 Prompt 成功")

    @login_required
    def get_prompt(self, prompt_id: UUID):
        prompt = self.prompt_service.get_prompt(prompt_id, current_user)
        return success_json(PromptResp().dump(prompt))

    @login_required
    def get_prompts_with_page(self):
        req = GetPromptsWithPageReq(request.args)
        if not req.validate():
            return validate_error_json(req.errors)
        prompts, paginator = self.prompt_service.get_prompts_with_page(
            req.current_page.data,
            req.page_size.data,
            req.search_word.data,
            req.status.data,
            current_user,
        )
        return success_json(PageModel(list=PromptListResp(many=True).dump(prompts), paginator=paginator))

    @login_required
    def save_draft(self, prompt_id: UUID):
        req = SavePromptDraftReq()
        if not req.validate():
            return validate_error_json(req.errors)
        prompt = self.prompt_service.save_draft(prompt_id, current_user, req.draft_content.data)
        return success_json(PromptResp().dump(prompt))

    @login_required
    def commit_version(self, prompt_id: UUID):
        req = CommitPromptVersionReq()
        if not req.validate():
            return validate_error_json(req.errors)
        version = self.prompt_service.commit_version(prompt_id, current_user, req.data)
        return success_json(PromptVersionResp().dump(version))

    @login_required
    def get_versions(self, prompt_id: UUID):
        versions = self.prompt_service.get_versions(prompt_id, current_user)
        return success_json(PromptVersionResp(many=True).dump(versions))

    @login_required
    def set_default_version(self, prompt_id: UUID, version_id: UUID):
        prompt = self.prompt_service.set_default_version(prompt_id, version_id, current_user)
        return success_json(PromptResp().dump(prompt))

    @login_required
    def diff_versions(self, prompt_id: UUID):
        req = GetPromptDiffReq(request.args)
        if not req.validate():
            return validate_error_json(req.errors)
        diff = self.prompt_service.diff_versions(
            prompt_id,
            UUID(req.from_version_id.data),
            UUID(req.to_version_id.data),
            current_user,
        )
        return success_json(diff)

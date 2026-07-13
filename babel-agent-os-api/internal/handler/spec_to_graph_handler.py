#!/usr/bin/env python
# -*- coding: utf-8 -*-
from dataclasses import dataclass
from typing import cast
from uuid import UUID

from flask import request
from flask_login import current_user, login_required
from injector import inject

from internal.service import SpecToGraphService
from internal.model import Account
from pkg.paginator import PageModel, PaginatorReq
from pkg.response import success_json, validate_error_json


@inject
@dataclass
class SpecToGraphHandler:
    """AgentOS Spec-to-Graph 处理器。"""

    spec_to_graph_service: SpecToGraphService

    def _current_account(self) -> Account:
        return cast(Account, current_user._get_current_object())

    @login_required
    def preflight(self):
        data = request.get_json(force=True, silent=True) or {}
        return success_json(self.spec_to_graph_service.preflight(data, self._current_account()))

    @login_required
    def create_sop_import_session(self):
        data = request.get_json(force=True, silent=True) or {}
        return success_json(
            self.spec_to_graph_service.create_sop_import_session(
                data, self._current_account()
            )
        )

    @login_required
    def import_sop_material(self):
        data = request.get_json(force=True, silent=True) or {}
        return success_json(
            self.spec_to_graph_service.import_sop_material(data, self._current_account())
        )

    @login_required
    def get_sop_import_session(self, session_id: UUID):
        return success_json(
            self.spec_to_graph_service.get_sop_import_session(
                session_id, self._current_account()
            )
        )

    @login_required
    def chat_sop_import_session(self, session_id: UUID):
        data = request.get_json(force=True, silent=True) or {}
        return success_json(
            self.spec_to_graph_service.chat_sop_import_session(
                session_id, data, self._current_account()
            )
        )

    @login_required
    def create_sop_import_preview(self, session_id: UUID):
        return success_json(
            self.spec_to_graph_service.create_sop_import_preview(
                session_id, self._current_account()
            )
        )

    @login_required
    def run_sop_import_experience(self, session_id: UUID):
        data = request.get_json(force=True, silent=True) or {}
        return success_json(
            self.spec_to_graph_service.run_sop_import_experience(
                session_id, data, self._current_account()
            )
        )

    @login_required
    def confirm_sop_import_session(self, session_id: UUID):
        data = request.get_json(force=True, silent=True) or {}
        return success_json(
            self.spec_to_graph_service.confirm_sop_import_session(
                session_id, data, self._current_account()
            )
        )

    @login_required
    def preview(self):
        data = request.get_json(force=True, silent=True) or {}
        return success_json(self.spec_to_graph_service.build_preview(data, self._current_account()))

    @login_required
    def create_preview_task(self):
        data = request.get_json(force=True, silent=True) or {}
        return success_json(self.spec_to_graph_service.create_preview_task(data, self._current_account()))

    @login_required
    def get_preview_task(self, task_id: UUID):
        return success_json(self.spec_to_graph_service.get_preview_task(task_id, self._current_account()))

    @login_required
    def resume_preview_task(self, task_id: UUID):
        return success_json(self.spec_to_graph_service.resume_preview_task(task_id, self._current_account()))

    @login_required
    def revise_preview_task(self, task_id: UUID):
        data = request.get_json(force=True, silent=True) or {}
        return success_json(self.spec_to_graph_service.revise_preview_task(task_id, data, self._current_account()))

    @login_required
    def regenerate_preview_node(self, task_id: UUID, node_id: str):
        data = request.get_json(force=True, silent=True) or {}
        return success_json(
            self.spec_to_graph_service.regenerate_preview_node(
                task_id,
                node_id,
                data,
                self._current_account(),
            )
        )

    @login_required
    def confirm(self):
        data = request.get_json(force=True, silent=True) or {}
        return success_json(self.spec_to_graph_service.confirm_preview(data, self._current_account()))

    @login_required
    def get_asset(self, asset_id: UUID):
        return success_json(self.spec_to_graph_service.get_asset(asset_id, self._current_account()))

    @login_required
    def get_asset_versions(self, asset_id: UUID):
        return success_json(self.spec_to_graph_service.get_asset_versions(asset_id, self._current_account()))

    @login_required
    def get_assets_with_page(self):
        req = PaginatorReq(request.args)
        if not req.validate():
            return validate_error_json(req.errors)
        assets, paginator = self.spec_to_graph_service.get_assets_with_page(
            req,
            self._current_account(),
            request.args.get("search_word", "").strip(),
            request.args.get("status", "").strip(),
        )
        return success_json(PageModel(list=assets, paginator=paginator))

    @login_required
    def get_workflow_asset(self, workflow_id: UUID):
        return success_json(self.spec_to_graph_service.get_workflow_asset(workflow_id, self._current_account()))

#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""HTTP boundary for the code-first project and its fixed HTML demo."""

from dataclasses import dataclass
from typing import cast
from uuid import UUID

from flask import Response, request
from flask_login import current_user, login_required
from injector import inject

from internal.model import Account
from internal.service import CodeFirstProjectService
from pkg.response import success_json


@inject
@dataclass
class CodeFirstProjectHandler:
    code_first_project_service: CodeFirstProjectService

    @staticmethod
    def _current_account() -> Account:
        return cast(Account, current_user._get_current_object())

    @login_required
    def create_project(self):
        data = request.get_json(force=True, silent=True) or {}
        return success_json(self.code_first_project_service.create_project(data, self._current_account()))

    @login_required
    def get_project(self, project_id: UUID):
        return success_json(self.code_first_project_service.get_project(project_id, self._current_account()))

    @login_required
    def send_project_message(self, project_id: UUID):
        data = request.get_json(force=True, silent=True) or {}
        return success_json(
            self.code_first_project_service.send_project_message(
                project_id, data, self._current_account()
            )
        )

    def demo(self, project_id: UUID):
        html = self.code_first_project_service.get_demo_html(
            project_id,
            request.args.get("token", ""),
            request.args.get("api_prefix", ""),
        )
        return Response(html, mimetype="text/html")

    def execute_demo(self, project_id: UUID):
        data = request.get_json(force=True, silent=True) or {}
        return success_json(self.code_first_project_service.execute_demo(project_id, request.args.get("token", ""), data))

    def submit_demo_feedback(self, project_id: UUID):
        data = request.get_json(force=True, silent=True) or {}
        return success_json(self.code_first_project_service.submit_feedback(project_id, request.args.get("token", ""), data))

    @login_required
    def confirm_project(self, project_id: UUID):
        data = request.get_json(force=True, silent=True) or {}
        return success_json(self.code_first_project_service.confirm_project(project_id, self._current_account(), data))

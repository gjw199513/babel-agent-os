#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""首页工作台：项目、收藏、跨资产搜索和资产分类接口。"""
from dataclasses import dataclass
from typing import cast
from uuid import UUID

from flask import request
from flask_login import current_user, login_required
from injector import inject

from internal.model import Account
from internal.service import WorkbenchService
from pkg.response import success_json, success_message


@inject
@dataclass
class WorkbenchHandler:
    workbench_service: WorkbenchService

    @login_required
    def list_projects(self):
        return success_json(self.workbench_service.list_projects(cast(Account, current_user)))

    @login_required
    def create_project(self):
        return success_json(self.workbench_service.create_project(
            cast(Account, current_user), request.get_json(silent=True) or {}
        ))

    @login_required
    def get_project(self, project_id: UUID):
        return success_json(self.workbench_service.get_project(project_id, cast(Account, current_user)))

    @login_required
    def update_project(self, project_id: UUID):
        return success_json(self.workbench_service.update_project(
            project_id, cast(Account, current_user), request.get_json(silent=True) or {}
        ))

    @login_required
    def archive_project(self, project_id: UUID):
        self.workbench_service.archive_project(project_id, cast(Account, current_user))
        return success_message("项目已归档")

    @login_required
    def pin_project(self, project_id: UUID):
        return success_json(self.workbench_service.pin_project(
            project_id, cast(Account, current_user)
        ))

    @login_required
    def replace_project_assets(self, project_id: UUID):
        payload = request.get_json(silent=True) or {}
        references = payload.get("assets", payload.get("references", []))
        return success_json(self.workbench_service.replace_project_assets(
            project_id, cast(Account, current_user), references if isinstance(references, list) else []
        ))

    @login_required
    def search_assets(self):
        return success_json(self.workbench_service.search_assets(
            cast(Account, current_user),
            search_word=request.args.get("search_word", ""),
            asset_type=request.args.get("asset_type", ""),
            limit=request.args.get("limit", 200, type=int),
        ))

    @login_required
    def list_favorites(self):
        return success_json(self.workbench_service.list_favorites(cast(Account, current_user)))

    @login_required
    def set_favorite(self, asset_type: str, asset_id: UUID):
        payload = request.get_json(silent=True) or {}
        pinned = bool(payload.get("pinned", payload.get("favorite", True)))
        return success_json(self.workbench_service.set_favorite(
            cast(Account, current_user), asset_type, asset_id, pinned
        ))

    @login_required
    def delete_favorite(self, asset_type: str, asset_id: UUID):
        return success_json(self.workbench_service.remove_favorite(
            cast(Account, current_user), asset_type, asset_id
        ))

    @login_required
    def list_categories(self, asset_type: str):
        return success_json(self.workbench_service.list_categories(cast(Account, current_user), asset_type))

    @login_required
    def create_category(self, asset_type: str):
        return success_json(self.workbench_service.create_category(
            cast(Account, current_user), asset_type, request.get_json(silent=True) or {}
        ))

    @login_required
    def update_category(self, category_id: UUID):
        return success_json(self.workbench_service.update_category(
            category_id, cast(Account, current_user), request.get_json(silent=True) or {}
        ))

    @login_required
    def delete_category(self, category_id: UUID):
        self.workbench_service.delete_category(category_id, cast(Account, current_user))
        return success_message("分类已删除")

    @login_required
    def replace_category_assets(self, category_id: UUID):
        payload = request.get_json(silent=True) or {}
        assets = payload.get("assets", payload.get("asset_ids", []))
        return success_json(self.workbench_service.replace_category_assets(
            category_id, cast(Account, current_user), assets if isinstance(assets, list) else []
        ))

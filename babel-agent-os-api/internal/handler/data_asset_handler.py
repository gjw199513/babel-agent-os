#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""用户数据资产 HTTP 接口。"""
from dataclasses import dataclass
from typing import cast
from uuid import UUID

from flask import request
from flask_login import current_user, login_required
from injector import inject

from internal.model import Account
from internal.service import DataAssetService
from pkg.response import success_json, success_message


@inject
@dataclass
class DataAssetHandler:
    data_asset_service: DataAssetService

    @login_required
    def list_assets(self):
        return success_json(self.data_asset_service.list_assets(cast(Account, current_user)))

    @login_required
    def append_rows(self):
        payload = request.get_json(silent=True) or {}
        account = cast(Account, current_user)
        return success_json(self.data_asset_service.append_rows(
            account,
            payload.get("table_name", ""),
            payload.get("schema"),
            payload.get("rows", []),
            self._uuid_or_none(payload.get("source_workflow_id")),
            self._uuid_or_none(payload.get("source_run_id")),
            str(payload.get("idempotency_key") or ""),
        ))

    @login_required
    def get_asset(self, asset_id: UUID):
        asset = self.data_asset_service.get_asset(asset_id, cast(Account, current_user))
        return success_json(self.data_asset_service._asset_dict(asset))

    @login_required
    def get_rows(self, asset_id: UUID):
        return success_json(self.data_asset_service.get_rows(
            asset_id, cast(Account, current_user), request.args.get("current_page", 1, type=int), request.args.get("page_size", 20, type=int)
        ))

    @login_required
    def get_references(self, asset_id: UUID):
        return success_json(self.data_asset_service.get_references(
            asset_id, cast(Account, current_user), request.args.get("field_name", "")
        ))

    @login_required
    def create_row(self, asset_id: UUID):
        asset = self.data_asset_service.get_asset(asset_id, cast(Account, current_user))
        return success_json(self.data_asset_service.create_row(asset.id, cast(Account, current_user), request.get_json(silent=True) or {}))

    @login_required
    def update_row(self, asset_id: UUID, row_id: str):
        payload = request.get_json(silent=True) or {}
        return success_json(self.data_asset_service.update_row(
            asset_id, row_id, cast(Account, current_user), payload.get("data", payload), payload.get("version")
        ))

    @login_required
    def delete_row(self, asset_id: UUID, row_id: str):
        payload = request.get_json(silent=True) or {}
        self.data_asset_service.delete_row(asset_id, row_id, cast(Account, current_user), payload.get("version"))
        return success_message("删除数据记录成功")

    @login_required
    def add_field(self, asset_id: UUID):
        return success_json(self.data_asset_service.add_field(asset_id, cast(Account, current_user), request.get_json(silent=True) or {}))

    @login_required
    def rename_field(self, asset_id: UUID, field_name: str):
        payload = request.get_json(silent=True) or {}
        return success_json(self.data_asset_service.rename_field(asset_id, field_name, str(payload.get("name") or ""), cast(Account, current_user)))

    @login_required
    def delete_field(self, asset_id: UUID, field_name: str):
        return success_json(self.data_asset_service.delete_field(asset_id, field_name, cast(Account, current_user)))

    @staticmethod
    def _uuid_or_none(value):
        if not value:
            return None
        try:
            return UUID(str(value))
        except ValueError:
            return None

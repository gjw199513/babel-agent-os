#!/usr/bin/env python
# pyright: reportArgumentType=false
# -*- coding: utf-8 -*-
from dataclasses import dataclass
from uuid import UUID

from flask import request
from flask_login import current_user, login_required
from injector import inject

from internal.schema.user_configuration_schema import (
    CreateUserConfigurationProfileReq,
    UpdateUserConfigurationProfileReq,
    UserConfigurationProfileResp,
    UserConfigurationTemplateResp,
)
from internal.service import UserConfigurationService
from pkg.response import success_json, success_message, validate_error_json


@inject
@dataclass
class UserConfigurationHandler:
    """User-facing endpoint: only account-editable configuration is returned."""

    user_configuration_service: UserConfigurationService

    @login_required
    def list_templates(self):
        templates = [
            self.user_configuration_service.dump_template(template)
            for template in self.user_configuration_service.list_templates()
        ]
        # Hidden system settings, such as the per-user file root, are never a
        # user configuration surface.
        templates = [
            {**item, "fields": [
                field for field in item["fields"]
                if field["visibility"] != "hidden" and field["editable_scope"] == "account"
            ]}
            for item in templates
        ]
        templates = [item for item in templates if item["fields"]]
        return success_json(UserConfigurationTemplateResp(many=True).dump(templates))

    @login_required
    def list_profiles(self):
        namespace = request.args.get("namespace", "")
        profiles = [
            self.user_configuration_service.dump_profile(profile)
            for profile in self.user_configuration_service.list_profiles(current_user, namespace)
        ]
        return success_json(UserConfigurationProfileResp(many=True).dump(profiles))

    @login_required
    def create_profile(self):
        req = CreateUserConfigurationProfileReq()
        if not req.validate():
            return validate_error_json(req.errors)
        profile = self.user_configuration_service.create_profile(
            current_user,
            namespace=req.namespace.data,
            display_name=req.display_name.data,
            values=req.values.data or {},
            enabled=req.enabled.data,
        )
        return success_json(UserConfigurationProfileResp().dump(self.user_configuration_service.dump_profile(profile)))

    @login_required
    def update_profile(self, profile_id: UUID):
        req = UpdateUserConfigurationProfileReq()
        if not req.validate():
            return validate_error_json(req.errors)
        profile = self.user_configuration_service.update_profile(
            profile_id,
            current_user,
            display_name=req.display_name.data,
            enabled=req.enabled.data,
            values=req.values.data or {},
        )
        return success_json(UserConfigurationProfileResp().dump(self.user_configuration_service.dump_profile(profile)))

    @login_required
    def delete_profile(self, profile_id: UUID):
        self.user_configuration_service.delete_profile(profile_id, current_user)
        return success_message("删除用户配置成功")

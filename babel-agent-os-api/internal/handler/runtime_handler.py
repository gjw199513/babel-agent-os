#!/usr/bin/env python
# -*- coding: utf-8 -*-
from dataclasses import dataclass
from uuid import UUID

from flask import request
from flask_login import current_user, login_required
from injector import inject

from internal.schema.runtime_schema import (
    CreateUserRuntimeConfigReq,
    GetBootstrapStatusResp,
    GetUserRuntimeConfigResp,
    UpdateUserRuntimeConfigReq,
)
from internal.service import RuntimeService
from pkg.response import success_json, success_message, validate_error_json


@inject
@dataclass
class RuntimeHandler:
    """运行状态与用户运行配置处理器。"""

    runtime_service: RuntimeService

    def get_bootstrap_status(self):
        resp = GetBootstrapStatusResp()
        return success_json(resp.dump(self.runtime_service.get_bootstrap_status()))

    @login_required
    def get_user_runtime_configs(self):
        config_type = request.args.get("config_type", "")
        configs = self.runtime_service.get_user_runtime_configs(current_user, config_type)
        resp = GetUserRuntimeConfigResp(many=True)
        return success_json(resp.dump(configs))

    @login_required
    def create_user_runtime_config(self):
        req = CreateUserRuntimeConfigReq()
        if not req.validate():
            return validate_error_json(req.errors)

        config = self.runtime_service.create_user_runtime_config(
            current_user,
            config_type=req.config_type.data,
            display_name=req.display_name.data,
            url=req.url.data,
            api_key=req.api_key.data,
            model_name=req.model_name.data,
            extra=req.extra.data,
        )
        resp = GetUserRuntimeConfigResp()
        return success_json(resp.dump(config))

    @login_required
    def update_user_runtime_config(self, config_id: UUID):
        req = UpdateUserRuntimeConfigReq()
        if not req.validate():
            return validate_error_json(req.errors)

        config = self.runtime_service.update_user_runtime_config(
            config_id,
            current_user,
            config_type=req.config_type.data,
            display_name=req.display_name.data,
            url=req.url.data,
            api_key=req.api_key.data,
            model_name=req.model_name.data,
            extra=req.extra.data,
        )
        resp = GetUserRuntimeConfigResp()
        return success_json(resp.dump(config))

    @login_required
    def delete_user_runtime_config(self, config_id: UUID):
        self.runtime_service.delete_user_runtime_config(config_id, current_user)
        return success_message("删除运行配置成功")

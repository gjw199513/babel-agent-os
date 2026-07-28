#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Unified local package redemption/import API."""

import base64
import binascii
import os
import platform
import sys
from dataclasses import dataclass
from uuid import UUID

import requests
from flask import request
from flask_login import current_user, login_required
from injector import inject

from internal.exception import FailException, ValidateErrorException
from internal.service import InstallationIdentityService, OfficialPackageService
from pkg.response import success_json, validate_error_json


@inject
@dataclass
class OfficialPackageHandler:
    official_package_service: OfficialPackageService
    installation_identity_service: InstallationIdentityService

    @login_required
    def import_package(self):
        upload = request.files.get("file")
        if upload is None or not upload.filename:
            return validate_error_json({"file": ["请上传 .babelpkg 官方资源包"]})
        if not upload.filename.lower().endswith(".babelpkg"):
            return validate_error_json({"file": ["官方资源包必须使用 .babelpkg 后缀"]})
        return success_json(self.official_package_service.install_bytes(upload.read(), current_user.id))

    @login_required
    def redeem(self):
        body = request.get_json(silent=True) or {}
        code = str(body.get("redeem_code") or body.get("code") or "").strip()
        if not code or len(code) > 180:
            return validate_error_json({"redeem_code": ["请输入有效兑换码"]})
        content_base64 = body.get("content_base64")
        recovery_token = str(body.get("recovery_token") or body.get("recoveryToken") or "") or None
        if content_base64:
            try:
                payload = base64.b64decode(str(content_base64), validate=True)
            except (ValueError, binascii.Error) as exc:
                raise ValidateErrorException("兑换结果中的官方包内容无效") from exc
        else:
            endpoint = os.getenv("BABEL_AGENT_OS_ENTITLEMENT_API_URL", "").strip()
            if not endpoint:
                raise FailException("尚未配置官网兑换服务地址")
            try:
                challenge_endpoint = os.getenv("BABEL_AGENT_OS_ENTITLEMENT_CHALLENGE_API_URL", "").strip()
                if not challenge_endpoint:
                    challenge_endpoint = endpoint.rsplit("/", 1)[0] + "/redeem/challenge" if endpoint.rstrip("/").endswith("/api/redeem") else endpoint.rstrip("/") + "/challenge"
                client_version = os.getenv("BABEL_AGENT_OS_CLIENT_VERSION", "1.0.0")
                os_name = {"darwin": "darwin", "linux": "linux", "win32": "windows"}.get(sys.platform, sys.platform)
                arch = platform.machine()
                claim_token = str(body.get("claim_token") or self.installation_identity_service.read_secret("claim", code) or "") or None
                challenge_response = requests.post(challenge_endpoint, json={"code": code}, timeout=(10, 15))
                challenge_response.raise_for_status()
                challenge_result = challenge_response.json()
                installation = None
                if challenge_result.get("requiresInstallationIdentity"):
                    identity = self.installation_identity_service.get_or_create()
                    installation = {
                        **identity.public_payload(),
                        "challenge": challenge_result.get("challenge"),
                        "client_version": client_version,
                        "os": os_name,
                        "arch": arch,
                    }
                    installation["proof"] = identity.proof(str(challenge_result.get("challenge") or ""), code=code, client_version=client_version, os_name=os_name, arch=arch)
                response = requests.post(
                    endpoint,
                    json={"code": code, "claimToken": claim_token, "recoveryToken": recovery_token, "installation": installation},
                    timeout=(10, 60),
                )
                response.raise_for_status()
                result = response.json()
                content_base64 = result.get("contentBase64")
                if not content_base64:
                    raise ValueError("missing contentBase64")
                payload = base64.b64decode(str(content_base64), validate=True)
                if result.get("claimToken"):
                    self.installation_identity_service.write_secret("claim", code, str(result["claimToken"]))
                if result.get("recoveryToken"):
                    recovery_token = str(result["recoveryToken"])
                    self.installation_identity_service.write_secret("recovery", result.get("packageId") or code, recovery_token)
            except (requests.RequestException, ValueError, binascii.Error) as exc:
                raise FailException("官网兑换失败，请检查兑换码或网络连接") from exc
        return success_json(self.official_package_service.install_bytes(payload, current_user.id, recovery_token=recovery_token))

    @login_required
    def recover(self):
        body = request.get_json(silent=True) or {}
        recovery_token = str(body.get("recovery_token") or "").strip()
        if not recovery_token:
            return validate_error_json({"recovery_token": ["恢复令牌不能为空"]})
        endpoint = os.getenv("BABEL_AGENT_OS_ENTITLEMENT_API_URL", "").strip()
        if not endpoint:
            raise FailException("尚未配置官网兑换服务地址")
        recovery_endpoint = endpoint.rsplit("/", 1)[0] + "/redeem/recover" if endpoint.rstrip("/").endswith("/api/redeem") else endpoint.rstrip("/") + "/recover"
        try:
            identity = self.installation_identity_service.get_or_create()
            client_version = os.getenv("BABEL_AGENT_OS_CLIENT_VERSION", "1.0.0")
            os_name = {"darwin": "darwin", "linux": "linux", "win32": "windows"}.get(sys.platform, sys.platform)
            arch = platform.machine()
            installation = {**identity.public_payload(), "client_version": client_version, "os": os_name, "arch": arch}
            response = requests.post(recovery_endpoint, json={"recoveryToken": recovery_token, "installation": installation}, timeout=(10, 60))
            response.raise_for_status()
            result = response.json()
            payload = base64.b64decode(str(result.get("contentBase64") or ""), validate=True)
        except (requests.RequestException, ValueError, binascii.Error) as exc:
            raise FailException("官方包恢复失败，请检查恢复令牌") from exc
        return success_json(self.official_package_service.install_bytes(payload, current_user.id, recovery_token=recovery_token))

    @login_required
    def list_installed(self):
        return success_json(self.official_package_service.list_installed(current_user.id))

    @login_required
    def authorize(self, package_install_id: UUID):
        return success_json(self.official_package_service.assert_can_execute(package_install_id, current_user.id))

    @login_required
    def components(self, package_install_id: UUID):
        return success_json(self.official_package_service.list_components(package_install_id, current_user.id))

#!/usr/bin/env python
# pyright: reportCallIssue=false, reportAttributeAccessIssue=false, reportArgumentType=false, reportGeneralTypeIssues=false, reportOperatorIssue=false
# -*- coding: utf-8 -*-
"""Schema-driven, account-scoped runtime configuration."""

import base64
import hashlib
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import UUID

from cryptography.fernet import Fernet, InvalidToken
from flask import current_app
from injector import inject
from sqlalchemy import desc

from internal.exception import ForbiddenException, NotFoundException, ValidateErrorException
from internal.model import (
    Account,
    ConfigurationFieldDefinition,
    ConfigurationTemplate,
    SystemConfigurationValue,
    UserConfigurationProfile,
    UserConfigurationValue,
)
from pkg.sqlalchemy import SQLAlchemy
from .base_service import BaseService


LOCAL_FILES_NAMESPACE = "local_files"
LOCAL_FILES_TEMPLATE_VERSION = 1


@inject
@dataclass
class UserConfigurationService(BaseService):
    """Manages reusable configuration schemas and user-owned key/value data."""

    db: SQLAlchemy

    def ensure_local_files_template(self) -> ConfigurationTemplate:
        template = self.db.session.query(ConfigurationTemplate).filter(
            ConfigurationTemplate.namespace == LOCAL_FILES_NAMESPACE,
            ConfigurationTemplate.version == LOCAL_FILES_TEMPLATE_VERSION,
        ).one_or_none()
        if template is None:
            with self.db.auto_commit():
                template = ConfigurationTemplate(
                    namespace=LOCAL_FILES_NAMESPACE,
                    version=LOCAL_FILES_TEMPLATE_VERSION,
                    display_name="本地文件工作区",
                    description="定义本机文件工具和生成文件按用户分目录保存的基础路径。系统会自动追加 accounts/<用户ID>。",
                    documentation_url="",
                    owner_type="builtin_tool",
                    owner_key="local_files",
                )
                self.db.session.add(template)

        definition = self.db.session.query(ConfigurationFieldDefinition).filter(
            ConfigurationFieldDefinition.template_id == template.id,
            ConfigurationFieldDefinition.field_key == "base_directory",
        ).one_or_none()
        if definition is None:
            with self.db.auto_commit():
                self.db.session.add(ConfigurationFieldDefinition(
                    template_id=template.id,
                    field_key="base_directory",
                    display_name="文件基础目录",
                    description="系统初始化路径。系统会在该目录下按 accounts/<用户ID> 分开保存文件。",
                    value_type="string",
                    input_type="directory",
                    required=True,
                    sensitive=False,
                    default_value={"value": self._default_local_files_base_directory()},
                    validation={"must_be_absolute_path": True, "visibility": "hidden", "editable_scope": "system"},
                    placeholder="例如：/Users/your-name/Babel Agent OS-data",
                    sort_order=10,
                ))
        self._ensure_local_files_system_value()
        return template

    def list_templates(self) -> list[ConfigurationTemplate]:
        self.ensure_local_files_template()
        return self.db.session.query(ConfigurationTemplate).filter(
            ConfigurationTemplate.status == "active",
        ).order_by(ConfigurationTemplate.namespace, desc(ConfigurationTemplate.version)).all()

    def list_fields(self, template_id: UUID) -> list[ConfigurationFieldDefinition]:
        return self.db.session.query(ConfigurationFieldDefinition).filter(
            ConfigurationFieldDefinition.template_id == template_id,
        ).order_by(ConfigurationFieldDefinition.sort_order, ConfigurationFieldDefinition.field_key).all()

    def get_template(self, namespace: str, version: int | None = None) -> ConfigurationTemplate:
        self.ensure_local_files_template()
        query = self.db.session.query(ConfigurationTemplate).filter(
            ConfigurationTemplate.namespace == namespace,
            ConfigurationTemplate.status == "active",
        )
        if version is not None:
            query = query.filter(ConfigurationTemplate.version == version)
        template = query.order_by(desc(ConfigurationTemplate.version)).first()
        if template is None:
            raise NotFoundException("配置模板不存在")
        return template

    def list_profiles(self, account: Account, namespace: str = "") -> list[UserConfigurationProfile]:
        self.ensure_local_files_template()
        query = self.db.session.query(UserConfigurationProfile).filter(
            UserConfigurationProfile.account_id == account.id,
        )
        if namespace:
            template = self.get_template(namespace)
            query = query.filter(UserConfigurationProfile.template_id == template.id)
        return query.order_by(desc(UserConfigurationProfile.updated_at)).all()

    def get_profile(self, profile_id: UUID, account: Account) -> UserConfigurationProfile:
        profile = self.db.session.query(UserConfigurationProfile).filter(
            UserConfigurationProfile.id == profile_id,
            UserConfigurationProfile.account_id == account.id,
        ).one_or_none()
        if profile is None:
            raise ForbiddenException("用户配置不存在或无权限")
        return profile

    def resolve_profile_values(
            self,
            profile_id: UUID | str,
            account_id: UUID,
            namespace: str = "",
    ) -> dict[str, Any]:
        """Resolve one named profile into execution-only credential values.

        The caller must provide the owning account. Sensitive values are
        decrypted here, at the execution boundary, and are never serialized
        back into workflow or frontend configuration.
        """
        try:
            profile_uuid = UUID(str(profile_id))
        except (TypeError, ValueError) as exc:
            raise ValidateErrorException("插件配置档案 ID 无效") from exc
        profile = self.db.session.query(UserConfigurationProfile).filter(
            UserConfigurationProfile.id == profile_uuid,
            UserConfigurationProfile.account_id == account_id,
            UserConfigurationProfile.enabled.is_(True),
        ).one_or_none()
        if profile is None:
            raise ForbiddenException("插件配置档案不存在或无权限")
        template = self.db.session.get(ConfigurationTemplate, profile.template_id)
        if template is None or (namespace and template.namespace != namespace):
            raise ValidateErrorException("插件配置档案与当前插件不匹配")
        values = {
            item.field_key: item
            for item in self.db.session.query(UserConfigurationValue).filter(
                UserConfigurationValue.profile_id == profile.id,
                UserConfigurationValue.account_id == account_id,
            ).all()
        }
        resolved: dict[str, Any] = {}
        missing: list[str] = []
        for field in self.list_fields(template.id):
            row = values.get(field.field_key)
            if row is not None:
                value = self._decrypt(row.encrypted_value) if row.sensitive else dict(row.value or {}).get("value", "")
            else:
                value = dict(field.default_value or {}).get("value", "")
            if field.required and (value is None or value == ""):
                missing.append(field.display_name)
            resolved[field.field_key] = value
        if missing:
            raise ValidateErrorException(f"插件配置档案缺少必填项：{', '.join(missing)}")
        return resolved

    def create_profile(
            self,
            account: Account,
            namespace: str,
            display_name: str,
            values: dict[str, Any] | None = None,
            enabled: bool = True,
    ) -> UserConfigurationProfile:
        template = self.get_template(namespace)
        fields = self.list_fields(template.id)
        editable_fields = self._account_editable_fields(fields)
        if not editable_fields:
            raise ForbiddenException("该配置由系统初始化维护，用户不能创建或修改")
        normalized_values = self._validate_values(editable_fields, values or {}, creating=True)
        with self.db.auto_commit():
            profile = UserConfigurationProfile(
                account_id=account.id,
                template_id=template.id,
                template_version=template.version,
                display_name=display_name.strip(),
                enabled=enabled,
            )
            self.db.session.add(profile)
            self.db.session.flush()
            self._upsert_values(account.id, profile.id, fields, normalized_values)
        return profile

    def update_profile(
            self,
            profile_id: UUID,
            account: Account,
            display_name: str | None = None,
            enabled: bool | None = None,
            values: dict[str, Any] | None = None,
    ) -> UserConfigurationProfile:
        profile = self.get_profile(profile_id, account)
        fields = self.list_fields(profile.template_id)
        editable_fields = self._account_editable_fields(fields)
        normalized_values = self._validate_values(editable_fields, values or {}, creating=False)
        with self.db.auto_commit():
            if display_name is not None:
                profile.display_name = display_name.strip()
            if enabled is not None:
                profile.enabled = enabled
            self._upsert_values(account.id, profile.id, fields, normalized_values)
        return profile

    def delete_profile(self, profile_id: UUID, account: Account) -> UserConfigurationProfile:
        profile = self.get_profile(profile_id, account)
        with self.db.auto_commit():
            self.db.session.query(UserConfigurationValue).filter(
                UserConfigurationValue.profile_id == profile.id,
                UserConfigurationValue.account_id == account.id,
            ).delete(synchronize_session=False)
            self.db.session.delete(profile)
        return profile

    def dump_template(self, template: ConfigurationTemplate) -> dict[str, Any]:
        return {
            "id": str(template.id),
            "namespace": template.namespace,
            "version": template.version,
            "display_name": template.display_name,
            "description": template.description,
            "documentation_url": template.documentation_url,
            "owner_type": template.owner_type,
            "owner_key": template.owner_key,
            "fields": [self._dump_field(field) for field in self.list_fields(template.id)],
        }

    def dump_profile(self, profile: UserConfigurationProfile) -> dict[str, Any]:
        template = self.db.session.get(ConfigurationTemplate, profile.template_id)
        fields = self.list_fields(profile.template_id)
        values = {
            item.field_key: item
            for item in self.db.session.query(UserConfigurationValue).filter(
                UserConfigurationValue.profile_id == profile.id,
                UserConfigurationValue.account_id == profile.account_id,
            ).all()
        }
        return {
            "id": str(profile.id),
            "namespace": template.namespace if template else "",
            "template_id": str(profile.template_id),
            "template_version": profile.template_version,
            "display_name": profile.display_name,
            "enabled": profile.enabled,
            "values": {
                field.field_key: self._dump_value(values.get(field.field_key), field)
                for field in fields
            },
        }

    def resolve_local_files_workspace(self, account_id: UUID) -> Path:
        """Return the dedicated workspace ``<base>/accounts/<account_id>``."""
        base = self.get_local_files_base_directory()
        return (base / "accounts" / str(account_id)).resolve()

    def get_local_files_base_directory(self) -> Path:
        """Read the hidden system setting; regular user profiles never override it."""
        self.ensure_local_files_template()
        system_value = self.db.session.query(SystemConfigurationValue).filter(
            SystemConfigurationValue.namespace == LOCAL_FILES_NAMESPACE,
            SystemConfigurationValue.config_key == "base_directory",
        ).one_or_none()
        base_directory = str(dict(system_value.value or {}).get("value", "")).strip() if system_value else ""

        if not base_directory:
            raise ValidateErrorException("本地文件系统初始化配置缺失")
        base = Path(base_directory).expanduser()
        if not base.is_absolute():
            raise ValidateErrorException("本地文件系统初始化配置必须是绝对路径")
        return base.resolve()

    def _ensure_local_files_system_value(self) -> None:
        """Seed one hidden database value. It is intentionally absent from user APIs."""
        value = self.db.session.query(SystemConfigurationValue).filter(
            SystemConfigurationValue.namespace == LOCAL_FILES_NAMESPACE,
            SystemConfigurationValue.config_key == "base_directory",
        ).one_or_none()
        if value is not None:
            return
        with self.db.auto_commit():
            self.db.session.add(SystemConfigurationValue(
                namespace=LOCAL_FILES_NAMESPACE,
                config_key="base_directory",
                value={"value": self._default_local_files_base_directory()},
            ))

    @staticmethod
    def _default_local_files_base_directory() -> str:
        try:
            return str(Path(current_app.config["BABEL_AGENT_OS_LOCAL_FILES_DIR"]).resolve())
        except RuntimeError:
            return str(Path(os.getenv("BABEL_AGENT_OS_LOCAL_FILES_DIR") or "./storage/local/files").expanduser().resolve())

    def _validate_values(
            self,
            fields: list[ConfigurationFieldDefinition],
            values: dict[str, Any],
            *,
            creating: bool,
    ) -> dict[str, Any]:
        known = {field.field_key: field for field in fields}
        unknown = set(values) - set(known)
        if unknown:
            raise ValidateErrorException(f"未知配置项：{', '.join(sorted(unknown))}")
        if creating:
            missing = [field.display_name for field in fields if field.required and field.field_key not in values]
            if missing:
                raise ValidateErrorException(f"缺少必填配置：{', '.join(missing)}")
        for key, value in values.items():
            field = known[key]
            if field.value_type == "string" and not isinstance(value, str):
                raise ValidateErrorException(f"配置项 {field.display_name} 必须是文本")
            if field.validation.get("must_be_absolute_path") and value:
                if not Path(str(value)).expanduser().is_absolute():
                    raise ValidateErrorException(f"配置项 {field.display_name} 必须是绝对路径")
        return values

    @staticmethod
    def _account_editable_fields(fields: list[ConfigurationFieldDefinition]) -> list[ConfigurationFieldDefinition]:
        return [
            field for field in fields
            if (field.validation or {}).get("visibility", "user") != "hidden"
            and (field.validation or {}).get("editable_scope", "account") == "account"
        ]

    def _upsert_values(
            self,
            account_id: UUID,
            profile_id: UUID,
            fields: list[ConfigurationFieldDefinition],
            values: dict[str, Any],
    ) -> None:
        definitions = {field.field_key: field for field in fields}
        for key, raw_value in values.items():
            field = definitions[key]
            row = self.db.session.query(UserConfigurationValue).filter(
                UserConfigurationValue.profile_id == profile_id,
                UserConfigurationValue.field_key == key,
            ).one_or_none()
            sensitive = bool(field.sensitive)
            value = {} if sensitive else {"value": raw_value}
            encrypted_value = self._encrypt(str(raw_value)) if sensitive else ""
            if row is None:
                self.db.session.add(UserConfigurationValue(
                    account_id=account_id,
                    profile_id=profile_id,
                    field_key=key,
                    value=value,
                    encrypted_value=encrypted_value,
                    sensitive=sensitive,
                ))
            else:
                row.value = value
                row.encrypted_value = encrypted_value
                row.sensitive = sensitive

    def _get_value(self, profile_id: UUID, account_id: UUID, field_key: str) -> Any:
        query = self.db.session.query(UserConfigurationValue).filter(
            UserConfigurationValue.profile_id == profile_id,
            UserConfigurationValue.field_key == field_key,
        )
        query = query.filter(UserConfigurationValue.account_id == account_id)
        row = query.one_or_none()
        if row is None:
            return ""
        if row.sensitive:
            return self._decrypt(row.encrypted_value)
        return dict(row.value or {}).get("value", "")

    @staticmethod
    def _dump_field(field: ConfigurationFieldDefinition) -> dict[str, Any]:
        return {
            "key": field.field_key,
            "display_name": field.display_name,
            "description": field.description,
            "value_type": field.value_type,
            "input_type": field.input_type,
            "required": field.required,
            "sensitive": field.sensitive,
            "visibility": str((field.validation or {}).get("visibility", "user")),
            "editable_scope": str((field.validation or {}).get("editable_scope", "account")),
            "default_value": field.default_value or {},
            "validation": field.validation or {},
            "placeholder": field.placeholder,
        }

    def _dump_value(self, row: UserConfigurationValue | None, field: ConfigurationFieldDefinition) -> dict[str, Any]:
        if row is None:
            return {"value": dict(field.default_value or {}).get("value", ""), "masked": False}
        if row.sensitive:
            return {"value": "********", "masked": True}
        return {"value": dict(row.value or {}).get("value", ""), "masked": False}

    @staticmethod
    def _fernet() -> Fernet:
        source = os.getenv("BABEL_AGENT_OS_CONFIG_ENCRYPTION_KEY") or os.getenv("JWT_SECRET_KEY")
        if not source:
            raise ValidateErrorException("未配置 BABEL_AGENT_OS_CONFIG_ENCRYPTION_KEY 或 JWT_SECRET_KEY，无法保存敏感配置")
        key = base64.urlsafe_b64encode(hashlib.sha256(source.encode("utf-8")).digest())
        return Fernet(key)

    def _encrypt(self, value: str) -> str:
        return self._fernet().encrypt(value.encode("utf-8")).decode("utf-8")

    def _decrypt(self, value: str) -> str:
        try:
            return self._fernet().decrypt(value.encode("utf-8")).decode("utf-8")
        except (InvalidToken, ValueError) as exc:
            raise ValidateErrorException("敏感配置无法解密，请重新保存") from exc

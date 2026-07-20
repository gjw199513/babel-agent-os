#!/usr/bin/env python
# -*- coding: utf-8 -*-
import json
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from flask import current_app
from injector import inject
from sqlalchemy import desc

from internal.core.language_model.entities.model_entity import SUPPORTED_CHAT_MODEL_PROVIDER_STYLES
from internal.exception import FailException, ForbiddenException, ValidateErrorException
from internal.model import Account, Dataset, LocalBootstrapState, UserRuntimeConfig
from internal.runtime import RuntimeProfile
from pkg.sqlalchemy import SQLAlchemy
from .base_service import BaseService


LOCAL_REGISTRATION_KEY = "local_registration_completed"


@inject
@dataclass
class RuntimeService(BaseService):
    """运行状态与用户运行配置服务。"""

    db: SQLAlchemy

    def is_local_profile(self) -> bool:
        return current_app.config.get("BABEL_AGENT_OS_PROFILE") == RuntimeProfile.LOCAL.value

    def get_bootstrap_status(self) -> dict:
        local = self.is_local_profile()
        if local:
            self._ensure_local_account_lock_from_legacy_state()
        account_exists = self.db.session.query(Account.id).limit(1).first() is not None
        state = self._get_local_registration_state()
        account_id = self._get_configured_local_account_id()
        registration_locked = bool(local and (account_id or account_exists or state is not None))
        registered_account = self.get_local_registered_account() if registration_locked else None
        return {
            "profile": current_app.config.get("BABEL_AGENT_OS_PROFILE", RuntimeProfile.LOCAL.value),
            "local": local,
            "registration_available": not registration_locked,
            "registration_locked": registration_locked,
            "registered_account": _dump_registered_account(registered_account),
        }

    def assert_local_registration_available(self) -> None:
        if not self.is_local_profile():
            return

        status = self.get_bootstrap_status()
        if status["registration_locked"]:
            account = status.get("registered_account") or {}
            account_name = account.get("name") or account.get("email") or "已注册账号"
            raise FailException(f"本地版已完成首次注册，请使用账号 {account_name} 登录", {
                "registered_account": account,
            })

    def mark_local_registration_completed(self, account_id: UUID | None = None) -> None:
        if not self.is_local_profile():
            return

        state = self._get_local_registration_state()
        value = str(account_id) if account_id else "true"
        if account_id:
            self._write_local_account_lock(str(account_id))
        with self.db.auto_commit():
            if state is None:
                state = LocalBootstrapState(key=LOCAL_REGISTRATION_KEY, value=value)
                self.db.session.add(state)
            else:
                state.value = value

    def clear_local_registration_state(self) -> None:
        state = self._get_local_registration_state()
        if state is None:
            return
        self.delete(state)

    def get_user_runtime_config(self, config_id: UUID, account: Account) -> UserRuntimeConfig:
        self.assert_local_registered_account(account)
        config = self.get(UserRuntimeConfig, config_id)
        if not config or config.account_id != account.id:
            raise ForbiddenException("运行配置不存在或无权限")
        return config

    def get_user_runtime_configs(self, account: Account, config_type: str = "") -> list[UserRuntimeConfig]:
        self.assert_local_registered_account(account)
        query = self.db.session.query(UserRuntimeConfig).filter(
            UserRuntimeConfig.account_id == account.id,
        )
        if config_type:
            query = query.filter(UserRuntimeConfig.config_type == config_type)
        return query.order_by(desc("updated_at")).all()

    def create_user_runtime_config(
            self,
            account: Account,
            config_type: str,
            display_name: str,
            url: str = "",
            api_key: str = "",
            model_name: str = "",
            extra: dict | None = None,
    ) -> UserRuntimeConfig:
        self.assert_local_registered_account(account)
        self._validate_chat_model_provider_style(config_type, extra)
        return self.create(
            UserRuntimeConfig,
            account_id=account.id,
            config_type=config_type,
            display_name=display_name,
            url=url or "",
            api_key=api_key or "",
            model_name=model_name or "",
            extra=extra or {},
        )

    def update_user_runtime_config(
            self,
            config_id: UUID,
            account: Account,
            **kwargs,
    ) -> UserRuntimeConfig:
        config = self.get_user_runtime_config(config_id, account)
        previous_config_type = config.config_type
        config_type = kwargs.get("config_type") or ""
        extra = kwargs.get("extra") or {}
        self._validate_chat_model_provider_style(config_type, extra)
        data = {
            "config_type": config_type,
            "display_name": kwargs.get("display_name") or "",
            "url": kwargs.get("url") or "",
            "model_name": kwargs.get("model_name") or "",
            "extra": extra,
        }
        if kwargs.get("api_key") is not None:
            api_key = kwargs.get("api_key") or ""
            if api_key != self._mask_secret(config.api_key or ""):
                data["api_key"] = api_key
        self.update(config, **data)
        if previous_config_type == "embedding" or data["config_type"] == "embedding":
            self._mark_embedding_indexes_stale(account.id)
        return config

    @staticmethod
    def _validate_chat_model_provider_style(config_type: str, extra: dict | None) -> None:
        if config_type != "chat_model":
            return
        provider_style = str((extra or {}).get("provider_style") or "openai").lower()
        if provider_style not in SUPPORTED_CHAT_MODEL_PROVIDER_STYLES:
            raise ValidateErrorException(
                "聊天模型仅支持 OpenAI、Anthropic、Gemini 和 Ollama"
            )
        if (extra or {}).get("tool_call") is False:
            raise ValidateErrorException("聊天模型必须支持原生 function calling")

    @classmethod
    def _mask_secret(cls, value: str) -> str:
        if not value:
            return ""
        if len(value) <= 8:
            return "*" * len(value)
        return f"{value[:4]}{'*' * 8}{value[-4:]}"

    def delete_user_runtime_config(self, config_id: UUID, account: Account) -> UserRuntimeConfig:
        config = self.get_user_runtime_config(config_id, account)
        self.delete(config)
        if config.config_type == "embedding":
            self._mark_embedding_indexes_stale(account.id)
        return config

    def _mark_embedding_indexes_stale(self, account_id: UUID) -> None:
        """Make an embedding switch explicit instead of serving mixed vectors."""
        self.db.session.query(Dataset).filter(
            Dataset.account_id == account_id,
            Dataset.embedding_fingerprint != "",
        ).update({"embedding_reindex_required": True}, synchronize_session=False)

    def delete_runtime_configs_by_account_id(self, account_id: UUID) -> int:
        configs = self.db.session.query(UserRuntimeConfig).filter(
            UserRuntimeConfig.account_id == account_id,
        ).all()
        with self.db.auto_commit():
            for config in configs:
                self.db.session.delete(config)
        return len(configs)

    def assert_local_registered_account(self, account: Account) -> None:
        if not self.is_local_profile():
            return

        registered_account = self.get_local_registered_account()
        if registered_account.id == account.id:
            return

        raise ForbiddenException("本地账号状态异常，请重新登录")

    def get_local_registered_account(self) -> Account:
        if not self.is_local_profile():
            account = self.db.session.query(Account).order_by(desc(Account.created_at)).first()
            if account:
                return account
            raise FailException("账号状态异常，请重新登录")

        self._ensure_local_account_lock_from_legacy_state()
        account_id = self._get_configured_local_account_id()
        if not account_id:
            raise FailException("本地账号状态异常，请重新登录")

        try:
            account = self.get(Account, UUID(account_id))
        except ValueError:
            raise FailException("本地账号状态异常，请重新登录")

        if not account:
            raise FailException("本地账号状态异常，请重新登录")
        return account

    def _get_configured_local_account_id(self) -> str:
        account_id = str(current_app.config.get("BABEL_AGENT_OS_LOCAL_ACCOUNT_ID") or "").strip()
        if account_id:
            return account_id

        path = self._local_account_lock_path()
        if not path.exists():
            return ""
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            raise FailException("本地账号状态异常，请重新登录")
        return str(data.get("account_id") or "").strip()

    def _ensure_local_account_lock_from_legacy_state(self) -> None:
        """兼容旧本地库：只在锁定文件缺失且状态表能精确指向账号时迁移一次。"""
        if current_app.config.get("BABEL_AGENT_OS_LOCAL_ACCOUNT_ID") or self._local_account_lock_path().exists():
            return

        state = self._get_local_registration_state()
        if not state or not state.value or state.value == "true":
            return

        try:
            account_id = UUID(str(state.value))
        except ValueError:
            return

        account = self.get(Account, account_id)
        if not account:
            return

        self._write_local_account_lock(str(account.id))

    def _write_local_account_lock(self, account_id: str) -> None:
        path = self._local_account_lock_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"account_id": account_id}, ensure_ascii=False, indent=2), encoding="utf-8")

    def _local_account_lock_path(self) -> Path:
        return Path(current_app.config.get("BABEL_AGENT_OS_LOCAL_ACCOUNT_FILE")).expanduser()

    def _get_local_registration_state(self) -> LocalBootstrapState | None:
        return self.db.session.query(LocalBootstrapState).filter(
            LocalBootstrapState.key == LOCAL_REGISTRATION_KEY,
        ).one_or_none()


def _dump_registered_account(account: Account | None) -> dict:
    if not account:
        return {}
    return {
        "id": str(account.id),
        "name": account.name,
        "email": account.email,
    }

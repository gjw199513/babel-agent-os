#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2025/2/21 16:23
@Author  : Open Source Contributors
@File    : platform_service.py
"""
from dataclasses import dataclass
import os
from typing import Any
from uuid import UUID

from injector import inject
from internal.entity.platform_entity import ChannelConfigStatus, WechatConfigStatus
from internal.exception import ValidateErrorException

from internal.entity.chat_service_entity import ChatServiceStatus
from internal.model import Account, ChatServiceChannelConfig, WechatConfig
from internal.schema.platform_schema import UpdateWechatConfigReq
from pkg.sqlalchemy import SQLAlchemy
from .chat_service_service import ChatServiceService
from .base_service import BaseService
from .platform_channel_factory import ChannelAdapterFactory


@inject
@dataclass
class PlatformService(BaseService):
    """第三方平台服务"""
    db: SQLAlchemy
    chat_service_service: ChatServiceService

    def __post_init__(self) -> None:
        self.channel_adapter_factory = ChannelAdapterFactory()

    def get_wechat_config(self, chat_service_id: UUID, account: Account) -> WechatConfig:
        """根据传递的对话式服务 ID+账号获取微信发布配置"""
        # 1.获取应用信息并校验权限
        app = self.chat_service_service.get_chat_service(chat_service_id, account)

        # 2.获取对话式服务的微信配置信息
        return app.wechat_config

    def update_wechat_config(self, chat_service_id: UUID, req: UpdateWechatConfigReq, account: Account) -> WechatConfig:
        """根据传递的对话式服务 ID+账号+配置信息更新对话式服务的微信发布配置"""
        # 1.获取应用信息并校验权限
        app = self.chat_service_service.get_chat_service(chat_service_id, account)
        self.chat_service_service.ensure_chat_service_not_referenced(app.id, "修改发布渠道")

        # 2.根据传递的请求判断chat_service_id/app_secret/token是否齐全并计算状态
        status = WechatConfigStatus.UNCONFIGURED
        if req.wechat_app_id.data and req.wechat_app_secret.data and req.wechat_token.data:
            status = WechatConfigStatus.CONFIGURED

        # 3.根据对话式服务的发布状态修正状态数据
        if app.status == ChatServiceStatus.DRAFT and status == WechatConfigStatus.CONFIGURED:
            status = WechatConfigStatus.UNCONFIGURED

        # 4.更新对话式服务微信配置信息
        wechat_config = app.wechat_config
        self.update(wechat_config, **{
            "wechat_app_id": req.wechat_app_id.data,
            "wechat_app_secret": req.wechat_app_secret.data,
            "wechat_token": req.wechat_token.data,
            "status": status,
        })

        return wechat_config

    def get_channels(self, chat_service_id: UUID, account: Account) -> list[dict[str, Any]]:
        """获取应用所有发布渠道配置"""
        app = self.chat_service_service.get_chat_service(chat_service_id, account)
        records = {
            config.channel_key: config
            for config in self.db.session.query(ChatServiceChannelConfig).filter(
                ChatServiceChannelConfig.chat_service_id == app.id,
            ).all()
        }
        channels = []
        for adapter in self.channel_adapter_factory.list():
            if adapter.channel_key == "wechat_official":
                channels.append(self._dump_wechat_channel(app))
                continue

            record = records.get(adapter.channel_key)
            channels.append(self._dump_channel(app.id, adapter.channel_key, record))
        return channels

    def get_channel_config(self, chat_service_id: UUID, channel_key: str, account: Account) -> dict[str, Any]:
        """获取单个发布渠道配置"""
        app = self.chat_service_service.get_chat_service(chat_service_id, account)
        if channel_key == "wechat_official":
            return self._dump_wechat_channel(app, include_config=True)

        record = self._get_or_create_channel_config(app, channel_key)
        return self._dump_channel(app.id, channel_key, record, include_config=True)

    def update_channel_config(
        self,
        chat_service_id: UUID,
        channel_key: str,
        payload: dict[str, Any],
        account: Account,
    ) -> dict[str, Any]:
        """更新单个发布渠道配置"""
        app = self.chat_service_service.get_chat_service(chat_service_id, account)
        self.chat_service_service.ensure_chat_service_not_referenced(app.id, "修改发布渠道")
        config = payload.get("config", {})
        enabled = bool(payload.get("enabled", False))

        if channel_key == "wechat_official":
            return self._update_wechat_channel_config(app, config, enabled)

        adapter = self.channel_adapter_factory.get(channel_key)
        record = self._get_or_create_channel_config(app, channel_key)
        merged_config = self._merge_masked_config(record.config or {}, config)
        status = adapter.compute_status(merged_config, app.status == ChatServiceStatus.PUBLISHED, enabled)
        if status == ChannelConfigStatus.UNCONFIGURED:
            enabled = False
        if app.status != ChatServiceStatus.PUBLISHED:
            enabled = False

        self.update(record, **{
            "config": merged_config,
            "status": status,
            "enabled": enabled,
            "capabilities": adapter.capabilities,
            "last_error": "",
        })
        return self._dump_channel(app.id, channel_key, record, include_config=True)

    def set_channel_enabled(
        self,
        chat_service_id: UUID,
        channel_key: str,
        enabled: bool,
        account: Account,
    ) -> dict[str, Any]:
        """启用/停用发布渠道"""
        app = self.chat_service_service.get_chat_service(chat_service_id, account)
        self.chat_service_service.ensure_chat_service_not_referenced(app.id, "切换发布渠道状态")
        if app.status != ChatServiceStatus.PUBLISHED and enabled:
            raise ValidateErrorException("应用未发布，无法启用发布渠道")

        if channel_key == "wechat_official":
            config = app.wechat_config
            if enabled and config.status != WechatConfigStatus.CONFIGURED:
                raise ValidateErrorException("渠道配置不完整，无法启用")
            record = self._get_or_create_channel_config(app, channel_key)
            self.update(record, **{
                "enabled": enabled,
                "status": ChannelConfigStatus.ENABLED if enabled else ChannelConfigStatus.DISABLED,
                "last_error": "",
            })
            return self._dump_wechat_channel(app, include_config=True)

        adapter = self.channel_adapter_factory.get(channel_key)
        record = self._get_or_create_channel_config(app, channel_key)
        adapter.validate_config(record.config or {})
        self.update(record, **{
            "enabled": enabled,
            "status": ChannelConfigStatus.ENABLED if enabled else ChannelConfigStatus.DISABLED,
            "last_error": "",
        })
        return self._dump_channel(app.id, channel_key, record, include_config=True)

    def test_channel_config(self, chat_service_id: UUID, channel_key: str, account: Account) -> dict[str, Any]:
        """测试发布渠道配置字段完整性"""
        app = self.chat_service_service.get_chat_service(chat_service_id, account)
        if channel_key == "wechat_official":
            config = app.wechat_config
            adapter = self.channel_adapter_factory.get(channel_key)
            return adapter.test_connection({
                "app_id": config.wechat_app_id,
                "app_secret": config.wechat_app_secret,
                "token": config.wechat_token,
            }, app.status == ChatServiceStatus.PUBLISHED)

        adapter = self.channel_adapter_factory.get(channel_key)
        record = self._get_or_create_channel_config(app, channel_key)
        return adapter.test_connection(record.config or {}, app.status == ChatServiceStatus.PUBLISHED)

    def get_callback_config(self, chat_service_id: UUID, channel_key: str) -> dict[str, Any]:
        """获取渠道回调所需配置，不做账号登录校验"""
        adapter = self.channel_adapter_factory.get(channel_key)
        record = self.db.session.query(ChatServiceChannelConfig).filter(
            ChatServiceChannelConfig.chat_service_id == chat_service_id,
            ChatServiceChannelConfig.channel_key == channel_key,
        ).one_or_none()
        return {"adapter": adapter, "config": record.config if record else {}, "record": record}

    def _get_or_create_channel_config(self, app, channel_key: str) -> ChatServiceChannelConfig:
        adapter = self.channel_adapter_factory.get(channel_key)
        record = self.db.session.query(ChatServiceChannelConfig).filter(
            ChatServiceChannelConfig.chat_service_id == app.id,
            ChatServiceChannelConfig.channel_key == channel_key,
        ).one_or_none()
        if not record:
            record = self.create(ChatServiceChannelConfig, **{
                "chat_service_id": app.id,
                "channel_key": channel_key,
                "account_id": app.account_id,
                "config": {},
                "status": ChannelConfigStatus.UNCONFIGURED,
                "enabled": False,
                "capabilities": adapter.capabilities,
                "last_error": "",
            })
        return record

    def _dump_channel(
        self,
        chat_service_id: UUID,
        channel_key: str,
        record: ChatServiceChannelConfig | None,
        include_config: bool = False,
    ) -> dict[str, Any]:
        adapter = self.channel_adapter_factory.get(channel_key)
        data = adapter.get_metadata(chat_service_id)
        data.update({
            "status": record.status if record else ChannelConfigStatus.UNCONFIGURED,
            "enabled": bool(record.enabled) if record else False,
            "last_error": record.last_error if record else "",
            "updated_at": int(record.updated_at.timestamp()) if record else 0,
            "created_at": int(record.created_at.timestamp()) if record else 0,
        })
        if include_config:
            data["config"] = adapter.mask_config(record.config if record else {})
        return data

    def _dump_wechat_channel(self, app, include_config: bool = False) -> dict[str, Any]:
        adapter = self.channel_adapter_factory.get("wechat_official")
        config = app.wechat_config
        data = adapter.get_metadata(app.id)
        data.update({
            "callback_url": f"{os.getenv('SERVICE_API_PREFIX', '')}/wechat/{str(app.id)}",
            "ip": os.getenv("SERVICE_IP", ""),
            "status": self._get_wechat_channel_status(app, config),
            "enabled": self._is_wechat_channel_enabled(app, config),
            "last_error": "",
            "updated_at": int(config.updated_at.timestamp()),
            "created_at": int(config.created_at.timestamp()),
        })
        if include_config:
            data["config"] = adapter.mask_config({
                "app_id": config.wechat_app_id,
                "app_secret": config.wechat_app_secret,
                "token": config.wechat_token,
                "encoding_aes_key": "",
            })
        return data

    def _update_wechat_channel_config(self, app, config: dict[str, Any], enabled: bool) -> dict[str, Any]:
        wechat_config = app.wechat_config
        merged_config = self._merge_masked_config({
            "app_id": wechat_config.wechat_app_id,
            "app_secret": wechat_config.wechat_app_secret,
            "token": wechat_config.wechat_token,
        }, config)
        status = WechatConfigStatus.UNCONFIGURED
        if merged_config.get("app_id") and merged_config.get("app_secret") and merged_config.get("token"):
            status = WechatConfigStatus.CONFIGURED
        if app.status == ChatServiceStatus.DRAFT and status == WechatConfigStatus.CONFIGURED:
            status = WechatConfigStatus.UNCONFIGURED
        next_enabled = bool(enabled) and status == WechatConfigStatus.CONFIGURED and app.status == ChatServiceStatus.PUBLISHED
        record = self._get_or_create_channel_config(app, "wechat_official")

        self.update(wechat_config, **{
            "wechat_app_id": merged_config.get("app_id", ""),
            "wechat_app_secret": merged_config.get("app_secret", ""),
            "wechat_token": merged_config.get("token", ""),
            "status": status,
        })
        self.update(record, **{
            "enabled": next_enabled,
            "status": ChannelConfigStatus.ENABLED if next_enabled else ChannelConfigStatus.DISABLED,
            "last_error": "",
        })
        return self._dump_wechat_channel(app, include_config=True)

    def _get_wechat_channel_status(self, app, config: WechatConfig) -> str:
        if config.status != WechatConfigStatus.CONFIGURED:
            return ChannelConfigStatus.UNCONFIGURED
        if app.status != ChatServiceStatus.PUBLISHED:
            return ChannelConfigStatus.CONFIGURED
        return ChannelConfigStatus.ENABLED if self._is_wechat_channel_enabled(app, config) else ChannelConfigStatus.DISABLED

    def _is_wechat_channel_enabled(self, app, config: WechatConfig) -> bool:
        if config.status != WechatConfigStatus.CONFIGURED or app.status != ChatServiceStatus.PUBLISHED:
            return False
        record = self.db.session.query(ChatServiceChannelConfig).filter(
            ChatServiceChannelConfig.chat_service_id == app.id,
            ChatServiceChannelConfig.channel_key == "wechat_official",
        ).one_or_none()
        return True if record is None else bool(record.enabled)

    @staticmethod
    def _merge_masked_config(old_config: dict[str, Any], new_config: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(new_config, dict):
            raise ValidateErrorException("渠道配置必须是对象")
        merged = dict(old_config or {})
        for key, value in new_config.items():
            if isinstance(value, str) and "****" in value and old_config.get(key):
                continue
            merged[key] = value
        return merged

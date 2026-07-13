#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2025/2/21 16:21
@Author  : Open Source Contributors
@File    : platform_handler.py
"""
from dataclasses import dataclass
from uuid import UUID

from flask import Response, jsonify, request
from flask_login import login_required, current_user
from injector import inject
from internal.schema.platform_schema import GetWechatConfigResp, UpdateWechatConfigReq

from internal.service import PlatformService
from pkg.response import success_json, validate_error_json, success_message


@inject
@dataclass
class PlatformHandler:
    """第三方平台处理器"""
    platform_service: PlatformService

    @login_required
    def get_wechat_config(self, chat_service_id: UUID):
        """根据传递的id获取指定对话式服务的微信配置"""
        # 1.调用服务获取对话式服务的微信公众号配置
        wechat_config = self.platform_service.get_wechat_config(chat_service_id, current_user)

        # 2.构建响应并返回
        resp = GetWechatConfigResp()

        return success_json(resp.dump(wechat_config))

    @login_required
    def update_wechat_config(self, chat_service_id: UUID):
        """根据传递的对话式服务 ID更新该对话式服务的微信发布配置"""
        # 1.提取请求并校验
        req = UpdateWechatConfigReq()
        if not req.validate():
            return validate_error_json(req.errors)

        # 2.调用服务并更新对话式服务配置
        self.platform_service.update_wechat_config(chat_service_id, req, current_user)

        return success_message("更新对话式服务微信公众号配置成功")

    @login_required
    def get_channels(self, chat_service_id: UUID):
        """获取对话式服务发布渠道列表"""
        channels = self.platform_service.get_channels(chat_service_id, current_user)
        return success_json(channels)

    @login_required
    def get_channel_config(self, chat_service_id: UUID, channel_key: str):
        """获取应用单个发布渠道配置"""
        channel = self.platform_service.get_channel_config(chat_service_id, channel_key, current_user)
        return success_json(channel)

    @login_required
    def update_channel_config(self, chat_service_id: UUID, channel_key: str):
        """更新对话式服务单个发布渠道配置"""
        payload = request.get_json(force=True, silent=True) or {}
        channel = self.platform_service.update_channel_config(chat_service_id, channel_key, payload, current_user)
        return success_json(channel)

    @login_required
    def enable_channel(self, chat_service_id: UUID, channel_key: str):
        """启用发布渠道"""
        channel = self.platform_service.set_channel_enabled(chat_service_id, channel_key, True, current_user)
        return success_json(channel)

    @login_required
    def disable_channel(self, chat_service_id: UUID, channel_key: str):
        """停用发布渠道"""
        channel = self.platform_service.set_channel_enabled(chat_service_id, channel_key, False, current_user)
        return success_json(channel)

    @login_required
    def test_channel(self, chat_service_id: UUID, channel_key: str):
        """测试发布渠道配置"""
        result = self.platform_service.test_channel_config(chat_service_id, channel_key, current_user)
        return success_json(result)

    def channel_callback(self, chat_service_id: UUID, channel_key: str):
        """发布渠道统一回调入口。

        首版用于平台侧 URL 验证与回调占位，正式消息收发由后续各渠道 adapter 完成。
        """
        data = request.get_json(force=True, silent=True) or {}
        query = request.args

        if channel_key == "whatsapp" and request.method == "GET":
            config = self.platform_service.get_callback_config(chat_service_id, channel_key).get("config", {})
            if query.get("hub.verify_token") == config.get("verify_token"):
                return Response(query.get("hub.challenge", ""), mimetype="text/plain")
            return Response("verify token mismatch", status=403, mimetype="text/plain")

        if channel_key == "slack" and data.get("type") == "url_verification":
            return Response(data.get("challenge", ""), mimetype="text/plain")

        if channel_key == "feishu" and data.get("challenge"):
            return jsonify({"challenge": data.get("challenge")})

        if channel_key == "telegram":
            return success_json({"ok": True})

        return success_json({"received": True, "channel": channel_key})

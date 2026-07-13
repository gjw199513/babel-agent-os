#!/usr/bin/env python
# -*- coding: utf-8 -*-
from __future__ import annotations

"""
@Time    : 2026/7/8 17:10
@Author  : Codex
@File    : platform_channel_factory.py
"""
import os
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from internal.entity.platform_entity import ChannelConfigStatus
from internal.exception import ValidateErrorException


SENSITIVE_FIELD_NAMES = {
    "access_token",
    "account_sid",
    "api_key",
    "app_secret",
    "auth_token",
    "aes_key",
    "bot_token",
    "client_secret",
    "encoding_aes_key",
    "encrypt_key",
    "public_key",
    "refresh_token",
    "service_account_json",
    "secret",
    "secret_token",
    "signing_secret",
    "smtp_password",
    "imap_password",
    "password",
    "token",
    "verification_token",
    "verify_token",
    "webhook_url",
    "webhook_secret",
}


@dataclass(frozen=True)
class ChannelField:
    """渠道配置字段元数据"""
    key: str
    label: str
    placeholder: str = ""
    field_type: str = "text"
    required: bool = True
    sensitive: bool = False
    help_text: str = ""

    def dump(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "label": self.label,
            "placeholder": self.placeholder,
            "type": self.field_type,
            "required": self.required,
            "sensitive": self.sensitive,
            "help_text": self.help_text,
        }


@dataclass(frozen=True)
class ChannelAdapter:
    """发布渠道适配器基类"""
    channel_key: str
    name: str
    description: str
    setup_mode: str
    docs_url: str
    fields: list[ChannelField]
    capabilities: list[str] = field(default_factory=list)
    color: str = "blue"
    callback_required: bool = True

    def get_callback_url(self, chat_service_id: UUID) -> str:
        return f"{os.getenv('SERVICE_API_PREFIX', '')}/channels/{self.channel_key}/{str(chat_service_id)}/callback"

    def get_metadata(self, chat_service_id: UUID) -> dict[str, Any]:
        return {
            "channel_key": self.channel_key,
            "name": self.name,
            "description": self.description,
            "setup_mode": self.setup_mode,
            "docs_url": self.docs_url,
            "fields": [field.dump() for field in self.fields],
            "capabilities": self.capabilities,
            "color": self.color,
            "callback_required": self.callback_required,
            "callback_url": self.get_callback_url(chat_service_id) if self.callback_required else "",
        }

    def validate_config(self, config: dict[str, Any]) -> None:
        if not isinstance(config, dict):
            raise ValidateErrorException("渠道配置必须是对象")

        missing_fields = [
            field.label
            for field in self.fields
            if field.required and not str(config.get(field.key, "")).strip()
        ]
        if missing_fields:
            raise ValidateErrorException(f"缺少必填配置：{'、'.join(missing_fields)}")

    def compute_status(self, config: dict[str, Any], app_is_published: bool, enabled: bool) -> str:
        try:
            self.validate_config(config)
        except ValidateErrorException:
            return ChannelConfigStatus.UNCONFIGURED
        if enabled and app_is_published:
            return ChannelConfigStatus.ENABLED
        if enabled and not app_is_published:
            return ChannelConfigStatus.CONFIGURED
        return ChannelConfigStatus.CONFIGURED

    def mask_config(self, config: dict[str, Any]) -> dict[str, Any]:
        masked: dict[str, Any] = {}
        for key, value in (config or {}).items():
            normalized_key = key.lower()
            is_sensitive = (
                normalized_key in SENSITIVE_FIELD_NAMES
                or any(fragment in normalized_key for fragment in ("token", "secret", "password", "webhook_url"))
            )
            if is_sensitive and value:
                value_str = str(value)
                masked[key] = value_str[:4] + "****" + value_str[-4:] if len(value_str) > 8 else "****"
            else:
                masked[key] = value
        return masked

    def test_connection(self, config: dict[str, Any], app_is_published: bool) -> dict[str, Any]:
        self.validate_config(config)
        if self.callback_required and not app_is_published:
            return {
                "status": "warning",
                "message": "配置字段完整，但应用未发布；发布后外部平台才能回调。",
            }
        return {
            "status": "success",
            "message": "配置字段完整。请继续在平台官网保存回调地址并完成平台侧校验。",
        }


class ChannelAdapterFactory:
    """发布渠道适配器工厂"""

    def __init__(self) -> None:
        self._adapters = {adapter.channel_key: adapter for adapter in self._build_adapters()}

    def get(self, channel_key: str) -> ChannelAdapter:
        adapter = self._adapters.get(channel_key)
        if not adapter:
            raise ValidateErrorException("不支持该发布渠道")
        return adapter

    def list(self) -> list[ChannelAdapter]:
        return list(self._adapters.values())

    @staticmethod
    def _common_acl_fields() -> list[ChannelField]:
        return [
            ChannelField("allowed_users", "允许用户", required=False, placeholder="多个用户 ID 用英文逗号分隔"),
            ChannelField("allowed_groups", "允许群/频道", required=False, placeholder="多个群或频道 ID 用英文逗号分隔"),
            ChannelField("require_mention", "群聊需要 @", field_type="switch", required=False),
        ]

    @staticmethod
    def _sidecar_fields() -> list[ChannelField]:
        return [
            ChannelField("bridge_url", "桥接服务地址", required=False, placeholder="例如 http://127.0.0.1:3000"),
            ChannelField("bridge_token", "桥接服务Token", field_type="password", required=False, sensitive=True),
        ]

    def _build_adapters(self) -> list[ChannelAdapter]:
        bot_acl = self._common_acl_fields()
        return [
            ChannelAdapter(
                channel_key="wechat_official",
                name="微信公众号/微信",
                description="接入微信公众号服务器配置，自动回复用户私聊消息。",
                setup_mode="Webhook",
                docs_url="https://developers.weixin.qq.com/doc/offiaccount/Basic_Information/Access_Overview.html",
                color="green",
                fields=[
                    ChannelField("app_id", "开发者ID(AppID)", placeholder="公众号后台的 AppID"),
                    ChannelField("app_secret", "开发者密码(AppSecret)", field_type="password", sensitive=True),
                    ChannelField("token", "令牌(Token)", field_type="password", sensitive=True),
                    ChannelField("encoding_aes_key", "消息加解密密钥(EncodingAESKey)", field_type="password", required=False, sensitive=True),
                ],
                capabilities=["inbound_text", "outbound_text", "image", "voice", "signature_required", "webhook_required"],
            ),
            ChannelAdapter(
                channel_key="wecom",
                name="企业微信/WeCom",
                description="接入企业微信自建应用或客户联系回调。",
                setup_mode="Webhook",
                docs_url="https://developer.work.weixin.qq.com/document/path/90238",
                color="cyan",
                fields=[
                    ChannelField("corp_id", "企业ID(CorpID)", placeholder="企业微信管理后台的 CorpID"),
                    ChannelField("agent_id", "应用AgentId", placeholder="自建应用 AgentId"),
                    ChannelField("secret", "应用Secret", field_type="password", sensitive=True),
                    ChannelField("token", "回调Token", field_type="password", sensitive=True),
                    ChannelField("encoding_aes_key", "EncodingAESKey", field_type="password", sensitive=True),
                    *bot_acl,
                ],
                capabilities=["inbound_text", "outbound_text", "group_chat", "dm", "signature_required", "webhook_required"],
            ),
            ChannelAdapter(
                channel_key="feishu",
                name="飞书/Lark",
                description="接入飞书开放平台机器人事件订阅。",
                setup_mode="Webhook",
                docs_url="https://open.feishu.cn/document/event-subscription-guide/callback-subscription/step-1-choose-a-subscription-mode/send-callbacks-to-developers-server",
                color="blue",
                fields=[
                    ChannelField("app_id", "App ID", placeholder="飞书应用 App ID"),
                    ChannelField("app_secret", "App Secret", field_type="password", sensitive=True),
                    ChannelField("verification_token", "Verification Token", field_type="password", sensitive=True),
                    ChannelField("encrypt_key", "Encrypt Key", field_type="password", required=False, sensitive=True),
                    *bot_acl,
                ],
                capabilities=["inbound_text", "outbound_text", "group_chat", "dm", "signature_required", "webhook_required"],
            ),
            ChannelAdapter(
                channel_key="dingtalk",
                name="钉钉",
                description="接入钉钉开放平台机器人或企业内部应用事件订阅。",
                setup_mode="Webhook",
                docs_url="https://open.dingtalk.com/document/org/configure-event-subscription",
                color="orange",
                fields=[
                    ChannelField("app_key", "AppKey", placeholder="钉钉应用 AppKey"),
                    ChannelField("app_secret", "AppSecret", field_type="password", sensitive=True),
                    ChannelField("token", "签名Token", field_type="password", sensitive=True),
                    ChannelField("aes_key", "AES Key/EncodingAESKey", field_type="password", sensitive=True),
                    *bot_acl,
                ],
                capabilities=["inbound_text", "outbound_text", "group_chat", "dm", "signature_required", "webhook_required"],
            ),
            ChannelAdapter(
                channel_key="whatsapp",
                name="WhatsApp",
                description="接入 Meta WhatsApp Business Cloud API。",
                setup_mode="Webhook + Cloud API",
                docs_url="https://developers.facebook.com/docs/whatsapp/cloud-api/get-started",
                color="green",
                fields=[
                    ChannelField("access_token", "Access Token", field_type="password", sensitive=True),
                    ChannelField("phone_number_id", "Phone Number ID"),
                    ChannelField("business_account_id", "Business Account ID", required=False),
                    ChannelField("verify_token", "Webhook Verify Token", field_type="password", sensitive=True),
                    ChannelField("app_secret", "App Secret", field_type="password", required=False, sensitive=True),
                    *bot_acl,
                ],
                capabilities=["inbound_text", "outbound_text", "image", "file", "signature_required", "webhook_required"],
            ),
            ChannelAdapter(
                channel_key="discord",
                name="Discord",
                description="接入 Discord Bot，支持服务器频道和私聊。",
                setup_mode="Bot Gateway / Interactions",
                docs_url="https://docs.discord.com/developers/quick-start/getting-started",
                color="purple",
                fields=[
                    ChannelField("application_id", "Application ID"),
                    ChannelField("bot_token", "Bot Token", field_type="password", sensitive=True),
                    ChannelField("public_key", "Public Key", field_type="password", required=False, sensitive=True),
                    *bot_acl,
                ],
                capabilities=["inbound_text", "outbound_text", "group_chat", "dm", "webhook_required"],
            ),
            ChannelAdapter(
                channel_key="telegram",
                name="Telegram",
                description="接入 Telegram Bot API Webhook。",
                setup_mode="Webhook",
                docs_url="https://core.telegram.org/bots/api#setwebhook",
                color="blue",
                fields=[
                    ChannelField("bot_token", "Bot Token", field_type="password", sensitive=True),
                    ChannelField("secret_token", "Webhook Secret Token", field_type="password", required=False, sensitive=True),
                    *bot_acl,
                ],
                capabilities=["inbound_text", "outbound_text", "group_chat", "dm", "webhook_required"],
            ),
            ChannelAdapter(
                channel_key="slack",
                name="Slack",
                description="接入 Slack App Events API。",
                setup_mode="Events API",
                docs_url="https://api.slack.com/apis/http",
                color="magenta",
                fields=[
                    ChannelField("bot_token", "Bot Token", field_type="password", sensitive=True, placeholder="xoxb-..."),
                    ChannelField("signing_secret", "Signing Secret", field_type="password", sensitive=True),
                    ChannelField("app_id", "App ID", required=False),
                    *bot_acl,
                ],
                capabilities=["inbound_text", "outbound_text", "group_chat", "dm", "signature_required", "webhook_required"],
            ),
            ChannelAdapter(
                channel_key="matrix",
                name="Matrix",
                description="接入 Matrix homeserver，支持 Element 等 Matrix 客户端。",
                setup_mode="Client-Server API / Sync",
                docs_url="https://spec.matrix.org/latest/client-server-api/",
                color="green",
                callback_required=False,
                fields=[
                    ChannelField("homeserver_url", "Homeserver URL", placeholder="https://matrix.org 或自建 homeserver"),
                    ChannelField("user_id", "Bot User ID", placeholder="@agent:matrix.org"),
                    ChannelField("access_token", "Access Token", field_type="password", sensitive=True),
                    ChannelField("device_id", "Device ID", required=False),
                    ChannelField("room_ids", "默认房间", required=False, placeholder="多个 room_id 用英文逗号分隔"),
                    ChannelField("enable_e2ee", "启用 E2EE", field_type="switch", required=False),
                    *bot_acl,
                ],
                capabilities=["inbound_text", "outbound_text", "group_chat", "dm", "file", "e2ee_optional"],
            ),
            ChannelAdapter(
                channel_key="mattermost",
                name="Mattermost",
                description="接入 Mattermost Bot 账号，适合自托管团队协作场景。",
                setup_mode="Bot Account / REST API",
                docs_url="https://developers.mattermost.com/integrate/reference/bot-accounts/",
                color="blue",
                callback_required=False,
                fields=[
                    ChannelField("server_url", "Server URL", placeholder="https://mattermost.example.com"),
                    ChannelField("bot_token", "Bot Access Token", field_type="password", sensitive=True),
                    ChannelField("team_name", "Team Name", required=False),
                    ChannelField("default_channel_id", "默认频道ID", required=False),
                    *bot_acl,
                ],
                capabilities=["inbound_text", "outbound_text", "group_chat", "dm", "file"],
            ),
            ChannelAdapter(
                channel_key="teams",
                name="Microsoft Teams",
                description="接入 Microsoft Teams Bot Framework 或 Teams Incoming Webhook。",
                setup_mode="Bot Framework / Incoming Webhook",
                docs_url="https://learn.microsoft.com/en-us/microsoftteams/platform/bots/overview",
                color="purple",
                fields=[
                    ChannelField("microsoft_app_id", "Microsoft App ID"),
                    ChannelField("microsoft_app_password", "Microsoft App Password", field_type="password", sensitive=True),
                    ChannelField("tenant_id", "Tenant ID", required=False),
                    ChannelField("incoming_webhook_url", "Incoming Webhook URL", field_type="password", required=False, sensitive=True),
                    *bot_acl,
                ],
                capabilities=["inbound_text", "outbound_text", "group_chat", "dm", "webhook_required"],
            ),
            ChannelAdapter(
                channel_key="google_chat",
                name="Google Chat",
                description="接入 Google Chat App 或 Space Incoming Webhook。",
                setup_mode="Chat App / Incoming Webhook",
                docs_url="https://developers.google.com/workspace/chat/overview",
                color="blue",
                fields=[
                    ChannelField("project_id", "Google Cloud Project ID"),
                    ChannelField("service_account_json", "Service Account JSON", field_type="password", required=False, sensitive=True),
                    ChannelField("incoming_webhook_url", "Space Webhook URL", field_type="password", required=False, sensitive=True),
                    *bot_acl,
                ],
                capabilities=["inbound_text", "outbound_text", "group_chat", "webhook_required"],
            ),
            ChannelAdapter(
                channel_key="line",
                name="LINE",
                description="接入 LINE Messaging API。",
                setup_mode="Webhook + Messaging API",
                docs_url="https://developers.line.biz/en/docs/messaging-api/receiving-messages/",
                color="green",
                fields=[
                    ChannelField("channel_id", "Channel ID"),
                    ChannelField("channel_secret", "Channel Secret", field_type="password", sensitive=True),
                    ChannelField("channel_access_token", "Channel Access Token", field_type="password", sensitive=True),
                    *bot_acl,
                ],
                capabilities=["inbound_text", "outbound_text", "image", "file", "signature_required", "webhook_required"],
            ),
            ChannelAdapter(
                channel_key="signal",
                name="Signal",
                description="通过 signal-cli 桥接 Signal 消息。",
                setup_mode="signal-cli / JSON-RPC Bridge",
                docs_url="https://github.com/AsamK/signal-cli",
                color="blue",
                callback_required=False,
                fields=[
                    ChannelField("phone_number", "Signal 号码", placeholder="+12025550123"),
                    ChannelField("json_rpc_url", "signal-cli JSON-RPC 地址", placeholder="http://127.0.0.1:8080"),
                    ChannelField("account", "signal-cli Account", required=False),
                    *self._sidecar_fields(),
                    *bot_acl,
                ],
                capabilities=["inbound_text", "outbound_text", "dm", "group_chat", "sidecar_required"],
            ),
            ChannelAdapter(
                channel_key="imessage_bluebubbles",
                name="iMessage/BlueBubbles",
                description="通过 BlueBubbles Server 桥接 iMessage。",
                setup_mode="BlueBubbles Server API",
                docs_url="https://github.com/BlueBubblesApp/bluebubbles-server",
                color="blue",
                fields=[
                    ChannelField("server_url", "BlueBubbles Server URL", placeholder="https://bluebubbles.example.com"),
                    ChannelField("password", "Server Password", field_type="password", sensitive=True),
                    ChannelField("device_id", "Device ID", required=False),
                    *bot_acl,
                ],
                capabilities=["inbound_text", "outbound_text", "dm", "group_chat", "file", "webhook_required", "sidecar_required"],
            ),
            ChannelAdapter(
                channel_key="qqbot",
                name="QQ Bot",
                description="接入 QQ 官方机器人开放平台。",
                setup_mode="Official Bot API / Webhook",
                docs_url="https://q.qq.com/wiki/",
                color="blue",
                fields=[
                    ChannelField("app_id", "AppID"),
                    ChannelField("token", "Token", field_type="password", sensitive=True),
                    ChannelField("app_secret", "AppSecret", field_type="password", sensitive=True),
                    ChannelField("sandbox", "沙箱模式", field_type="switch", required=False),
                    *bot_acl,
                ],
                capabilities=["inbound_text", "outbound_text", "group_chat", "dm", "webhook_required"],
            ),
            ChannelAdapter(
                channel_key="zalo",
                name="Zalo OA",
                description="接入 Zalo Official Account OpenAPI 与 Webhook。",
                setup_mode="Webhook + OA OpenAPI",
                docs_url="https://developers.zalo.me/docs/api/official-account-api-230",
                color="blue",
                fields=[
                    ChannelField("app_id", "App ID"),
                    ChannelField("app_secret", "App Secret", field_type="password", sensitive=True),
                    ChannelField("access_token", "Access Token", field_type="password", sensitive=True),
                    ChannelField("refresh_token", "Refresh Token", field_type="password", required=False, sensitive=True),
                    *bot_acl,
                ],
                capabilities=["inbound_text", "outbound_text", "dm", "webhook_required"],
            ),
            ChannelAdapter(
                channel_key="email",
                name="Email",
                description="通过 IMAP/SMTP 接收和发送邮件消息。",
                setup_mode="IMAP + SMTP",
                docs_url="https://www.rfc-editor.org/rfc/rfc9051.html",
                color="orange",
                callback_required=False,
                fields=[
                    ChannelField("imap_host", "IMAP Host"),
                    ChannelField("imap_port", "IMAP Port", placeholder="993"),
                    ChannelField("imap_username", "IMAP Username"),
                    ChannelField("imap_password", "IMAP Password", field_type="password", sensitive=True),
                    ChannelField("smtp_host", "SMTP Host"),
                    ChannelField("smtp_port", "SMTP Port", placeholder="465 或 587"),
                    ChannelField("smtp_username", "SMTP Username"),
                    ChannelField("smtp_password", "SMTP Password", field_type="password", sensitive=True),
                    ChannelField("from_email", "发件邮箱"),
                    *bot_acl,
                ],
                capabilities=["inbound_text", "outbound_text", "file"],
            ),
            ChannelAdapter(
                channel_key="sms_twilio",
                name="SMS/Twilio",
                description="通过 Twilio Messaging 接入短信或 WhatsApp Sandbox。",
                setup_mode="Webhook + Twilio API",
                docs_url="https://www.twilio.com/docs/messaging/guides/webhook-request",
                color="red",
                fields=[
                    ChannelField("account_sid", "Account SID", field_type="password", sensitive=True),
                    ChannelField("auth_token", "Auth Token", field_type="password", sensitive=True),
                    ChannelField("from_number", "From Number", placeholder="+12025550123"),
                    ChannelField("messaging_service_sid", "Messaging Service SID", required=False),
                    *bot_acl,
                ],
                capabilities=["inbound_text", "outbound_text", "dm", "signature_required", "webhook_required"],
            ),
            ChannelAdapter(
                channel_key="irc",
                name="IRC",
                description="接入 IRC 网络和频道。",
                setup_mode="IRC Bot Connection",
                docs_url="https://modern.ircdocs.horse/",
                color="gray",
                callback_required=False,
                fields=[
                    ChannelField("server", "IRC Server"),
                    ChannelField("port", "Port", placeholder="6697"),
                    ChannelField("nickname", "Nickname"),
                    ChannelField("password", "Server/NickServ Password", field_type="password", required=False, sensitive=True),
                    ChannelField("channels", "Channels", placeholder="#general,#ops"),
                    ChannelField("use_tls", "使用 TLS", field_type="switch", required=False),
                    *bot_acl,
                ],
                capabilities=["inbound_text", "outbound_text", "group_chat"],
            ),
            ChannelAdapter(
                channel_key="ntfy",
                name="ntfy",
                description="接入 ntfy HTTP pub-sub 通知主题。",
                setup_mode="HTTP Pub/Sub",
                docs_url="https://docs.ntfy.sh/publish/",
                color="green",
                callback_required=False,
                fields=[
                    ChannelField("server_url", "ntfy Server URL", placeholder="https://ntfy.sh"),
                    ChannelField("topic", "Topic"),
                    ChannelField("access_token", "Access Token", field_type="password", required=False, sensitive=True),
                    *bot_acl,
                ],
                capabilities=["inbound_text", "outbound_text", "notification"],
            ),
            ChannelAdapter(
                channel_key="simplex",
                name="SimpleX Chat",
                description="通过 SimpleX Chat bot API/CLI 桥接私密消息。",
                setup_mode="SimpleX Bot API / CLI Bridge",
                docs_url="https://simplex.chat/docs/simplex.html",
                color="green",
                callback_required=False,
                fields=[
                    ChannelField("cli_ws_url", "SimpleX CLI WebSocket URL", placeholder="ws://127.0.0.1:5225"),
                    ChannelField("profile", "Bot Profile", required=False),
                    ChannelField("contact_link", "Contact Link", required=False),
                    *self._sidecar_fields(),
                    *bot_acl,
                ],
                capabilities=["inbound_text", "outbound_text", "dm", "group_chat", "sidecar_required"],
            ),
            ChannelAdapter(
                channel_key="homeassistant",
                name="Home Assistant",
                description="接入 Home Assistant Conversation/API，用于智能家居场景。",
                setup_mode="REST API / Conversation",
                docs_url="https://developers.home-assistant.io/docs/api/rest/",
                color="cyan",
                callback_required=False,
                fields=[
                    ChannelField("base_url", "Home Assistant URL", placeholder="https://ha.example.com"),
                    ChannelField("access_token", "Long-Lived Access Token", field_type="password", sensitive=True),
                    ChannelField("conversation_agent_id", "Conversation Agent ID", required=False),
                    *bot_acl,
                ],
                capabilities=["outbound_text", "actions", "sidecar_optional"],
            ),
            ChannelAdapter(
                channel_key="generic_webhook",
                name="通用 Webhook",
                description="给自定义渠道、第三方自动化平台或内部系统预留标准 HTTP 回调入口。",
                setup_mode="Webhook",
                docs_url="https://developer.mozilla.org/en-US/docs/Web/HTTP/Methods/POST",
                color="gray",
                fields=[
                    ChannelField("secret_token", "Webhook Secret Token", field_type="password", required=False, sensitive=True),
                    ChannelField("signature_header", "签名 Header", required=False, placeholder="X-Signature"),
                    ChannelField("source_name", "来源名称", required=False),
                    *bot_acl,
                ],
                capabilities=["inbound_text", "outbound_text", "webhook_required"],
            ),
            ChannelAdapter(
                channel_key="yuanbao",
                name="腾讯元宝/Yuanbao",
                description="通过浏览器或社区桥接方式接入腾讯元宝会话；缺少稳定官方 Bot API 时用于占位管理。",
                setup_mode="Browser / Community Bridge",
                docs_url="https://yuanbao.tencent.com/",
                color="blue",
                callback_required=False,
                fields=[
                    ChannelField("bridge_url", "桥接服务地址", placeholder="http://127.0.0.1:3000"),
                    ChannelField("bridge_token", "桥接服务Token", field_type="password", required=False, sensitive=True),
                    ChannelField("profile_name", "会话/Profile", required=False),
                    *bot_acl,
                ],
                capabilities=["inbound_text", "outbound_text", "sidecar_required", "experimental"],
            ),
        ]

#!/usr/bin/env python
# -*- coding: utf-8 -*-
from uuid import uuid4

from internal.model import ChatServiceChannelConfig
from pkg.response import HttpCode


def _create_chat_service(client) -> str:
    resp = client.post("/chat-services", json={
        "name": f"pytest channel service {uuid4().hex[:8]}",
        "icon": "https://example.com/icon.png",
        "description": "pytest app channel config",
    })
    assert resp.status_code == 200
    assert resp.json["code"] == HttpCode.SUCCESS
    return resp.json["data"]["id"]


def test_publish_channel_config_lifecycle(db, client):
    chat_service_id = _create_chat_service(client)

    list_resp = client.get(f"/platform/{chat_service_id}/channels")
    assert list_resp.status_code == 200
    assert list_resp.json["code"] == HttpCode.SUCCESS
    channel_keys = {item["channel_key"] for item in list_resp.json["data"]}
    assert {
        "wechat_official", "feishu", "dingtalk", "wecom",
        "whatsapp", "discord", "telegram", "slack",
        "matrix", "mattermost", "teams", "google_chat", "line",
        "signal", "imessage_bluebubbles", "qqbot", "zalo",
        "email", "sms_twilio", "irc", "ntfy", "simplex",
        "homeassistant", "generic_webhook", "yuanbao",
    } <= channel_keys

    save_resp = client.post(f"/platform/{chat_service_id}/channels/telegram/config", json={
        "enabled": True,
        "config": {
            "bot_token": "123456789:pytest-secret-token",
            "secret_token": "pytest-webhook-secret",
            "allowed_users": "10001,10002",
            "allowed_groups": "",
            "require_mention": True,
        },
    })
    assert save_resp.status_code == 200
    assert save_resp.json["code"] == HttpCode.SUCCESS
    saved = save_resp.json["data"]
    assert saved["status"] == "configured"
    assert saved["enabled"] is False
    assert "****" in saved["config"]["bot_token"]
    assert "****" in saved["config"]["secret_token"]

    enable_draft_resp = client.post(f"/platform/{chat_service_id}/channels/telegram/enable")
    assert enable_draft_resp.status_code == 200
    assert enable_draft_resp.json["code"] == HttpCode.VALIDATE_ERROR

    publish_resp = client.post(f"/chat-services/{chat_service_id}/publish")
    assert publish_resp.status_code == 200
    assert publish_resp.json["code"] == HttpCode.SUCCESS

    enable_resp = client.post(f"/platform/{chat_service_id}/channels/telegram/enable")
    assert enable_resp.status_code == 200
    assert enable_resp.json["code"] == HttpCode.SUCCESS
    assert enable_resp.json["data"]["status"] == "enabled"
    assert enable_resp.json["data"]["enabled"] is True

    masked_update_resp = client.post(f"/platform/{chat_service_id}/channels/telegram/config", json={
        "enabled": True,
        "config": {
            "bot_token": enable_resp.json["data"]["config"]["bot_token"],
            "secret_token": enable_resp.json["data"]["config"]["secret_token"],
            "allowed_users": "10003",
            "allowed_groups": "",
            "require_mention": False,
        },
    })
    assert masked_update_resp.status_code == 200
    assert masked_update_resp.json["code"] == HttpCode.SUCCESS

    db.session.expire_all()
    record = db.session.query(ChatServiceChannelConfig).filter(
        ChatServiceChannelConfig.chat_service_id == chat_service_id,
        ChatServiceChannelConfig.channel_key == "telegram",
    ).one()
    assert record.config["bot_token"] == "123456789:pytest-secret-token"
    assert record.config["secret_token"] == "pytest-webhook-secret"
    assert record.config["allowed_users"] == "10003"

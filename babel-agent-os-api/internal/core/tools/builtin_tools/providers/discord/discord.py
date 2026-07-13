#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/3/31 22:00
@Author  : Open Source Contributors
@File    : discord.py
"""
from typing import Any, Dict, List, Optional, Union

import httpx
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class DiscordWebhookInput(BaseModel):
    """Discord Webhook工具输入参数"""
    webhook_url: str = Field(description="Discord Webhook URL，以'https://discord.com/api/webhooks/'开头")
    content: str = Field(description="消息内容")
    username: Optional[str] = Field(default=None, description="发送消息时显示的用户名")
    avatar_url: Optional[str] = Field(default=None, description="发送消息时使用的头像URL")


class DiscordWebhookTool(BaseTool):
    """Discord Webhook工具"""
    name: str = "discord_webhook"
    description: str = "一个通过Webhook在Discord上发送消息的工具"
    args_schema: type[BaseModel] = DiscordWebhookInput

    def _run(
        self,
        webhook_url: str,
        content: str,
        username: Optional[str] = None,
        avatar_url: Optional[str] = None
    ) -> str:
        """运行Discord Webhook工具"""
        # 验证参数
        if not content:
            return "请提供消息内容"

        if not webhook_url.startswith("https://discord.com/api/webhooks/"):
            return f"无效的webhook_url {webhook_url}，不是有效的Discord webhook URL"

        # 设置请求头
        headers = {
            "Content-Type": "application/json",
        }

        # 构建请求payload
        payload = {
            "username": username or "AI Assistant",
            "content": content,
            "avatar_url": avatar_url,
        }

        try:
            # 发送请求
            response = httpx.post(webhook_url, headers=headers, json=payload)

            # 检查响应
            if response.is_success:
                return "消息发送成功"
            else:
                return f"消息发送失败，状态码：{response.status_code}，响应：{response.text}"

        except Exception as e:
            return f"通过webhook发送消息失败: {str(e)}"


@add_attribute("args_schema", DiscordWebhookInput)
def discord_webhook(**kwargs) -> BaseTool:
    """返回Discord Webhook工具"""
    return DiscordWebhookTool()

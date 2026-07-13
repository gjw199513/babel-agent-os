#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/4/1 10:46
@Author  : Open Source Contributors
@File    : send_message.py
"""
from typing import Any, Optional

from pydantic import BaseModel, Field, model_validator
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class SendMessageArgsSchema(BaseModel):
    message: str = Field(description="要发送的消息内容")
    to_number: str = Field(description="收件人的电话号码。WhatsApp消息前缀为'whatsapp:'，例如，\"whatsapp:+1234567890\"")


class TwilioAPIWrapper(BaseModel):
    """使用Twilio的消息客户端"""

    client: Any = None  #: :meta private:
    account_sid: Optional[str] = None
    """Twilio账户字符串标识符"""
    auth_token: Optional[str] = None
    """Twilio认证令牌"""
    from_number: Optional[str] = None
    """Twilio电话号码，用于发送消息"""

    @model_validator(mode="after")
    def validate_environment(self):
        """验证API密钥和Python包是否存在于环境中"""
        try:
            from twilio.rest import Client
        except ImportError:
            raise ImportError("无法导入twilio Python包。请使用`pip install twilio`安装它。")

        if self.account_sid and self.auth_token:
            self.client = Client(self.account_sid, self.auth_token)
        return self

    def run(self, body: str, to: str) -> str:
        """通过Twilio运行body并以消息sid响应"""
        message = self.client.messages.create(to=to, from_=self.from_number, body=body)
        return message.sid


@add_attribute("args_schema", SendMessageArgsSchema)
def send_message(**kwargs) -> BaseTool:
    """返回Twilio发送消息工具"""
    from langchain.tools.base import Tool

    def _run(message: str, to_number: str) -> str:
        """执行Twilio消息发送"""
        # 从kwargs中获取凭证信息
        account_sid = kwargs.get("account_sid", "")
        auth_token = kwargs.get("auth_token", "")
        from_number = kwargs.get("from_number", "")

        if not account_sid or not auth_token or not from_number:
            return "缺少Twilio凭证信息"

        if to_number.startswith("whatsapp:") and not from_number.startswith("whatsapp:"):
            from_number = f"whatsapp:{from_number}"

        try:
            twilio = TwilioAPIWrapper(
                account_sid=account_sid,
                auth_token=auth_token,
                from_number=from_number
            )

            # 通过Twilio发送消息
            message_sid = twilio.run(message, to_number)
            return f"消息发送成功，消息ID: {message_sid}"
        except Exception as e:
            return f"发送消息时出错: {str(e)}"

    return Tool(
        name="send_message",
        description="发送短信或Twilio消息通道消息，支持包括WhatsApp在内的不同渠道",
        func=_run,
        args_schema=SendMessageArgsSchema,
    )

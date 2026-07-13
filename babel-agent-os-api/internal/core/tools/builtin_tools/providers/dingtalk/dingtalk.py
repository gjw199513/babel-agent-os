#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/4/8
@Author  : Open Source Contributors
@File    : dingtalk.py
"""
import base64
import hashlib
import hmac
import time
import urllib.parse
from typing import Any, Dict, Optional

import httpx
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class DingTalkArgsSchema(BaseModel):
    content: str = Field(description="要发送的群消息内容")
    access_token: str = Field(description="群自定义机器人webhook中access_token字段的值")
    sign_secret: str = Field(description="加签秘钥")
    message_type: str = Field(default="text", description="消息类型，支持text和markdown")


@add_attribute("args_schema", DingTalkArgsSchema)
def dingtalk(**kwargs) -> BaseTool:
    """返回钉钉群机器人的LangChain工具"""
    return DingTalkGroupBotTool(**kwargs)


class DingTalkGroupBotTool(BaseTool):
    name: str = "dingtalk_group_bot"
    description: str = "通过钉钉的群机器人webhook发送群消息"
    args_schema: type[BaseModel] = DingTalkArgsSchema

    def _run(self, content: str, access_token: str, sign_secret: str, message_type: str = "text") -> str:
        """发送钉钉群消息"""
        api_url = "https://oapi.dingtalk.com/robot/send"
        headers = {"Content-Type": "application/json"}
        params = {"access_token": access_token}
        self._apply_security_mechanism(params, sign_secret)

        if message_type == "markdown":
            payload = {
                "msgtype": "markdown",
                "markdown": {"text": content, "title": "DingTalk message"}
            }
        else:
            payload = {
                "msgtype": "text",
                "text": {"content": content}
            }

        try:
            res = httpx.post(api_url, headers=headers, params=params, json=payload)
            if res.is_success:
                return "消息发送成功"
            else:
                return f"消息发送失败，状态码: {res.status_code}, 响应: {res.text}"
        except Exception as e:
            return f"发送消息时发生错误: {str(e)}"

    @staticmethod
    def _apply_security_mechanism(params: Dict[str, Any], sign_secret: str) -> None:
        """应用钉钉的安全机制"""
        timestamp = str(round(time.time() * 1000))
        secret = sign_secret
        string_to_sign = f"{timestamp}\n{secret}"
        hmac_code = hmac.new(
            secret.encode("utf-8"),
            string_to_sign.encode("utf-8"),
            digestmod=hashlib.sha256
        ).digest()
        sign = urllib.parse.quote_plus(base64.b64encode(hmac_code))
        params["timestamp"] = timestamp
        params["sign"] = sign

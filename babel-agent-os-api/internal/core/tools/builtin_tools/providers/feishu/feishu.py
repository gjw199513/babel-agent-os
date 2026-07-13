#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/4/8 08:07
@Author  : Open Source Contributors
@File    : feishu.py
"""
import os
import uuid
import httpx
from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool
from internal.lib.helper import add_attribute


def is_valid_uuid(uuid_str: str) -> bool:
    try:
        uuid.UUID(uuid_str)
        return True
    except ValueError:
        return False


class FeishuArgsSchema(BaseModel):
    content: str = Field(description="要发送的群消息内容")
    hook_key: str = Field(description="飞书群机器人的webhook key")


@add_attribute("args_schema", FeishuArgsSchema)
def feishu(**kwargs) -> BaseTool:
    """返回飞书群机器人的LangChain工具"""
    class FeishuTool(BaseTool):
        name: str = "feishu"
        description: str = "通过飞书的群机器人webhook发送群消息"
        args_schema: type[BaseModel] = FeishuArgsSchema

        def _run(self, content: str, hook_key: str) -> str:
            url = "https://open.feishu.cn/open-apis/bot/v2/hook"
            if not content:
                return "Invalid parameter content"
            if not is_valid_uuid(hook_key):
                return f"Invalid parameter hook_key {hook_key}, not a valid UUID"
            msg_type = "text"
            api_url = f"{url}/{hook_key}"
            headers = {"Content-Type": "application/json"}
            params = {}
            payload = {"msg_type": msg_type, "content": {"text": content}}
            try:
                res = httpx.post(api_url, headers=headers, params=params, json=payload)
                if res.is_success:
                    return "Text message sent successfully"
                else:
                    return f"Failed to send the text message, status code: {res.status_code}, response: {res.text}"
            except Exception as e:
                return f"Failed to send message to group chat bot. {e}"

    return FeishuTool()

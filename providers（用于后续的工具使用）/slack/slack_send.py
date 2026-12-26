#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 11:11
@Author  : gjw199513
@File    : slack_send.py
"""
from langchain_community.tools import SlackSendMessageTool
from langchain_core.pydantic_v1 import BaseModel
from internal.lib.helper import add_attribute


class SlackSendInput(BaseModel):
    channel: str = "频道名称"
    message: str = "消息内容"


@add_attribute("args_schema", SlackSendInput)
def slack_send() -> SlackSendMessageTool:
    """A tool for sending messages to Slack channels."""
    return SlackSendMessageTool()

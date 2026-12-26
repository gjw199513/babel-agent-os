#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 11:11
@Author  : gjw199513
@File    : office365_send.py
"""
from langchain_community.tools import Office365SendMessageTool
from langchain_core.pydantic_v1 import BaseModel
from langchain.tools import Tool


class Office365SendInput(BaseModel):
    to: str = "收件人邮箱"
    subject: str = "邮件主题"
    body: str = "邮件内容"


def office365_send() -> Tool:
    """A tool for sending emails through Office 365."""
    return Tool(
        name="office365_send",
        description="一个用于通过Office 365发送邮件的工具。",
        func=Office365SendMessageTool().run,
        args_schema=Office365SendInput
    ) 
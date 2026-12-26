#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/9/12 11:11
@Author  : gjw199513
@File    : gmail_send.py
"""
from langchain_community.tools import GmailSendMessageTool
from langchain_core.pydantic_v1 import BaseModel
from internal.lib.helper import add_attribute


class GmailSendInput(BaseModel):
    to: str = "收件人邮箱"
    subject: str = "邮件主题"
    body: str = "邮件内容"


@add_attribute("args_schema", GmailSendInput)
def gmail_send() -> GmailSendMessageTool:
    """A tool for sending emails through Gmail."""
    return GmailSendMessageTool()

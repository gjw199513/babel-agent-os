#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/4/1 11:00
@Author  : Open Source Contributors
@File    : email.py
"""
import logging
import re
import smtplib
import ssl
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from enum import Enum
from typing import Any, Dict, List, Optional, Union

from pydantic import BaseModel, Field
from langchain_core.tools import BaseTool

from internal.lib.helper import add_attribute


class EncryptMethod(str, Enum):
    """邮件加密方式枚举"""
    NONE = "NONE"
    SSL = "SSL"
    TLS = "TLS"


class SendMailInput(BaseModel):
    """邮件发送工具输入参数"""
    send_to: str = Field(description="收件人邮箱地址")
    subject: str = Field(description="邮件主题")
    email_content: str = Field(description="邮件内容，支持HTML格式")


class SendEmailParameters(BaseModel):
    """邮件发送参数模型"""
    smtp_server: str
    smtp_port: int
    email_account: str
    email_password: str
    sender_to: str
    subject: str
    email_content: str
    encrypt_method: str


def send_mail(params: SendEmailParameters) -> bool:
    """
    发送邮件的底层函数

    Args:
        params: 邮件发送参数

    Returns:
        bool: 是否发送成功
    """
    timeout = 60
    # 创建邮件对象
    msg = MIMEMultipart("alternative")
    msg["From"] = params.email_account
    msg["To"] = params.sender_to
    msg["Subject"] = params.subject

    # 添加纯文本和HTML格式内容
    msg.attach(MIMEText(params.email_content, "plain"))
    msg.attach(MIMEText(params.email_content, "html"))

    # 创建SSL上下文
    ctx = ssl.create_default_context()

    try:
        if params.encrypt_method.upper() == "SSL":
            # 使用SSL加密
            with smtplib.SMTP_SSL(params.smtp_server, params.smtp_port, context=ctx, timeout=timeout) as server:
                server.login(params.email_account, params.email_password)
                server.sendmail(params.email_account, params.sender_to, msg.as_string())
                return True
        else:
            # 使用无加密或TLS加密
            with smtplib.SMTP(params.smtp_server, params.smtp_port, timeout=timeout) as server:
                if params.encrypt_method.upper() == "TLS":
                    server.starttls(context=ctx)
                server.login(params.email_account, params.email_password)
                server.sendmail(params.email_account, params.sender_to, msg.as_string())
                return True
    except Exception as e:
        logging.exception("邮件发送失败")
        return False


class SendMailTool(BaseTool):
    """邮件发送工具"""
    name: str = "send_mail"
    description: str = "一个用于发送电子邮件的工具"
    args_schema: type[BaseModel] = SendMailInput

    def _run(self, send_to: str, subject: str, email_content: str) -> str:
        """运行邮件发送工具"""
        # 获取凭证和配置
        try:
            # 发件人邮箱
            sender = self.kwargs.get("credentials", {}).get("email_account", "")
            # 邮箱正则验证
            email_rgx = re.compile(r"^[a-zA-Z0-9._-]+@[a-zA-Z0-9_-]+(\.[a-zA-Z0-9_-]+)+$")
            # 邮箱密码
            password = self.kwargs.get("credentials", {}).get("email_password", "")
            # SMTP服务器
            smtp_server = self.kwargs.get("credentials", {}).get("smtp_server", "")
            # SMTP端口
            smtp_port_str = self.kwargs.get("credentials", {}).get("smtp_port", "")
            # 加密方式
            encrypt_method = self.kwargs.get("credentials", {}).get("encrypt_method", "")

            # 验证参数
            if not smtp_server:
                return "请提供SMTP服务器地址"

            try:
                smtp_port = int(smtp_port_str)
            except ValueError:
                return "无效的SMTP端口（应为整数）"

            if not sender:
                return "请提供发件人邮箱地址"

            if not email_rgx.match(sender):
                return "无效的发件人邮箱地址格式"

            if not password:
                return "请提供邮箱密码"

            if not encrypt_method:
                return "请提供加密方式"

            if not send_to:
                return "请提供收件人邮箱地址"

            if not email_rgx.match(send_to):
                return "无效的收件人邮箱地址格式"

            if not email_content:
                return "请提供邮件内容"

            if not subject:
                return "请提供邮件主题"

            # 构建发送参数
            send_params = SendEmailParameters(
                smtp_server=smtp_server,
                smtp_port=smtp_port,
                email_account=sender,
                email_password=password,
                sender_to=send_to,
                subject=subject,
                email_content=email_content,
                encrypt_method=encrypt_method,
            )

            # 发送邮件
            if send_mail(send_params):
                return f"邮件发送成功！已从 {sender} 发送到 {send_to}"
            else:
                return "邮件发送失败，请检查SMTP配置和凭证"

        except Exception as e:
            return f"发送邮件时发生错误: {str(e)}"


@add_attribute("args_schema", SendMailInput)
def send_mail_tool(**kwargs) -> BaseTool:
    """返回邮件发送工具"""
    return SendMailTool(**kwargs)

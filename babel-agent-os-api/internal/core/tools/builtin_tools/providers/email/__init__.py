#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/4/1 11:00
@Author  : Open Source Contributors
@File    : __init__.py
"""
from internal.core.tools.builtin_tools.providers.email.email import send_mail_tool

__all__ = ["send_mail_tool"]
#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2025/2/21 16:23
@Author  : Open Source Contributors
@File    : platform_entity.py
"""
from enum import Enum


class WechatConfigStatus(str, Enum):
    """微信配置状态"""
    CONFIGURED = "configured"  # 已配置
    UNCONFIGURED = "unconfigured"  # 未配置


class ChannelConfigStatus(str, Enum):
    """发布渠道配置状态"""
    CONFIGURED = "configured"
    UNCONFIGURED = "unconfigured"
    ENABLED = "enabled"
    DISABLED = "disabled"
    ERROR = "error"

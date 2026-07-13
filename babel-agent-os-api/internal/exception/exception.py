#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/6/18 下午9:36
@Author  : Open Source Contributors
@File    : exception.py
"""
from dataclasses import field
from typing import Any, Optional

from pkg.response import HttpCode


class CustomException(Exception):
    """基础自定义异常信息"""
    code: HttpCode = HttpCode.FAIL
    message: str = ""
    data: Any = field(default_factory=dict)

    def __init__(self, message: Optional[str] = None, data: Any = None):
        # Keep the standard Exception message in sync with the API-facing
        # ``message`` field. Workflow/runtime logs and Python callers use
        # ``str(error)``; without this, failures are reported as an empty
        # string even though the structured response contains the real cause.
        super().__init__(message or "")
        self.message = message or ""
        self.data = data


class FailException(CustomException):
    """通用失败异常"""
    pass


class NotFoundException(CustomException):
    """未找到数据异常"""
    code = HttpCode.NOT_FOUND


class UnauthorizedException(CustomException):
    """未授权异常"""
    code = HttpCode.UNAUTHORIZED


class ForbiddenException(CustomException):
    """无权限异常"""
    code = HttpCode.FORBIDDEN


class ValidateErrorException(CustomException):
    """数据验证异常"""
    code = HttpCode.VALIDATE_ERROR

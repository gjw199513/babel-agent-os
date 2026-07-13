#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2025/1/8 21:41
@Author  : Open Source Contributors
@File    : chat_service_task.py
"""
from uuid import UUID

from celery import shared_task


def auto_create_chat_service_task(
        name: str,
        description: str,
        account_id: UUID,
) -> None:
    """根据传递的名称、描述、账号id创建一个Agent"""
    from app.http.module import injector
    from internal.service import ChatServiceService

    chat_service_service = injector.get(ChatServiceService)
    chat_service_service.auto_create_chat_service(name, description, account_id)


@shared_task
def auto_create_chat_service(
        name: str,
        description: str,
        account_id: UUID,
) -> None:
    auto_create_chat_service_task(name, description, account_id)

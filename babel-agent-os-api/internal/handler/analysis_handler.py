#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2025/1/10 20:41
@Author  : Open Source Contributors
@File    : analysis_handler.py
"""
from dataclasses import dataclass
from uuid import UUID

from flask_login import current_user, login_required
from injector import inject

from internal.service import AnalysisService
from pkg.response import success_json


@inject
@dataclass
class AnalysisHandler:
    """统计分析处理器"""
    analysis_service: AnalysisService

    @login_required
    def get_chat_service_analysis(self, chat_service_id: UUID):
        """根据传递的对话式服务 ID获取对话式服务的统计信息"""
        chat_service_analysis = self.analysis_service.get_chat_service_analysis(chat_service_id, current_user)
        return success_json(chat_service_analysis)

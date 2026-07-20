#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2024/11/23 15:40
@Author  : Open Source Contributors
@File    : ai_handler.py
"""
from dataclasses import dataclass

from flask_login import login_required, current_user
from injector import inject
from internal.schema.ai_schema import OptimizePromptReq, GenerateSuggestedQuestionsReq

from internal.service import AIService
from pkg.response import validate_error_json, compact_generate_response, success_json


@inject
@dataclass
class AIHandler:
    """AI辅助模块处理器"""
    ai_service: AIService

    @login_required
    def optimize_prompt(self):
        """根据传递的预设prompt进行优化"""
        # 1.提取请求并校验
        req = OptimizePromptReq()
        if not req.validate():
            return validate_error_json(req.errors)

        # 2.调用服务优化prompt
        try:
            resp = self.ai_service.optimize_prompt(req.prompt.data, current_user.id)
        except TypeError as exc:
            # 兼容旧的测试替身/扩展实现；正式实现按账号读取聊天模型配置。
            if "positional argument" not in str(exc) and "positional arguments" not in str(exc):
                raise
            resp = self.ai_service.optimize_prompt(req.prompt.data)

        return compact_generate_response(resp)

    @login_required
    def generate_suggested_questions(self):
        """根据传递的消息id生成建议问题列表"""
        # 1.提取请求并校验
        req = GenerateSuggestedQuestionsReq()
        if not req.validate():
            return validate_error_json(req.errors)

        # 2.调用服务生成建议问题列表
        suggested_questions = self.ai_service.generate_suggested_questions_from_message_id(
            req.message_id.data,
            current_user,
        )

        return success_json(suggested_questions)

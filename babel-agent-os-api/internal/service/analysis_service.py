#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time    : 2025/1/10 20:42
@Author  : Open Source Contributors
@File    : analysis_service.py
"""
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from injector import inject

from internal.core.app.monitoring import AgentSeekAppAnalysisAdapter
from internal.model import Account, ChatService, Message
from internal.runtime.state_store import RuntimeStateStore
from pkg.sqlalchemy import SQLAlchemy
from .chat_service_service import ChatServiceService
from .base_service import BaseService


@inject
@dataclass
class AnalysisService(BaseService):
    """统计分析服务"""
    db: SQLAlchemy
    runtime_state: RuntimeStateStore
    chat_service_service: ChatServiceService

    def get_chat_service_analysis(self, chat_service_id: UUID, account: Account) -> dict[str, Any]:
        """根据传递的对话式服务 ID+账号获取指定对话式服务的分析信息"""
        # 1.根据传递的对话式服务 ID获取对话式服务信息并校验权限
        app = self.chat_service_service.get_chat_service(chat_service_id, account)

        current_start_at, current_end_at, previous_start_at, previous_end_at, trend_end_at = (
            self.build_analysis_time_ranges(datetime.now())
        )

        # 2.查询最近7天（包含今天）以及前一个7天的数据。
        seven_days_messages = self.get_messages_by_time_range(app, current_start_at, current_end_at)
        fourteen_days_messages = self.get_messages_by_time_range(app, previous_start_at, previous_end_at)

        # 3.使用 AgentSeek 风格转换器构建对话式服务统计，页面输出字段保持不变。
        chat_service_analysis = AgentSeekAppAnalysisAdapter.build_analysis(
            seven_days_messages,
            fourteen_days_messages,
            trend_end_at,
            7,
        )

        return chat_service_analysis

    @staticmethod
    def build_analysis_time_ranges(now: datetime) -> tuple[datetime, datetime, datetime, datetime, datetime]:
        """构建分析页统计区间：最近7天包含今天，趋势最后一天也是今天。"""
        today_midnight = datetime.combine(now, datetime.min.time())
        tomorrow_midnight = today_midnight + timedelta(days=1)
        current_start_at = tomorrow_midnight - timedelta(days=7)
        previous_start_at = current_start_at - timedelta(days=7)
        return current_start_at, now, previous_start_at, current_start_at, tomorrow_midnight

    def get_messages_by_time_range(self, app: ChatService, start_at: datetime, end_at: datetime) -> list[Message]:
        """根据传递的时间段获取指定对话式服务的消息会话数据"""
        return self.db.session.query(Message).with_entities(
            Message.id, Message.conversation_id, Message.created_by,
            Message.latency, Message.total_token_count, Message.total_price,
            Message.created_at,
        ).filter(
            Message.chat_service_id == app.id,
            Message.created_at >= start_at,
            Message.created_at < end_at,
            Message.answer != "",
        ).all()

    @classmethod
    def calculate_overview_indicators_by_messages(cls, messages: list[Message]) -> dict[str, Any]:
        """根据传递的消息列表计算概览指标，涵盖全部会话数、激活用户数、平均会话互动数、Token输出速度、费用消耗"""
        return AgentSeekAppAnalysisAdapter.calculate_overview_indicators(messages)

    @classmethod
    def calculate_pop_by_overview_indicators(
            cls, current_data: dict[str, Any], previous_data: dict[str, Any]
    ) -> dict[str, Any]:
        """根据传递的当前数据+相邻时期的数据计算环比增长"""
        return AgentSeekAppAnalysisAdapter.calculate_pop(current_data, previous_data)

    @classmethod
    def calculate_trend_by_messages(
            cls, end_at: datetime, days_ago: int, messages: list[Message],
    ) -> dict[str, Any]:
        """根据传递的结束时间、回退天数、消息列表计算对应指标的趋势数据"""
        return AgentSeekAppAnalysisAdapter.calculate_trend(end_at, days_ago, messages)

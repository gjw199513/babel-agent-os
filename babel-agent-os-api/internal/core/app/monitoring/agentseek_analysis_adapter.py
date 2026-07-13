#!/usr/bin/env python
# -*- coding: utf-8 -*-
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any


class AgentSeekAppAnalysisAdapter:
    """AgentSeek 风格的 对话式服务统计转换器。

    统计事实仍来自 AgentOS 原有消息数据；这里负责把原始消息快照转换成
    应用详情页可展示的指标，避免把采集/转换逻辑散落在业务服务里。
    """

    collector = "agentseek"
    source = "chat_service_analysis"

    overview_fields = [
        "total_messages",
        "active_accounts",
        "avg_of_conversation_messages",
        "token_output_rate",
        "cost_consumption",
    ]

    trend_fields = [
        "total_messages_trend",
        "active_accounts_trend",
        "avg_of_conversation_messages_trend",
        "cost_consumption_trend",
    ]

    @classmethod
    def build_analysis(
            cls,
            current_messages: list[Any],
            previous_messages: list[Any],
            trend_end_at: datetime,
            trend_days: int = 7,
    ) -> dict[str, Any]:
        """构建应用统计响应，保持前端已有字段不变。"""
        current_indicators = cls.calculate_overview_indicators(current_messages)
        previous_indicators = cls.calculate_overview_indicators(previous_messages)
        pop = cls.calculate_pop(current_indicators, previous_indicators)
        trend = cls.calculate_trend(trend_end_at, trend_days, current_messages)

        return {
            **trend,
            **{
                field: {
                    "data": current_indicators.get(field),
                    "pop": pop.get(field),
                } for field in cls.overview_fields
            },
        }

    @classmethod
    def build_cache_metadata(cls, chat_service_id: Any, date_key: str) -> dict[str, Any]:
        return {
            "collector": cls.collector,
            "source": cls.source,
            "chat_service_id": str(chat_service_id),
            "date_key": date_key,
            "agentseek_mode": "local_chat_service_analysis",
        }

    @classmethod
    def calculate_overview_indicators(cls, messages: list[Any]) -> dict[str, Any]:
        total_messages = len(messages)
        active_accounts = len({cls._message_value(message, "created_by") for message in messages})

        conversation_count = len({cls._message_value(message, "conversation_id") for message in messages})
        avg_of_conversation_messages = 0
        if conversation_count != 0:
            avg_of_conversation_messages = total_messages / conversation_count

        latency_sum = sum(cls._number(cls._message_value(message, "latency")) for message in messages)
        token_output_rate = 0
        if latency_sum != 0:
            token_output_rate = (
                sum(cls._number(cls._message_value(message, "total_token_count")) for message in messages)
                / latency_sum
            )

        cost_consumption = sum(cls._number(cls._message_value(message, "total_price")) for message in messages)

        return {
            "total_messages": total_messages,
            "active_accounts": active_accounts,
            "avg_of_conversation_messages": float(avg_of_conversation_messages),
            "token_output_rate": float(token_output_rate),
            "cost_consumption": float(cost_consumption),
        }

    @classmethod
    def calculate_pop(
            cls,
            current_data: dict[str, Any],
            previous_data: dict[str, Any],
    ) -> dict[str, Any]:
        pop = {}
        for field in cls.overview_fields:
            current_value = cls._number(current_data.get(field))
            previous_value = cls._number(previous_data.get(field))
            if previous_value != 0:
                pop[field] = float((current_value - previous_value) / previous_value)
            else:
                pop[field] = 0
        return pop

    @classmethod
    def calculate_trend(
            cls,
            end_at: datetime,
            days_ago: int,
            messages: list[Any],
    ) -> dict[str, Any]:
        end_at = datetime.combine(end_at, datetime.min.time())
        trends = {field: {"x_axis": [], "y_axis": []} for field in cls.trend_fields}

        for day in range(days_ago):
            trend_start_at = end_at - timedelta(days_ago - day)
            trend_end_at = end_at - timedelta(days_ago - day - 1)
            day_messages = [
                message for message in messages
                if trend_start_at <= cls._message_value(message, "created_at") < trend_end_at
            ]

            total_messages = len(day_messages)
            conversation_count = len({
                cls._message_value(message, "conversation_id") for message in day_messages
            })
            avg_of_conversation_messages = 0
            if conversation_count != 0:
                avg_of_conversation_messages = total_messages / conversation_count

            trends["total_messages_trend"]["x_axis"].append(int(trend_start_at.timestamp()))
            trends["total_messages_trend"]["y_axis"].append(total_messages)
            trends["active_accounts_trend"]["x_axis"].append(int(trend_start_at.timestamp()))
            trends["active_accounts_trend"]["y_axis"].append(len({
                cls._message_value(message, "created_by") for message in day_messages
            }))
            trends["avg_of_conversation_messages_trend"]["x_axis"].append(int(trend_start_at.timestamp()))
            trends["avg_of_conversation_messages_trend"]["y_axis"].append(float(avg_of_conversation_messages))
            trends["cost_consumption_trend"]["x_axis"].append(int(trend_start_at.timestamp()))
            trends["cost_consumption_trend"]["y_axis"].append(float(sum(
                cls._number(cls._message_value(message, "total_price")) for message in day_messages
            )))

        return trends

    @staticmethod
    def _message_value(message: Any, field: str) -> Any:
        if isinstance(message, dict):
            return message.get(field)
        return getattr(message, field)

    @staticmethod
    def _number(value: Any) -> float:
        if value is None:
            return 0.0
        if isinstance(value, Decimal):
            return float(value)
        return float(value)

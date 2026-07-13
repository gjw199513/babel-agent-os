#!/usr/bin/env python
# -*- coding: utf-8 -*-
from datetime import datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest

from internal.core.app.monitoring import AgentSeekAppAnalysisAdapter


def _message(
        created_at: datetime,
        conversation_id=None,
        created_by=None,
        latency: float = 1.0,
        total_token_count: int = 0,
        total_price: Decimal = Decimal("0"),
):
    return SimpleNamespace(
        conversation_id=conversation_id or uuid4(),
        created_by=created_by or uuid4(),
        latency=latency,
        total_token_count=total_token_count,
        total_price=total_price,
        created_at=created_at,
    )


def test_agentseek_app_analysis_adapter_keeps_original_statistics_shape():
    end_at = datetime(2026, 7, 8)
    day_one = end_at - timedelta(days=7)
    day_two = end_at - timedelta(days=6)
    account_id = uuid4()
    conversation_id = uuid4()
    current_messages = [
        _message(day_one, conversation_id, account_id, latency=2, total_token_count=100, total_price=Decimal("0.25")),
        _message(day_two, conversation_id, account_id, latency=3, total_token_count=50, total_price=Decimal("0.15")),
    ]
    previous_messages = [
        _message(end_at - timedelta(days=14), uuid4(), uuid4(), latency=1, total_token_count=10, total_price=Decimal("0.10")),
    ]

    analysis = AgentSeekAppAnalysisAdapter.build_analysis(
        current_messages,
        previous_messages,
        end_at,
        7,
    )

    assert set(analysis.keys()) == {
        "total_messages",
        "active_accounts",
        "avg_of_conversation_messages",
        "token_output_rate",
        "cost_consumption",
        "total_messages_trend",
        "active_accounts_trend",
        "avg_of_conversation_messages_trend",
        "cost_consumption_trend",
    }
    assert analysis["total_messages"] == {"data": 2, "pop": 1.0}
    assert analysis["active_accounts"] == {"data": 1, "pop": 0.0}
    assert analysis["avg_of_conversation_messages"] == {"data": 2.0, "pop": 1.0}
    assert analysis["token_output_rate"] == {"data": 30.0, "pop": 2.0}
    assert analysis["cost_consumption"]["data"] == 0.4
    assert analysis["cost_consumption"]["pop"] == pytest.approx(3.0)
    assert analysis["total_messages_trend"]["y_axis"] == [1, 1, 0, 0, 0, 0, 0]
    assert analysis["active_accounts_trend"]["y_axis"] == [1, 1, 0, 0, 0, 0, 0]
    assert analysis["avg_of_conversation_messages_trend"]["y_axis"] == [1.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0]
    assert analysis["cost_consumption_trend"]["y_axis"] == [0.25, 0.15, 0.0, 0.0, 0.0, 0.0, 0.0]

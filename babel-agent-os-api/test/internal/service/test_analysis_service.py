#!/usr/bin/env python
# -*- coding: utf-8 -*-
from datetime import datetime, timedelta

from internal.service.analysis_service import AnalysisService


def test_analysis_time_ranges_include_today():
    now = datetime(2026, 7, 9, 12, 5, 30)

    current_start_at, current_end_at, previous_start_at, previous_end_at, trend_end_at = (
        AnalysisService.build_analysis_time_ranges(now)
    )

    assert current_start_at == datetime(2026, 7, 3)
    assert current_end_at == now
    assert previous_start_at == datetime(2026, 6, 26)
    assert previous_end_at == current_start_at
    assert trend_end_at == datetime(2026, 7, 10)
    assert trend_end_at - current_start_at == timedelta(days=7)

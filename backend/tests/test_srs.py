"""SM-2 算法单元测试：断言值直接取自项目书 4.4 节的排期表。"""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.srs import CardState, is_due, next_ef, next_interval, quality_label, schedule

TODAY = date(2026, 11, 22)


def test_ef_unchanged_when_remembered():
    # “记得”档 q=4：0.1-(1)*(0.08+0.02)=0
    assert next_ef(2.5, 4) == 2.5


def test_ef_decreases_when_fuzzy():
    assert next_ef(2.5, 3) == 2.36


def test_ef_increases_when_easy():
    assert next_ef(2.5, 5) == 2.6


def test_ef_floor_on_forgot():
    assert next_ef(2.5, 0) == 1.7
    assert next_ef(1.3, 0) == 1.3  # 下限保护


def test_first_success_is_one_day():
    state, due = schedule(CardState(), 4, TODAY)
    assert state.repetitions == 1
    assert state.interval_days == 1
    assert due == TODAY + timedelta(days=1)


def test_second_success_is_six_days():
    state, due = schedule(CardState(interval_days=1, repetitions=1), 4, TODAY)
    assert state.repetitions == 2
    assert state.interval_days == 6
    assert due == TODAY + timedelta(days=6)


def test_third_success_multiplies_old_ef():
    state, _ = schedule(CardState(ef=2.5, interval_days=6, repetitions=2), 4, TODAY)
    assert state.repetitions == 3
    assert state.interval_days == 15  # 6 * 2.5


def test_forgot_resets_interval_and_counts_lapse():
    state, due = schedule(
        CardState(ef=2.0, interval_days=15, repetitions=3, lapses=1), 0, TODAY
    )
    assert state.interval_days == 1          # 回到 1 天
    assert state.repetitions == 0            # 连续正确次数清零
    assert state.lapses == 2                 # 遗忘次数 +1
    assert state.ef == 1.3                   # 2.0 - 0.8 = 1.2 → 夹到 1.3
    assert due == TODAY + timedelta(days=1)


def test_interval_is_capped():
    state, _ = schedule(CardState(ef=2.5, interval_days=200, repetitions=5), 5, TODAY)
    assert state.interval_days == 365


def test_invalid_quality_rejected():
    with pytest.raises(ValueError):
        next_interval(CardState(), 2)
    with pytest.raises(ValueError):
        schedule(CardState(), 6, TODAY)


def test_due_boundary_uses_local_date():
    assert is_due(TODAY, TODAY)                          # 今天到期 → 进队列
    assert is_due(TODAY - timedelta(days=1), TODAY)      # 逾期 → 进队列
    assert not is_due(TODAY + timedelta(days=1), TODAY)  # 明天 → 不进队列


def test_quality_labels():
    assert quality_label(0) == "忘记"
    assert quality_label(5) == "简单"

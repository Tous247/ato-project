"""SM-2 间隔重复算法。

本模块是本项目**唯一的算法入口**，全部为纯函数（不碰数据库、不读配置），
因此可以用 pytest 直接对数字做断言，见 backend/tests/test_srs.py。

评价档位（前端 4 个按钮）：
    0 = 忘记  3 = 模糊  4 = 记得  5 = 简单
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date, timedelta

MIN_EF = 1.3           # 难易因子下限
MAX_INTERVAL_DAYS = 365  # 间隔上限，避免一次评“简单”后长期不再复习
FIRST_INTERVAL = 1
SECOND_INTERVAL = 6

QUALITY_LABELS: dict[int, str] = {0: "忘记", 3: "模糊", 4: "记得", 5: "简单"}
VALID_QUALITIES: tuple[int, ...] = (0, 3, 4, 5)


@dataclass(frozen=True)
class CardState:
    """一张卡片的记忆状态（与 cards 表的 ef/interval_days/repetitions/lapses 对应）。"""

    ef: float = 2.5
    interval_days: int = 0
    repetitions: int = 0
    lapses: int = 0


def next_ef(ef: float, quality: int) -> float:
    """按 SM-2 公式更新难易因子，并夹到 [1.3, +∞)。"""
    if quality not in VALID_QUALITIES:
        raise ValueError(f"非法的评价档位: {quality}（只允许 {VALID_QUALITIES}）")
    delta = 0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02)
    return round(max(MIN_EF, ef + delta), 2)


def next_interval(state: CardState, quality: int) -> int:
    """计算新的复习间隔（天）。乘法使用**更新前**的 ef，与经典 SM-2 一致。"""
    if quality not in VALID_QUALITIES:
        raise ValueError(f"非法的评价档位: {quality}（只允许 {VALID_QUALITIES}）")
    if quality < 3:
        return FIRST_INTERVAL

    reps = state.repetitions + 1
    if reps == 1:
        interval = FIRST_INTERVAL
    elif reps == 2:
        interval = SECOND_INTERVAL
    else:
        interval = round(state.interval_days * state.ef)
    return max(FIRST_INTERVAL, min(interval, MAX_INTERVAL_DAYS))


def schedule(state: CardState, quality: int, today: date | None = None) -> tuple[CardState, date]:
    """返回 (新状态, 下次到期日)。"""
    today = today or date.today()
    ef_new = next_ef(state.ef, quality)
    interval = next_interval(state, quality)

    if quality < 3:
        new_state = CardState(
            ef=ef_new, interval_days=interval, repetitions=0, lapses=state.lapses + 1
        )
    else:
        new_state = CardState(
            ef=ef_new,
            interval_days=interval,
            repetitions=state.repetitions + 1,
            lapses=state.lapses,
        )

    return new_state, today + timedelta(days=interval)


def is_due(due_date: date, today: date | None = None) -> bool:
    """到期判断：到期日 <= 今天 即进入待复习队列（按本地日期比较，不含时区换算）。"""
    return due_date <= (today or date.today())


def quality_label(quality: int) -> str:
    return QUALITY_LABELS.get(quality, str(quality))


def with_ef(state: CardState, ef: float) -> CardState:
    """测试/数据修复辅助函数。"""
    return replace(state, ef=ef)

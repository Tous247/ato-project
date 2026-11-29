"""生成演示数据（老师/答辩时打开即有内容）。

用法（项目根目录）：
    python docs/seed_demo.py
说明：
    - 直接写入 backend/studycard.db（若不存在会自动建表）；
    - 创建账号 demo / pass123456，2 个卡组、若干卡片与复习记录；
    - 重复执行不会重复建卡组（同名则跳过）；
    - 若要清理：停止服务后删除 backend/studycard.db 即可。
"""
from __future__ import annotations

import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app import srs  # noqa: E402
from app.db import get_session_factory, init_db  # noqa: E402
from app.models import Card, Deck, Review, User  # noqa: E402
from app.security import hash_password  # noqa: E402

USERNAME = "demo"
PASSWORD = "pass123456"

DECKS = {
    "计算机网络-第3章": [
        ("TCP 三次握手的作用是什么？", "确认双方收发能力并同步初始序列号", "网络"),
        ("四次挥手为什么需要 TIME_WAIT 状态？", "确保最后一个 ACK 到达，并让旧报文在网络中消失", "网络"),
        ("UDP 与 TCP 的核心区别？", "UDP 无连接、不可靠、开销小；TCP 面向连接、可靠、有序", "对比"),
        ("TCP 拥塞控制的四个阶段？", "慢启动、拥塞避免、快重传、快恢复", "拥塞控制"),
        ("什么是 MSS？", "最大报文段长度，TCP 单次可发送的数据上限", "概念"),
    ],
    "概率论-第二章": [
        ("什么是条件概率？", "在事件 B 已发生的条件下事件 A 发生的概率，P(A|B)=P(AB)/P(B)", "概率"),
        ("全概率公式的适用条件？", "B1..Bn 构成完备事件组且 P(Bi)>0", "公式"),
        ("贝叶斯公式的作用？", "由结果反推原因，用先验与似然求后验概率", "公式"),
        ("随机变量独立与不相关的区别？", "独立一定不相关；不相关不一定独立（除正态）", "易错点"),
    ],
}

REVIEW_PLAN = [4, 3, 0, 5, 4, 3, 4, 3, 4, 5, 4, 3]


def main() -> None:
    init_db()
    session_factory = get_session_factory()
    with session_factory() as db:
        user = db.query(User).filter(User.username == USERNAME).first()
        if user is None:
            user = User(username=USERNAME, password_hash=hash_password(PASSWORD))
            db.add(user)
            db.commit()
            db.refresh(user)
            print(f"已创建账号：{USERNAME} / {PASSWORD}")
        else:
            print(f"账号已存在：{USERNAME}")

        created_decks = 0
        created_cards = 0
        for deck_name, cards in DECKS.items():
            deck = (
                db.query(Deck)
                .filter(Deck.user_id == user.id, Deck.name == deck_name)
                .first()
            )
            if deck is None:
                deck = Deck(user_id=user.id, name=deck_name, description="演示数据")
                db.add(deck)
                db.commit()
                db.refresh(deck)
                created_decks += 1
            existing = db.query(Card).filter(Card.deck_id == deck.id).count()
            if existing:
                continue
            for front, back, tags in cards:
                db.add(
                    Card(
                        deck_id=deck.id,
                        front=front,
                        back=back,
                        tags=tags,
                        source="manual",
                        due_date=date.today(),
                    )
                )
                created_cards += 1
        db.commit()

        # 造一些复习记录，让统计页有曲线
        cards = db.query(Card).join(Deck).filter(Deck.user_id == user.id).all()
        if db.query(Review).filter(Review.user_id == user.id).count() == 0 and cards:
            for index, quality in enumerate(REVIEW_PLAN):
                card = cards[index % len(cards)]
                state = srs.CardState(
                    ef=card.ef,
                    interval_days=card.interval_days,
                    repetitions=card.repetitions,
                    lapses=card.lapses,
                )
                new_state, due = srs.schedule(state, quality, date.today())
                reviewed_at = datetime.now() - timedelta(days=index % 3)
                db.add(
                    Review(
                        card_id=card.id,
                        user_id=user.id,
                        deck_id=card.deck_id,
                        quality=quality,
                        prev_interval=card.interval_days,
                        next_interval=new_state.interval_days,
                        prev_ef=card.ef,
                        next_ef=new_state.ef,
                        review_date=reviewed_at.date(),
                        reviewed_at=reviewed_at,
                    )
                )
                card.ef = new_state.ef
                card.interval_days = new_state.interval_days
                card.repetitions = new_state.repetitions
                card.lapses = new_state.lapses
                card.due_date = due
                card.last_reviewed_at = reviewed_at
            db.commit()
            print(f"已生成 {len(REVIEW_PLAN)} 条复习记录")

        total_cards = db.query(Card).join(Deck).filter(Deck.user_id == user.id).count()
        print(f"完成：新增卡组 {created_decks} 个、卡片 {created_cards} 张；当前共 {total_cards} 张卡片")
        print(f"登录方式：{USERNAME} / {PASSWORD}（http://127.0.0.1:8000）")


if __name__ == "__main__":
    main()

"""统计接口：今日/近 N 日复习量、掌握情况、卡组掌握度、连续打卡。"""
from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import current_user
from ..models import Card, Deck, Review, User

router = APIRouter(prefix="/api/stats", tags=["统计"])

MASTERED_REPETITIONS = 3     # 连续答对 3 次以上视为“已掌握”
MASTERED_INTERVAL_DAYS = 21  # 或间隔已拉到 21 天以上


@router.get("/overview", summary="学习总览")
def overview(
    days: int = Query(default=7, ge=1, le=30),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    today = date.today()
    start = today - timedelta(days=days - 1)

    rows = db.execute(
        select(Review.review_date, func.count(Review.id))
        .where(Review.user_id == user.id, Review.review_date >= start)
        .group_by(Review.review_date)
    ).all()
    per_day = {d.isoformat(): c for d, c in rows}
    series = [
        {
            "date": (start + timedelta(days=i)).isoformat(),
            "count": per_day.get((start + timedelta(days=i)).isoformat(), 0),
        }
        for i in range(days)
    ]

    total_reviews = db.scalar(select(func.count(Review.id)).where(Review.user_id == user.id)) or 0
    total_cards = (
        db.scalar(
            select(func.count(Card.id))
            .join(Deck, Deck.id == Card.deck_id)
            .where(Deck.user_id == user.id)
        )
        or 0
    )
    good = (
        db.scalar(
            select(func.count(Review.id)).where(
                Review.user_id == user.id, Review.quality >= 4
            )
        )
        or 0
    )
    mastered = (
        db.scalar(
            select(func.count(Card.id))
            .join(Deck, Deck.id == Card.deck_id)
            .where(
                Deck.user_id == user.id,
                (Card.repetitions >= MASTERED_REPETITIONS)
                | (Card.interval_days >= MASTERED_INTERVAL_DAYS),
            )
        )
        or 0
    )

    decks = db.scalars(
        select(Deck).where(Deck.user_id == user.id).order_by(Deck.id)
    ).all()
    deck_stats = []
    for deck in decks:
        deck_total = db.scalar(select(func.count(Card.id)).where(Card.deck_id == deck.id)) or 0
        deck_due = (
            db.scalar(
                select(func.count(Card.id)).where(
                    Card.deck_id == deck.id, Card.due_date <= today
                )
            )
            or 0
        )
        deck_mastered = (
            db.scalar(
                select(func.count(Card.id)).where(
                    Card.deck_id == deck.id,
                    (Card.repetitions >= MASTERED_REPETITIONS)
                    | (Card.interval_days >= MASTERED_INTERVAL_DAYS),
                )
            )
            or 0
        )
        avg_ef = db.scalar(select(func.avg(Card.ef)).where(Card.deck_id == deck.id)) or 0
        deck_stats.append(
            {
                "id": deck.id,
                "name": deck.name,
                "card_count": deck_total,
                "due_count": deck_due,
                "mastered_count": deck_mastered,
                "mastery_rate": round(deck_mastered / deck_total * 100, 1) if deck_total else 0.0,
                "avg_ef": round(float(avg_ef), 2),
            }
        )

    # 连续打卡：从今天（今天没复习则从昨天）往前数连续有记录的天数
    all_dates = {
        d.isoformat()
        for d in db.scalars(
            select(Review.review_date).where(Review.user_id == user.id).distinct()
        ).all()
    }
    streak = 0
    cursor = today if today.isoformat() in all_dates else today - timedelta(days=1)
    while cursor.isoformat() in all_dates:
        streak += 1
        cursor -= timedelta(days=1)

    return {
        "today": today.isoformat(),
        "today_reviews": per_day.get(today.isoformat(), 0),
        "total_reviews": total_reviews,
        "total_cards": total_cards,
        "mastered_cards": mastered,
        "accuracy": round(good / total_reviews * 100, 1) if total_reviews else 0.0,
        "streak_days": streak,
        "series": series,
        "decks": deck_stats,
    }

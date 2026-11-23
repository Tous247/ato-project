"""复习接口：待复习队列、提交评价（SM-2 排期）、今日小结。"""
from __future__ import annotations

from datetime import date, datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import current_user, owned_card
from ..models import Card, Deck, Review, User
from ..schemas import AnswerIn
from ..srs import CardState, quality_label, schedule
from .cards import card_dict

router = APIRouter(prefix="/api/review", tags=["复习"])


def _due_query(user_id: int, deck_id: int | None):
    stmt = (
        select(Card)
        .join(Deck, Deck.id == Card.deck_id)
        .where(Deck.user_id == user_id, Card.due_date <= date.today())
    )
    if deck_id is not None:
        stmt = stmt.where(Card.deck_id == deck_id)
    return stmt


@router.get("/queue", summary="今日待复习卡片队列")
def queue(
    deck_id: int | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    stmt = _due_query(user.id, deck_id).order_by(Card.due_date, Card.id).limit(limit)
    cards = db.scalars(stmt).all()
    total_due = db.scalar(
        select(func.count(Card.id))
        .join(Deck, Deck.id == Card.deck_id)
        .where(Deck.user_id == user.id, Card.due_date <= date.today(),
               *([] if deck_id is None else [Card.deck_id == deck_id]))
    ) or 0
    return {
        "today": date.today().isoformat(),
        "total_due": total_due,
        "cards": [card_dict(c) for c in cards],
    }


@router.post("/answer", summary="提交一次复习评价并计算下次到期")
def answer(
    payload: AnswerIn,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    card = owned_card(db, payload.card_id, user)
    today = date.today()
    state = CardState(
        ef=card.ef,
        interval_days=card.interval_days,
        repetitions=card.repetitions,
        lapses=card.lapses,
    )
    new_state, due = schedule(state, payload.quality, today)

    db.add(
        Review(
            card_id=card.id,
            user_id=user.id,
            deck_id=card.deck_id,
            quality=payload.quality,
            prev_interval=card.interval_days,
            next_interval=new_state.interval_days,
            prev_ef=card.ef,
            next_ef=new_state.ef,
            review_date=today,
            reviewed_at=datetime.now(),
        )
    )

    card.ef = new_state.ef
    card.interval_days = new_state.interval_days
    card.repetitions = new_state.repetitions
    card.lapses = new_state.lapses
    card.due_date = due
    card.last_reviewed_at = datetime.now()

    db.commit()
    db.refresh(card)

    remaining = db.scalar(
        select(func.count(Card.id))
        .join(Deck, Deck.id == Card.deck_id)
        .where(Deck.user_id == user.id, Card.due_date <= today)
    ) or 0

    return {
        "card": card_dict(card),
        "label": quality_label(payload.quality),
        "next_due": due.isoformat(),
        "interval_days": new_state.interval_days,
        "ef": new_state.ef,
        "remaining_due": remaining,
    }


@router.get("/today", summary="今日复习小结")
def today_summary(user: User = Depends(current_user), db: Session = Depends(get_db)):
    today = date.today()
    rows = db.execute(
        select(Review.quality, func.count(Review.id))
        .where(Review.user_id == user.id, Review.review_date == today)
        .group_by(Review.quality)
    ).all()
    by_quality = [
        {"quality": q, "label": quality_label(q), "count": c} for q, c in sorted(rows)
    ]
    return {
        "date": today.isoformat(),
        "total": sum(item["count"] for item in by_quality),
        "by_quality": by_quality,
    }

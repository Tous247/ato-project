"""公共依赖：登录校验、资源归属校验。"""
from __future__ import annotations

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from . import config
from .db import get_db
from .models import Card, Deck, User
from .security import decode_token

UNAUTHORIZED = "未登录或登录已过期，请重新登录"


def current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail=UNAUTHORIZED)
    token = authorization.split(" ", 1)[1].strip()
    uid = decode_token(token, config.secret_key())
    if uid is None:
        raise HTTPException(status_code=401, detail=UNAUTHORIZED)
    user = db.get(User, uid)
    if user is None:
        raise HTTPException(status_code=401, detail="账号不存在，请重新登录")
    return user


def owned_deck(db: Session, deck_id: int, user: User) -> Deck:
    deck = db.get(Deck, deck_id)
    if deck is None or deck.user_id != user.id:
        raise HTTPException(status_code=404, detail="卡组不存在或无权访问")
    return deck


def owned_card(db: Session, card_id: int, user: User) -> Card:
    card = db.get(Card, card_id)
    if card is None or card.deck.user_id != user.id:
        raise HTTPException(status_code=404, detail="卡片不存在或无权访问")
    return card

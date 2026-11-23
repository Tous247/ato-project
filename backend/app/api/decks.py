"""卡组接口：列表（含卡片数与今日待复习数）、详情、增删改。"""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import current_user, owned_deck
from ..models import Card, Deck, User
from ..schemas import DeckIn, DeckPatch

router = APIRouter(prefix="/api/decks", tags=["卡组"])


def _counts(db: Session, deck_ids: list[int], today: date) -> tuple[dict[int, int], dict[int, int]]:
    if not deck_ids:
        return {}, {}
    totals = dict(
        db.execute(
            select(Card.deck_id, func.count(Card.id))
            .where(Card.deck_id.in_(deck_ids))
            .group_by(Card.deck_id)
        ).all()
    )
    dues = dict(
        db.execute(
            select(Card.deck_id, func.count(Card.id))
            .where(Card.deck_id.in_(deck_ids), Card.due_date <= today)
            .group_by(Card.deck_id)
        ).all()
    )
    return totals, dues


def _deck_dict(deck: Deck, total: int, due: int) -> dict:
    return {
        "id": deck.id,
        "name": deck.name,
        "description": deck.description,
        "created_at": deck.created_at.isoformat(timespec="seconds"),
        "card_count": total,
        "due_count": due,
    }


@router.get("", summary="我的卡组列表")
def list_decks(user: User = Depends(current_user), db: Session = Depends(get_db)):
    decks = db.scalars(
        select(Deck).where(Deck.user_id == user.id).order_by(Deck.created_at.desc())
    ).all()
    totals, dues = _counts(db, [d.id for d in decks], date.today())
    return [_deck_dict(d, totals.get(d.id, 0), dues.get(d.id, 0)) for d in decks]


@router.post("", status_code=201, summary="新建卡组")
def create_deck(payload: DeckIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    exists = db.scalar(
        select(Deck).where(Deck.user_id == user.id, Deck.name == payload.name)
    )
    if exists:
        raise HTTPException(status_code=409, detail="同名卡组已存在，请换一个名称")
    deck = Deck(user_id=user.id, name=payload.name, description=payload.description)
    db.add(deck)
    db.commit()
    db.refresh(deck)
    return _deck_dict(deck, 0, 0)


@router.get("/{deck_id}", summary="卡组详情")
def get_deck(deck_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    deck = owned_deck(db, deck_id, user)
    totals, dues = _counts(db, [deck.id], date.today())
    data = _deck_dict(deck, totals.get(deck.id, 0), dues.get(deck.id, 0))
    return data


@router.patch("/{deck_id}", summary="重命名 / 修改描述")
def update_deck(
    deck_id: int,
    payload: DeckPatch,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    deck = owned_deck(db, deck_id, user)
    if payload.name is not None and payload.name != deck.name:
        exists = db.scalar(
            select(Deck).where(
                Deck.user_id == user.id, Deck.name == payload.name, Deck.id != deck.id
            )
        )
        if exists:
            raise HTTPException(status_code=409, detail="同名卡组已存在，请换一个名称")
        deck.name = payload.name
    if payload.description is not None:
        deck.description = payload.description
    db.commit()
    db.refresh(deck)
    totals, dues = _counts(db, [deck.id], date.today())
    return _deck_dict(deck, totals.get(deck.id, 0), dues.get(deck.id, 0))


@router.delete("/{deck_id}", status_code=204, summary="删除卡组（连同卡片）")
def delete_deck(deck_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    deck = owned_deck(db, deck_id, user)
    db.delete(deck)
    db.commit()

"""卡片接口：增删改查、搜索、AI 结果批量入库、CSV 导入导出。"""
from __future__ import annotations

from datetime import date
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..csv_io import export_cards, parse_csv
from ..db import get_db
from ..deps import current_user, owned_card, owned_deck
from ..models import Card, User
from ..schemas import BulkCardsIn, CardIn, CardPatch, ImportCsvIn

router = APIRouter(tags=["卡片"])

VALID_SOURCES = {"manual", "ai", "csv"}


def card_dict(card: Card) -> dict:
    return {
        "id": card.id,
        "deck_id": card.deck_id,
        "front": card.front,
        "back": card.back,
        "tags": card.tags,
        "source": card.source,
        "ef": round(card.ef, 2),
        "interval_days": card.interval_days,
        "repetitions": card.repetitions,
        "lapses": card.lapses,
        "due_date": card.due_date.isoformat(),
        "last_reviewed_at": (
            card.last_reviewed_at.isoformat(timespec="seconds") if card.last_reviewed_at else None
        ),
        "created_at": card.created_at.isoformat(timespec="seconds"),
    }


@router.get("/api/decks/{deck_id}/cards", summary="卡片列表（支持关键词与标签筛选）")
def list_cards(
    deck_id: int,
    q: str | None = Query(default=None, max_length=100),
    tag: str | None = Query(default=None, max_length=50),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    deck = owned_deck(db, deck_id, user)
    stmt = select(Card).where(Card.deck_id == deck.id)
    if q and q.strip():
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Card.front.like(like), Card.back.like(like), Card.tags.like(like)))
    if tag and tag.strip():
        stmt = stmt.where(Card.tags.like(f"%{tag.strip()}%"))
    cards = db.scalars(stmt.order_by(Card.id.desc())).all()
    return [card_dict(c) for c in cards]


@router.post("/api/decks/{deck_id}/cards", status_code=201, summary="新建卡片")
def create_card(
    deck_id: int,
    payload: CardIn,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    deck = owned_deck(db, deck_id, user)
    card = Card(
        deck_id=deck.id,
        front=payload.front,
        back=payload.back,
        tags=payload.tags,
        source="manual",
        due_date=date.today(),  # 新卡当天即可复习
    )
    db.add(card)
    db.commit()
    db.refresh(card)
    return card_dict(card)


@router.post("/api/decks/{deck_id}/cards/bulk", status_code=201, summary="批量入库（AI 生成结果确认后使用）")
def bulk_create_cards(
    deck_id: int,
    payload: BulkCardsIn,
    source: str = Query(default="ai", max_length=10),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    deck = owned_deck(db, deck_id, user)
    src = source if source in VALID_SOURCES else "ai"
    created: list[Card] = []
    for item in payload.cards:
        card = Card(
            deck_id=deck.id,
            front=item.front,
            back=item.back,
            tags=item.tags,
            source=src,
            due_date=date.today(),
        )
        db.add(card)
        created.append(card)
    db.commit()
    for card in created:
        db.refresh(card)
    return {"created": len(created), "cards": [card_dict(c) for c in created]}


@router.patch("/api/cards/{card_id}", summary="修改卡片")
def update_card(
    card_id: int,
    payload: CardPatch,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    card = owned_card(db, card_id, user)
    if payload.front is not None:
        card.front = payload.front
    if payload.back is not None:
        card.back = payload.back
    if payload.tags is not None:
        card.tags = payload.tags
    db.commit()
    db.refresh(card)
    return card_dict(card)


@router.delete("/api/cards/{card_id}", status_code=204, summary="删除卡片")
def delete_card(
    card_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    card = owned_card(db, card_id, user)
    db.delete(card)
    db.commit()


@router.get("/api/decks/{deck_id}/export.csv", summary="导出卡片为 CSV（UTF-8 BOM）")
def export_deck_csv(
    deck_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    deck = owned_deck(db, deck_id, user)
    cards = db.scalars(select(Card).where(Card.deck_id == deck.id).order_by(Card.id)).all()
    csv_text = export_cards(
        [{"front": c.front, "back": c.back, "tags": c.tags} for c in cards]
    )
    filename = quote(f"{deck.name}.csv")
    return Response(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename=cards.csv; filename*=UTF-8''{filename}"},
    )


@router.post("/api/decks/{deck_id}/import", summary="从 CSV 文本导入卡片")
def import_deck_csv(
    deck_id: int,
    payload: ImportCsvIn,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    deck = owned_deck(db, deck_id, user)
    try:
        rows = parse_csv(payload.csv_text)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    created: list[Card] = []
    for row in rows[:500]:
        card = Card(
            deck_id=deck.id,
            front=row["front"][:500],
            back=row["back"][:2000],
            tags=row["tags"][:200],
            source="csv",
            due_date=date.today(),
        )
        db.add(card)
        created.append(card)
    db.commit()
    return {"created": len(created), "skipped": max(0, len(rows) - 500)}

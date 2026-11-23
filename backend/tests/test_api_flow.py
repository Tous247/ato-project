"""端到端验收测试：直接对应项目书中的 AC-01 ~ AC-11。"""
from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import func, select

from app.db import get_session_factory
from app.models import Card, Review


def _set_due(card_id: int, due: date) -> None:
    """测试辅助：直接改数据库把某张卡片的到期日调整到指定日期。"""
    with get_session_factory()() as session:
        card = session.get(Card, card_id)
        card.due_date = due
        session.commit()


def _new_deck(client, headers, name="计算机网络") -> int:
    resp = client.post("/api/decks", json={"name": name, "description": "第3章"}, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def test_AC01_create_deck_and_counts(client, auth):
    headers = auth()
    deck_id = _new_deck(client, headers)
    decks = client.get("/api/decks", headers=headers).json()
    assert len(decks) == 1
    assert decks[0]["name"] == "计算机网络"
    assert decks[0]["card_count"] == 0
    assert deck_id == decks[0]["id"]


def test_AC02_empty_card_front_returns_chinese_message(client, auth):
    headers = auth()
    deck_id = _new_deck(client, headers)
    resp = client.post(
        f"/api/decks/{deck_id}/cards", json={"front": "   ", "back": "答案"}, headers=headers
    )
    assert resp.status_code == 422
    assert resp.json()["detail"] == "卡片正面不能为空"
    # 未通过校验不应产生数据
    assert client.get(f"/api/decks/{deck_id}/cards", headers=headers).json() == []


def test_AC03_data_survives_engine_restart(client, auth):
    headers = auth()
    deck_id = _new_deck(client, headers)
    for i in range(3):
        client.post(
            f"/api/decks/{deck_id}/cards",
            json={"front": f"问题{i}", "back": f"答案{i}", "tags": "网络"},
            headers=headers,
        )

    # 模拟“关闭并重新打开软件”：丢弃连接与引擎，重新创建应用
    from fastapi.testclient import TestClient

    from app import db as db_module
    from app.main import app

    db_module.reset_engine()
    with TestClient(app) as second:
        cards = second.get(f"/api/decks/{deck_id}/cards", headers=headers).json()
    assert len(cards) == 3
    assert {c["front"] for c in cards} == {"问题0", "问题1", "问题2"}


def test_AC04_queue_only_contains_due_cards(client, auth):
    headers = auth()
    deck_id = _new_deck(client, headers)
    today_card = client.post(
        f"/api/decks/{deck_id}/cards", json={"front": "今天该复习", "back": "A"}, headers=headers
    ).json()
    tomorrow_card = client.post(
        f"/api/decks/{deck_id}/cards", json={"front": "明天再复习", "back": "B"}, headers=headers
    ).json()
    _set_due(tomorrow_card["id"], date.today() + timedelta(days=1))

    queue = client.get("/api/review/queue", headers=headers).json()
    assert queue["total_due"] == 1
    assert [c["id"] for c in queue["cards"]] == [today_card["id"]]


def test_AC05_forgot_resets_schedule(client, auth):
    headers = auth()
    deck_id = _new_deck(client, headers)
    card = client.post(
        f"/api/decks/{deck_id}/cards",
        json={"front": "三次握手", "back": "建立连接"},
        headers=headers,
    ).json()

    first = client.post(
        "/api/review/answer", json={"card_id": card["id"], "quality": 4}, headers=headers
    ).json()
    assert first["interval_days"] == 1

    second = client.post(
        "/api/review/answer", json={"card_id": card["id"], "quality": 4}, headers=headers
    ).json()
    assert second["interval_days"] == 6

    forgot = client.post(
        "/api/review/answer", json={"card_id": card["id"], "quality": 0}, headers=headers
    ).json()
    assert forgot["interval_days"] == 1
    assert forgot["card"]["repetitions"] == 0
    assert forgot["card"]["lapses"] == 1
    assert forgot["ef"] >= 1.3
    assert forgot["next_due"] == (date.today() + timedelta(days=1)).isoformat()


def test_AC09_review_summary_matches_records(client, auth):
    headers = auth()
    deck_id = _new_deck(client, headers)
    card_ids = [
        client.post(
            f"/api/decks/{deck_id}/cards",
            json={"front": f"卡片{i}", "back": f"答案{i}"},
            headers=headers,
        ).json()["id"]
        for i in range(3)
    ]

    plan = [0, 3, 3, 4, 5]
    for index, quality in enumerate(plan):
        resp = client.post(
            "/api/review/answer",
            json={"card_id": card_ids[index % 3], "quality": quality},
            headers=headers,
        )
        assert resp.status_code == 200, resp.text

    summary = client.get("/api/review/today", headers=headers).json()
    assert summary["total"] == len(plan)
    counts = {item["quality"]: item["count"] for item in summary["by_quality"]}
    assert counts == {0: 1, 3: 2, 4: 1, 5: 1}

    with get_session_factory()() as session:
        assert session.scalar(select(func.count(Review.id))) == len(plan)


def test_AC11_stats_consistent_with_database(client, auth):
    headers = auth()
    deck_id = _new_deck(client, headers)
    card = client.post(
        f"/api/decks/{deck_id}/cards", json={"front": "Q", "back": "A"}, headers=headers
    ).json()
    for quality in (4, 0, 5):
        client.post(
            "/api/review/answer",
            json={"card_id": card["id"], "quality": quality},
            headers=headers,
        )

    overview = client.get("/api/stats/overview", headers=headers).json()
    with get_session_factory()() as session:
        db_total = session.scalar(select(func.count(Review.id)))
    assert overview["today_reviews"] == 3 == db_total
    assert overview["series"][-1]["count"] == 3
    assert overview["total_cards"] == 1
    assert overview["accuracy"] == round(2 / 3 * 100, 1)


def test_AC10_csv_export_import_roundtrip(client, auth):
    headers = auth()
    deck_id = _new_deck(client, headers)
    rows = [{"front": f"问题{i}", "back": f"答案{i}", "tags": "复习"} for i in range(10)]
    created = client.post(
        f"/api/decks/{deck_id}/cards/bulk", json={"cards": rows}, headers=headers
    )
    assert created.status_code == 201 and created.json()["created"] == 10

    csv_text = client.get(f"/api/decks/{deck_id}/export.csv", headers=headers).text
    assert csv_text.startswith("\ufeff")

    new_deck_id = _new_deck(client, headers, name="导入测试")
    imported = client.post(
        f"/api/decks/{new_deck_id}/import", json={"csv_text": csv_text}, headers=headers
    )
    assert imported.json()["created"] == 10
    cards = client.get(f"/api/decks/{new_deck_id}/cards", headers=headers).json()
    assert {c["front"] for c in cards} == {r["front"] for r in rows}


def test_bulk_ai_cards_marked_as_ai_source(client, auth):
    headers = auth()
    deck_id = _new_deck(client, headers)
    payload = {"cards": [{"front": "AI问题", "back": "AI答案", "tags": "ai"}]}
    client.post(
        f"/api/decks/{deck_id}/cards/bulk",
        json=payload,
        headers=headers,
        params={"source": "ai"},
    )
    cards = client.get(f"/api/decks/{deck_id}/cards", headers=headers).json()
    assert cards[0]["source"] == "ai"


def test_cross_user_cannot_access_others_deck(client, auth):
    owner = auth("owner")
    deck_id = _new_deck(client, owner)
    intruder = auth("intruder")
    assert client.get(f"/api/decks/{deck_id}", headers=intruder).status_code == 404
    resp = client.post(
        f"/api/decks/{deck_id}/cards", json={"front": "x", "back": "y"}, headers=intruder
    )
    assert resp.status_code == 404


def test_ai_status_reports_no_key_without_leaking(client):
    data = client.get("/api/ai/status").json()
    assert data["enabled"] is False
    assert data["model"] == "deepseek-chat"
    assert data["key_masked"] == ""

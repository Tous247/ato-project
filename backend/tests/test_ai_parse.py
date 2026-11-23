"""DeepSeek 响应解析、清洗与降级的单元测试（不访问真实网络）。"""
from __future__ import annotations

import pytest

from app import ai_client
from app.ai_client import AiError, normalize_cards, parse_ai_response, rule_based_cards

RAW_TEXT = (
    "TCP 三次握手用于建立连接。第一次握手：客户端发送 SYN 报文，进入 SYN_SENT 状态。"
    "第二次握手：服务端回复 SYN+ACK。第三次握手：客户端发送 ACK，连接建立。"
)


def test_parse_plain_json():
    cards = parse_ai_response('{"cards":[{"front":"什么是三次握手？","back":"建立TCP连接的过程"}]}')
    assert cards[0]["front"] == "什么是三次握手？"


def test_parse_fenced_json():
    raw = '这是结果：\n```json\n{"cards":[{"front":"问题A","back":"答案A"}]}\n```\n以上。'
    assert parse_ai_response(raw)[0]["back"] == "答案A"


def test_parse_json_with_surrounding_text():
    raw = '好的，以下是卡片：{"cards":[{"front":"Q1","back":"A1"}]} 希望有帮助'
    assert parse_ai_response(raw)[0]["front"] == "Q1"


def test_parse_bare_list_and_single_object():
    assert parse_ai_response('[{"front":"Q","back":"A"}]')[0]["front"] == "Q"
    assert parse_ai_response('{"front":"Q2","back":"A2"}')[0]["front"] == "Q2"


def test_parse_invalid_raises():
    with pytest.raises(AiError):
        parse_ai_response("抱歉，我无法生成卡片。")


def test_normalize_dedupes_and_drops_empty():
    cards = normalize_cards(
        [
            {"front": "重复问题", "back": "答案"},
            {"front": "重复问题 ", "back": "答案2"},
            {"front": "", "back": "没有正面"},
            {"front": "Q", "back": "A", "tags": ["网络", "基础"]},
        ],
        max_cards=10,
    )
    assert len(cards) == 2
    assert cards[1]["tags"] == "网络,基础"


def test_normalize_respects_max_cards():
    raw = [{"front": f"Q{i}", "back": f"A{i}"} for i in range(20)]
    assert len(normalize_cards(raw, max_cards=5)) == 5


def test_rule_based_cards_extracts_definitions():
    cards = rule_based_cards(RAW_TEXT, max_cards=5)
    assert cards, "规则拆卡至少应产出 1 张卡片"
    assert all(card["front"] and card["back"] for card in cards)
    assert cards[0]["tags"] == "规则生成"


def test_generate_without_key_falls_back_to_rule():
    assert ai_client.config.ai_enabled() is False  # conftest 已清空 Key
    result = ai_client.generate_cards(RAW_TEXT, max_cards=5)
    assert result["mode"] == "rule"
    assert result["cards"]
    assert "API Key" in result["warning"]


def test_generate_with_mocked_deepseek(monkeypatch):
    monkeypatch.setattr(ai_client.config, "ai_enabled", lambda: True)
    monkeypatch.setattr(
        ai_client,
        "call_deepseek",
        lambda text, max_cards=12: (
            '{"cards":[{"front":"三次握手的作用？","back":"建立TCP连接"}]}',
            {},
        ),
    )
    result = ai_client.generate_cards(RAW_TEXT, max_cards=5)
    assert result["mode"] == "deepseek"
    assert result["cards"][0]["front"] == "三次握手的作用？"


def test_generate_falls_back_when_ai_returns_garbage(monkeypatch):
    monkeypatch.setattr(ai_client.config, "ai_enabled", lambda: True)
    monkeypatch.setattr(ai_client, "call_deepseek", lambda text, max_cards=12: ("我不确定", {}))
    result = ai_client.generate_cards(RAW_TEXT, max_cards=5)
    assert result["mode"] == "rule"
    assert "已切换为本地规则拆卡" in result["warning"]


def test_generate_rejects_too_short_text():
    with pytest.raises(ValueError):
        ai_client.generate_cards("太短", max_cards=5)

"""CSV 导入导出测试（含 Excel 兼容性与中文表头）。"""
from __future__ import annotations

import pytest

from app.csv_io import BOM, export_cards, parse_csv


def test_export_has_bom_for_excel():
    text = export_cards([{"front": "问题", "back": "答案", "tags": "网络"}])
    assert text.startswith(BOM)
    assert text.splitlines()[0].lstrip(BOM) == "front,back,tags"
    assert "问题,答案,网络" in text


def test_roundtrip_keeps_all_fields():
    rows = [{"front": f"问题{i}", "back": f"答案{i}", "tags": "复习"} for i in range(50)]
    assert parse_csv(export_cards(rows)) == rows


def test_parse_chinese_headers():
    text = "正面,背面,标签\n什么是TCP,传输控制协议,网络\n"
    assert parse_csv(text)[0]["front"] == "什么是TCP"


def test_parse_without_header():
    parsed = parse_csv("问题A,答案A,标签A\n问题B,答案B,\n")
    assert len(parsed) == 2
    assert parsed[1]["back"] == "答案B"


def test_parse_skips_blank_lines_and_invalid_rows():
    text = "front,back,tags\n\n只有正面,,\n好问题,好答案,标签\n"
    parsed = parse_csv(text)
    assert len(parsed) == 1
    assert parsed[0]["front"] == "好问题"


def test_parse_empty_raises():
    with pytest.raises(ValueError):
        parse_csv("   ")


def test_parse_missing_columns_raises():
    with pytest.raises(ValueError):
        parse_csv("front,tags\n问题,标签\n")

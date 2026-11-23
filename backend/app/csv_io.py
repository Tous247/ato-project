"""CSV 导入导出（UTF-8 BOM，保证 Excel 直接打开中文不乱码）。"""
from __future__ import annotations

import csv
import io

HEADERS = ["front", "back", "tags"]
BOM = "\ufeff"

# 兼容中文表头与常见别名
HEADER_ALIASES = {
    "front": {"front", "正面", "问题", "题目", "question", "q"},
    "back": {"back", "背面", "答案", "answer", "a"},
    "tags": {"tags", "标签", "tag"},
}


def export_cards(cards: list[dict]) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=HEADERS, lineterminator="\r\n")
    writer.writeheader()
    for card in cards:
        writer.writerow(
            {
                "front": card.get("front", ""),
                "back": card.get("back", ""),
                "tags": card.get("tags", ""),
            }
        )
    return BOM + buffer.getvalue()


def _map_header(name: str) -> str | None:
    key = (name or "").strip().lower().lstrip(BOM)
    for field, aliases in HEADER_ALIASES.items():
        if key in aliases:
            return field
    return None


def parse_csv(text: str) -> list[dict]:
    """解析 CSV 文本，返回 [{"front","back","tags"}]。

    - 支持 UTF-8 BOM、中文表头、无表头（按 front,back,tags 顺序）；
    - 跳过空行与缺少正/背面的行；
    - 解析不出任何有效行时抛 ValueError（由接口转成 400）。
    """
    raw = (text or "").lstrip(BOM)
    rows = list(csv.reader(io.StringIO(raw)))
    rows = [row for row in rows if any((cell or "").strip() for cell in row)]
    if not rows:
        raise ValueError("CSV 文件内容为空")

    mapping: dict[int, str] = {}
    start_row = 1
    for index, cell in enumerate(rows[0]):
        field = _map_header(cell)
        if field:
            mapping[index] = field
    if not mapping:
        # 无表头：按约定顺序解析
        mapping = {0: "front", 1: "back", 2: "tags"}
        start_row = 0
    if "front" not in mapping.values() or "back" not in mapping.values():
        raise ValueError("CSV 表头必须包含正面(front)与背面(back)两列")

    cards: list[dict] = []
    for row in rows[start_row:]:
        item = {"front": "", "back": "", "tags": ""}
        for index, field in mapping.items():
            if index < len(row):
                item[field] = (row[index] or "").strip()
        if item["front"] and item["back"]:
            cards.append(item)

    if not cards:
        raise ValueError("CSV 中没有有效的卡片行（正面与背面都不能为空）")
    return cards

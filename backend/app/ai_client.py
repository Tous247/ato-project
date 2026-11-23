"""DeepSeek 卡片生成客户端。

设计要点（对应报告中的“问题处理”）：
1. 解析分三层兜底：直接 json → 剥离 ```json 代码块 → 正则截取第一个 {...}；
2. 超长文本按句子切块（map），逐块生成后去重合并（reduce）；
3. 未配置 Key / 调用失败 / 解析失败时，降级为本地规则拆卡，绝不返回 500 空页面；
4. 日志只打印 Key 的掩码，避免密钥泄漏。
"""
from __future__ import annotations

import json
import logging
import re
import time

import httpx

from . import config

logger = logging.getLogger("studycard.ai")

SYSTEM_PROMPT = "你是一名严谨的学习卡片生成助手，只输出合法 JSON，不输出任何解释性文字。"
MAX_TEXT_CHARS = 20000
CHUNK_CHARS = 900
MAX_CHUNKS = 4


class AiError(Exception):
    """DeepSeek 调用或响应解析失败。"""


def build_prompt(text: str, max_cards: int) -> str:
    return (
        "请从下面的学习材料中抽取关键概念、定义、公式、易错点，生成问答卡片。\n"
        "要求：\n"
        f"1) 生成 5-{max_cards} 张卡片，每张卡片只考一个知识点；\n"
        "2) front 是问题（15-40 字），back 是答案（不超过 120 字）；\n"
        "3) 使用材料中出现的原术语，不要编造材料里没有的内容；\n"
        '4) 严格输出 JSON：{"cards":[{"front":"...","back":"...","tags":["..."]}]}\n'
        "5) 不要输出 JSON 以外的任何文字。\n\n"
        "学习材料：\n" + text
    )


def _candidates(raw: str):
    text = raw.strip()
    if not text:
        return
    yield text
    fenced = re.search(r"```(?:json)?\s*(.+?)```", text, re.S)
    if fenced:
        yield fenced.group(1).strip()
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        yield text[start : end + 1]


def _extract_cards(obj) -> list:
    if isinstance(obj, dict):
        for key in ("cards", "data", "items", "result"):
            value = obj.get(key)
            if isinstance(value, list):
                return value
        if "front" in obj and "back" in obj:  # 单张卡片
            return [obj]
        return []
    if isinstance(obj, list):
        return obj
    return []


def parse_ai_response(raw: str) -> list[dict]:
    """把模型输出解析成卡片字典列表；全部失败抛 AiError。"""
    for candidate in _candidates(raw):
        try:
            obj = json.loads(candidate)
        except (json.JSONDecodeError, TypeError):
            continue
        cards = _extract_cards(obj)
        if cards:
            return cards
    raise AiError("AI 返回内容中未找到合法的 JSON 卡片数组")


def normalize_cards(raw_cards: list, max_cards: int) -> list[dict]:
    """清洗、去重、截断长度。"""
    result: list[dict] = []
    seen: set[str] = set()
    for item in raw_cards:
        if not isinstance(item, dict):
            continue
        front = str(item.get("front") or item.get("question") or "").strip()
        back = str(item.get("back") or item.get("answer") or "").strip()
        if not front or not back:
            continue
        key = re.sub(r"\s+", "", front).lower()
        if key in seen:
            continue
        seen.add(key)
        tags = item.get("tags")
        if isinstance(tags, (list, tuple)):
            tags = ",".join(str(t).strip() for t in tags if str(t).strip())
        result.append(
            {
                "front": front[:500],
                "back": back[:2000],
                "tags": str(tags or "").strip()[:200],
            }
        )
        if len(result) >= max_cards:
            break
    return result


_SPLIT_RE = re.compile(r"[。！？；!?;\n]+")
_SEPARATORS = ("是指", "指的是", "定义为", "称为", "：")


def _split_definition(sentence: str) -> tuple[str, str]:
    """从一句话里切出“术语 + 原句”，用于降级拆卡。"""
    for sep in _SEPARATORS:
        idx = sentence.find(sep)
        if 2 <= idx <= 30:
            return sentence[:idx].strip(), sentence
    idx = sentence.find("是")
    if 2 <= idx <= 20:
        return sentence[:idx].strip(), sentence
    return sentence[:14].strip(), sentence


def rule_based_cards(text: str, max_cards: int = 12) -> list[dict]:
    """本地规则拆卡（降级方案）：按句切分 + 抽取定义式主干。"""
    sentences = [s.strip() for s in _SPLIT_RE.split(text) if len(s.strip()) >= 10]
    cards: list[dict] = []
    seen: set[str] = set()
    for sentence in sentences:
        term, answer = _split_definition(sentence)
        if not term:
            continue
        front = f"「{term}」是什么？"
        if front in seen:
            continue
        seen.add(front)
        cards.append({"front": front, "back": answer, "tags": "规则生成"})
        if len(cards) >= max_cards:
            break
    return cards


def _chunk_text(text: str, size: int = CHUNK_CHARS) -> list[str]:
    """按句子边界把长文本切块，尽量不超过 size 字。"""
    text = text.strip()
    if len(text) <= size:
        return [text]
    chunks: list[str] = []
    buf = ""
    for piece in re.split(r"(?<=[。！？；\n])", text):
        if not piece:
            continue
        if len(buf) + len(piece) <= size:
            buf += piece
        else:
            if buf.strip():
                chunks.append(buf.strip())
            buf = piece[:size]
    if buf.strip():
        chunks.append(buf.strip())
    return chunks


def call_deepseek(text: str, max_cards: int = 12, timeout: float = 60.0) -> tuple[str, dict]:
    """调用 DeepSeek（OpenAI 兼容接口），返回 (content, meta)。"""
    url = f"{config.deepseek_base_url()}/chat/completions"
    payload = {
        "model": config.deepseek_model(),
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_prompt(text, max_cards)},
        ],
        "temperature": 0.3,
        "response_format": {"type": "json_object"},
    }
    headers = {
        "Authorization": f"Bearer {config.deepseek_api_key()}",
        "Content-Type": "application/json",
    }
    started = time.perf_counter()
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(url, json=payload, headers=headers)
    except httpx.HTTPError as exc:
        elapsed = int((time.perf_counter() - started) * 1000)
        logger.warning(
            "DeepSeek 网络异常 model=%s key=%s elapsed=%sms err=%s",
            config.deepseek_model(), config.masked_api_key(), elapsed, exc,
        )
        raise AiError(f"网络请求失败：{exc}") from exc

    elapsed = int((time.perf_counter() - started) * 1000)
    if resp.status_code != 200:
        snippet = resp.text[:200].replace("\n", " ")
        logger.warning(
            "DeepSeek 返回非 200 status=%s elapsed=%sms body=%s",
            resp.status_code, elapsed, snippet,
        )
        raise AiError(f"DeepSeek 返回 HTTP {resp.status_code}：{snippet}")

    data = resp.json()
    try:
        content = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise AiError("DeepSeek 响应结构异常，未找到 choices[0].message.content") from exc

    usage = data.get("usage") or {}
    meta = {
        "model": data.get("model") or config.deepseek_model(),
        "prompt_tokens": usage.get("prompt_tokens"),
        "completion_tokens": usage.get("completion_tokens"),
        "total_tokens": usage.get("total_tokens"),
        "elapsed_ms": elapsed,
        "key": config.masked_api_key(),
    }
    logger.info(
        "DeepSeek 调用成功 model=%s key=%s elapsed=%sms tokens=%s",
        meta["model"], meta["key"], elapsed, meta["total_tokens"],
    )
    return content, meta


def generate_cards(text: str, max_cards: int = 12) -> dict:
    """统一入口：返回 {"mode", "cards", "attempts", "warning"}，永不抛 500。"""
    text = (text or "").strip()[:MAX_TEXT_CHARS]
    if len(text) < 10:
        raise ValueError("学习材料内容不能为空或过短（至少 10 个字）")

    if not config.ai_enabled():
        return {
            "mode": "rule",
            "cards": rule_based_cards(text, max_cards),
            "attempts": 0,
            "warning": "未检测到有效的 DeepSeek API Key，已切换为本地规则拆卡（质量较低，建议配置 Key 后重试）",
        }

    chunks = _chunk_text(text)[:MAX_CHUNKS]
    collected: list[dict] = []
    errors: list[str] = []
    per_chunk = max(3, max_cards // max(1, len(chunks)) + 1)

    for index, chunk in enumerate(chunks, start=1):
        try:
            content, _meta = call_deepseek(chunk, max_cards=per_chunk)
            collected.extend(parse_ai_response(content))
        except (AiError, ValueError, httpx.HTTPError) as exc:
            errors.append(f"第{index}段：{exc}")
            logger.warning("第%d段生成失败：%s", index, exc)
        except Exception as exc:  # 兜底：未知异常也不中断整体流程
            errors.append(f"第{index}段：未知错误 {type(exc).__name__}")
            logger.exception("第%d段生成出现未知异常", index)

    cards = normalize_cards(collected, max_cards)
    if cards:
        return {
            "mode": "deepseek",
            "cards": cards,
            "attempts": len(chunks),
            "warning": ("部分分段生成失败，已使用剩余结果：" + errors[0]) if errors else None,
        }

    reason = errors[0] if errors else "AI 未返回可解析的卡片"
    return {
        "mode": "rule",
        "cards": rule_based_cards(text, max_cards),
        "attempts": len(chunks),
        "warning": f"DeepSeek 生成失败（{reason}），已切换为本地规则拆卡",
    }

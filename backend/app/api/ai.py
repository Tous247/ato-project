"""AI 生成接口：调用 DeepSeek 从学习材料生成卡片，失败自动降级。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from .. import ai_client, config
from ..deps import current_user
from ..models import User
from ..schemas import AiGenerateIn

router = APIRouter(prefix="/api/ai", tags=["AI 生成"])


@router.get("/status", summary="AI 服务状态（用于页面提示与截图取证）")
def status():
    return {
        "enabled": config.ai_enabled(),          # 是否配置了有效 Key
        "model": config.deepseek_model(),
        "base_url": config.deepseek_base_url(),
        "key_masked": config.masked_api_key(),    # 永远只返回掩码
    }


@router.post("/generate", summary="从学习材料生成卡片（未配置 Key 时走本地规则）")
def generate(payload: AiGenerateIn, user: User = Depends(current_user)):
    try:
        return ai_client.generate_cards(payload.text, payload.max_cards)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # 兜底，避免前端白屏
        raise HTTPException(status_code=500, detail=f"生成失败：{exc}") from exc

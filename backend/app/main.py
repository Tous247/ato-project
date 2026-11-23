"""FastAPI 应用入口：注册路由、统一中文校验提示、托管前端构建产物。"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import config
from .api import ai, auth, cards, decks, review, stats
from .db import init_db

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s %(levelname)s [%(name)s] %(message)s"
)
logger = logging.getLogger("studycard")

# 校验错误的字段 → 中文名，用于生成“卡片正面不能为空”这类可读提示
FIELD_LABELS = {
    "front": "卡片正面",
    "back": "卡片背面",
    "tags": "标签",
    "name": "卡组名称",
    "description": "卡组描述",
    "username": "用户名",
    "password": "密码",
    "text": "学习材料内容",
    "quality": "评价档位",
    "card_id": "卡片",
    "cards": "卡片列表",
    "csv_text": "CSV 内容",
    "max_cards": "卡片数量上限",
}


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    logger.info("数据库就绪：%s", config.db_path())
    logger.info(
        "DeepSeek 配置：enabled=%s model=%s key=%s",
        config.ai_enabled(),
        config.deepseek_model(),
        config.masked_api_key() or "未配置",
    )
    yield


def _validation_message(err: dict) -> str:
    loc = [str(x) for x in err.get("loc", ()) if x not in ("body", "query", "path")]
    field = loc[-1] if loc else ""
    label = FIELD_LABELS.get(field, field or "参数")
    etype = err.get("type", "")

    if etype == "missing":
        return f"{label}不能为空"
    if etype == "string_too_short":
        if field == "password":
            return "密码不能为空，且长度至少 6 位"
        return f"{label}不能为空" if field in ("front", "back", "name", "username", "text", "csv_text") else f"{label}长度不足"
    if etype == "value_error":
        msg = str(err.get("msg", "")).replace("Value error, ", "")
        return msg or f"{label}不合法"
    return f"{label}不合法（{etype}）"


def create_app() -> FastAPI:
    app = FastAPI(
        title="学卡 AI API",
        description="AI 学习卡片生成与 SM-2 记忆系统（课程作业：生成式人工智能应用基础二）",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(RequestValidationError)
    async def _handle_validation(_request: Request, exc: RequestValidationError):
        messages: list[str] = []
        for err in exc.errors():
            message = _validation_message(err)
            if message not in messages:
                messages.append(message)
        detail = "；".join(messages) or "请求参数不合法"
        return JSONResponse(status_code=422, content={"detail": detail})

    app.include_router(auth.router)
    app.include_router(decks.router)
    app.include_router(cards.router)
    app.include_router(review.router)
    app.include_router(ai.router)
    app.include_router(stats.router)

    @app.get("/api/health", tags=["运维"], summary="健康检查（含 AI 配置状态）")
    def health():
        return {
            "status": "ok",
            "version": app.version,
            "ai_enabled": config.ai_enabled(),
            "model": config.deepseek_model(),
            "api_key_masked": config.masked_api_key(),
            "db_path": config.db_path(),
            "frontend_built": config.frontend_dist().exists(),
        }

    dist = config.frontend_dist()
    if dist.exists():
        # 前端构建产物与后端同源托管：浏览器访问 http://127.0.0.1:8000 即可
        app.mount("/", StaticFiles(directory=str(dist), html=True), name="frontend")
    else:

        @app.get("/", include_in_schema=False)
        def _not_built():
            return JSONResponse(
                status_code=200,
                content={
                    "message": "前端尚未构建。请先进入 frontend 目录执行 npm install 和 npm run build；"
                    "开发模式可直接访问 http://127.0.0.1:5173"
                },
            )

    return app


app = create_app()

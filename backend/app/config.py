"""全局配置：读取 .env（极简实现，避免引入 python-dotenv 依赖）。"""
from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent  # backend/
PROJECT_ROOT = BASE_DIR.parent                     # 项目根目录 D:\browserDownload\Ato


def load_env(path: Path | None = None) -> None:
    """把 backend/.env 中的键值写入环境变量（已存在的环境变量优先）。"""
    env_file = path or BASE_DIR / ".env"
    if not env_file.exists():
        return
    for raw in env_file.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_env()


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def deepseek_api_key() -> str:
    return _env("DEEPSEEK_API_KEY")


def deepseek_base_url() -> str:
    return _env("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/")


def deepseek_model() -> str:
    return _env("DEEPSEEK_MODEL", "deepseek-chat")


def ai_enabled() -> bool:
    """是否具备真实调用 DeepSeek 的条件（Key 必须是看起来有效的值）。"""
    key = deepseek_api_key()
    return bool(key) and not key.startswith("sk-请替换")


def masked_api_key() -> str:
    """用于界面/日志展示，绝不返回完整 Key。"""
    key = deepseek_api_key()
    if not key:
        return ""
    if len(key) <= 8:
        return "****"
    return f"{key[:6]}****{key[-4:]}"


def secret_key() -> str:
    return _env("SECRET_KEY", "dev-secret-please-change")


def token_ttl_hours() -> int:
    try:
        return int(_env("TOKEN_TTL_HOURS", "168"))
    except ValueError:
        return 168


def db_path() -> str:
    return _env("STUDYCARD_DB", str(BASE_DIR / "studycard.db"))


def frontend_dist() -> Path:
    """前端构建产物目录（npm run build 之后存在）。"""
    return PROJECT_ROOT / "frontend" / "dist"

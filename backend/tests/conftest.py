"""pytest 共享配置：隔离测试数据库、清理数据、提供带登录态的客户端。"""
from __future__ import annotations

import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import pytest  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def isolated_db(tmp_path_factory):
    """整个测试会话使用独立的 SQLite 文件，绝不污染开发数据库。"""
    db_file = tmp_path_factory.mktemp("db") / "test_studycard.db"
    os.environ["STUDYCARD_DB"] = str(db_file)
    os.environ.pop("DEEPSEEK_API_KEY", None)  # 单元测试不访问真实 DeepSeek

    from app import db as db_module

    db_module.reset_engine()
    db_module.init_db()
    yield db_file
    db_module.reset_engine()


@pytest.fixture(autouse=True)
def clean_tables(isolated_db):
    """每个用例开始前清空所有表，保证用例之间互不影响。"""
    from app import models  # noqa: F401
    from app.db import Base, get_engine

    with get_engine().begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(table.delete())
    yield


@pytest.fixture()
def client():
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def auth(client):
    """注册一个用户并返回带 Bearer 令牌的请求头。"""

    def _make(username: str = "student", password: str = "pass123456") -> dict[str, str]:
        resp = client.post(
            "/api/auth/register", json={"username": username, "password": password}
        )
        assert resp.status_code == 200, resp.text
        return {"Authorization": f"Bearer {resp.json()['token']}"}

    return _make

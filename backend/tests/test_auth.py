"""账号与权限测试。"""
from __future__ import annotations


def test_register_then_me(client):
    resp = client.post("/api/auth/register", json={"username": "xiaoli", "password": "pass123456"})
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["user"]["username"] == "xiaoli"
    assert data["token"]

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {data['token']}"})
    assert me.status_code == 200
    assert me.json()["username"] == "xiaoli"


def test_duplicate_username_rejected(client):
    client.post("/api/auth/register", json={"username": "xiaoli", "password": "pass123456"})
    resp = client.post("/api/auth/register", json={"username": "xiaoli", "password": "pass123456"})
    assert resp.status_code == 409
    assert "已被注册" in resp.json()["detail"]


def test_wrong_password_rejected(client):
    client.post("/api/auth/register", json={"username": "xiaoli", "password": "pass123456"})
    resp = client.post("/api/auth/login", json={"username": "xiaoli", "password": "wrong-password"})
    assert resp.status_code == 401
    assert resp.json()["detail"] == "用户名或密码错误"


def test_short_password_message_is_chinese(client):
    resp = client.post("/api/auth/register", json={"username": "xiaoli", "password": "123"})
    assert resp.status_code == 422
    assert "密码" in resp.json()["detail"]


def test_api_requires_token(client):
    assert client.get("/api/decks").status_code == 401
    bad = {"Authorization": "Bearer bad.token"}
    assert client.get("/api/decks", headers=bad).status_code == 401


def test_token_grants_access(client, auth):
    headers = auth()
    assert client.get("/api/decks", headers=headers).status_code == 200
    assert client.get("/api/decks").status_code == 401

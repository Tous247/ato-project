"""账号相关接口：注册、登录、获取当前用户。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import config
from ..db import get_db
from ..deps import current_user
from ..models import User
from ..schemas import LoginIn, RegisterIn
from ..security import create_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["账号"])


def _auth_payload(user: User) -> dict:
    return {
        "token": create_token(user.id, config.secret_key(), config.token_ttl_hours()),
        "user": {"id": user.id, "username": user.username},
    }


@router.post("/register", summary="注册并直接登录")
def register(payload: RegisterIn, db: Session = Depends(get_db)):
    if db.scalar(select(User).where(User.username == payload.username)):
        raise HTTPException(status_code=409, detail="该用户名已被注册，请换一个")
    user = User(username=payload.username, password_hash=hash_password(payload.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return _auth_payload(user)


@router.post("/login", summary="登录")
def login(payload: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.username == payload.username))
    if user is None or not verify_password(payload.password, user.password_hash):
        # 不区分“用户不存在”和“密码错误”，避免撞库探测
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    return _auth_payload(user)


@router.get("/me", summary="当前登录用户")
def me(user: User = Depends(current_user)):
    return {"id": user.id, "username": user.username}

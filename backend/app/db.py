"""数据库引擎与会话管理（SQLite + SQLAlchemy 2.x）。"""
from __future__ import annotations

from pathlib import Path
from typing import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from . import config


class Base(DeclarativeBase):
    pass


_engine = None
_session_factory = None


def get_engine():
    """惰性创建引擎，便于测试时通过环境变量切换数据库文件。"""
    global _engine
    if _engine is None:
        path = Path(config.db_path())
        path.parent.mkdir(parents=True, exist_ok=True)
        _engine = create_engine(
            f"sqlite:///{path.as_posix()}",
            connect_args={"check_same_thread": False},
            future=True,
        )

        # SQLite 默认不启用外键约束，这里显式打开，保证级联删除生效
        @event.listens_for(_engine, "connect")
        def _fk_pragma(dbapi_conn, _record):  # pragma: no cover - 连接级钩子
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return _engine


def get_session_factory():
    global _session_factory
    if _session_factory is None:
        _session_factory = sessionmaker(
            bind=get_engine(), autoflush=False, expire_on_commit=False
        )
    return _session_factory


def get_db() -> Iterator[Session]:
    """FastAPI 依赖：每个请求一个会话。"""
    db = get_session_factory()()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """首次运行自动建表（无需手工执行 SQL）。"""
    from . import models  # noqa: F401  确保模型已注册到 Base.metadata

    Base.metadata.create_all(get_engine())


def reset_engine() -> None:
    """丢弃当前引擎（测试中切换数据库文件时使用）。"""
    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_factory = None

"""请求/响应数据结构（pydantic v2）。"""
from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

from .srs import VALID_QUALITIES


class RegisterIn(BaseModel):
    username: str = Field(min_length=2, max_length=32)
    password: str = Field(min_length=6, max_length=64)

    @field_validator("username", "password", mode="before")
    @classmethod
    def _strip(cls, v):
        return v.strip() if isinstance(v, str) else v


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=32)
    password: str = Field(min_length=1, max_length=64)

    @field_validator("username", mode="before")
    @classmethod
    def _strip(cls, v):
        return v.strip() if isinstance(v, str) else v


class DeckIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    description: str = Field(default="", max_length=255)

    @field_validator("name", "description", mode="before")
    @classmethod
    def _strip(cls, v):
        return v.strip() if isinstance(v, str) else v


class DeckPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=60)
    description: str | None = Field(default=None, max_length=255)

    @field_validator("name", "description", mode="before")
    @classmethod
    def _strip(cls, v):
        return v.strip() if isinstance(v, str) else v


class CardIn(BaseModel):
    front: str = Field(min_length=1, max_length=500)
    back: str = Field(min_length=1, max_length=2000)
    tags: str = Field(default="", max_length=200)

    @field_validator("front", "back", "tags", mode="before")
    @classmethod
    def _strip(cls, v):
        return v.strip() if isinstance(v, str) else v


class CardPatch(BaseModel):
    front: str | None = Field(default=None, min_length=1, max_length=500)
    back: str | None = Field(default=None, min_length=1, max_length=2000)
    tags: str | None = Field(default=None, max_length=200)

    @field_validator("front", "back", "tags", mode="before")
    @classmethod
    def _strip(cls, v):
        return v.strip() if isinstance(v, str) else v


class BulkCardsIn(BaseModel):
    cards: list[CardIn] = Field(min_length=1, max_length=200)


class AnswerIn(BaseModel):
    card_id: int
    quality: int

    @field_validator("quality")
    @classmethod
    def _check_quality(cls, v: int) -> int:
        if v not in VALID_QUALITIES:
            raise ValueError("评价只能是 0(忘记)/3(模糊)/4(记得)/5(简单)")
        return v


class AiGenerateIn(BaseModel):
    text: str = Field(min_length=10, max_length=20000)
    max_cards: int = Field(default=12, ge=1, le=30)

    @field_validator("text", mode="before")
    @classmethod
    def _strip(cls, v):
        return v.strip() if isinstance(v, str) else v


class ImportCsvIn(BaseModel):
    csv_text: str = Field(min_length=1, max_length=500000)

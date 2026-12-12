"""Saved AI assistant conversations, scoped strictly to the signed-in user."""

from datetime import datetime, timezone
import secrets
from typing import Any

from fastapi import HTTPException, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from .db import AiChatRow
from .i18n import T

MAX_CHATS_PER_USER = 50
MAX_MESSAGES_PER_CHAT = 100
MAX_TITLE_LEN = 120


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(value: datetime) -> datetime:
    # SQLite returns naive datetimes; treat them as UTC so the browser reads the right time.
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _derive_title(messages: list[dict[str, Any]], explicit: str | None = None) -> str:
    raw = (explicit or "").strip()
    if not raw:
        for m in messages:
            if m.get("role") == "user" and isinstance(m.get("text"), str) and m["text"].strip():
                raw = m["text"].strip()
                break
    raw = " ".join(raw.split())
    if not raw:
        return T("Cuộc trò chuyện mới", "New conversation")
    if len(raw) > MAX_TITLE_LEN:
        return raw[: MAX_TITLE_LEN - 1].rstrip() + "…"
    return raw


class AiChatSummary(BaseModel):
    id: str
    title: str
    message_count: int
    created_at: datetime
    updated_at: datetime


class AiChatDetail(AiChatSummary):
    messages: list[dict[str, Any]]


class AiChatSaveIn(BaseModel):
    title: str | None = Field(default=None, max_length=140)
    messages: list[dict[str, Any]] = Field(min_length=1, max_length=MAX_MESSAGES_PER_CHAT)

    @field_validator("messages")
    @classmethod
    def _clean_messages(cls, value: list[dict[str, Any]]) -> list[dict[str, Any]]:
        cleaned: list[dict[str, Any]] = []
        for item in value:
            if not isinstance(item, dict):
                continue
            role = item.get("role")
            if role not in ("user", "assistant"):
                continue
            text = item.get("text")
            if not isinstance(text, str):
                continue
            cleaned.append(item)
        if not cleaned:
            raise ValueError(T("Đoạn chat cần ít nhất một tin nhắn hợp lệ", "Conversation needs at least one valid message"))
        return cleaned


class AiChatRenameIn(BaseModel):
    title: str = Field(min_length=1, max_length=140)

    @field_validator("title")
    @classmethod
    def _strip_title(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError(T("Tiêu đề không được để trống", "Title cannot be empty"))
        return cleaned[:MAX_TITLE_LEN]


def _to_summary(row: AiChatRow) -> AiChatSummary:
    msgs = row.messages if isinstance(row.messages, list) else []
    return AiChatSummary(
        id=row.id,
        title=row.title,
        message_count=len(msgs),
        created_at=_aware(row.created_at),
        updated_at=_aware(row.updated_at),
    )


def _to_detail(row: AiChatRow) -> AiChatDetail:
    msgs = row.messages if isinstance(row.messages, list) else []
    return AiChatDetail(
        id=row.id,
        title=row.title,
        message_count=len(msgs),
        created_at=_aware(row.created_at),
        updated_at=_aware(row.updated_at),
        messages=msgs,
    )


_ensured_binds: set[int] = set()


def _ensure_table(session: Session) -> None:
    """Create the ai_chats table if Alembic migration 0010 has not been run yet."""
    bind = session.get_bind()
    key = id(bind)
    if key in _ensured_binds:
        return
    AiChatRow.__table__.create(bind=bind, checkfirst=True)
    _ensured_binds.add(key)


def _get_owned(session: Session, user_id: int, chat_id: str) -> AiChatRow:
    _ensure_table(session)
    row = session.get(AiChatRow, chat_id)
    if row is None or row.user_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=T("Không tìm thấy cuộc trò chuyện", "Conversation not found"),
        )
    return row


def list_for(session: Session, user_id: int) -> list[AiChatSummary]:
    _ensure_table(session)
    rows = session.scalars(
        select(AiChatRow)
        .where(AiChatRow.user_id == user_id)
        .order_by(desc(AiChatRow.updated_at))
        .limit(MAX_CHATS_PER_USER)
    ).all()
    return [_to_summary(r) for r in rows]


def get_for(session: Session, user_id: int, chat_id: str) -> AiChatDetail:
    return _to_detail(_get_owned(session, user_id, chat_id))


def create_for(session: Session, user_id: int, data: AiChatSaveIn) -> AiChatDetail:
    _ensure_table(session)
    now = _now()
    row = AiChatRow(
        id=secrets.token_hex(8),
        user_id=user_id,
        title=_derive_title(data.messages, data.title),
        messages=data.messages,
        created_at=now,
        updated_at=now,
    )
    session.add(row)
    session.flush()

    # Keep only the newest MAX_CHATS_PER_USER conversations per user.
    overflow = session.scalars(
        select(AiChatRow)
        .where(AiChatRow.user_id == user_id)
        .order_by(desc(AiChatRow.updated_at))
        .offset(MAX_CHATS_PER_USER)
    ).all()
    for old in overflow:
        session.delete(old)

    session.commit()
    session.refresh(row)
    return _to_detail(row)


def update_for(session: Session, user_id: int, chat_id: str, data: AiChatSaveIn) -> AiChatDetail:
    row = _get_owned(session, user_id, chat_id)
    row.messages = data.messages
    if data.title is not None and data.title.strip():
        row.title = _derive_title(data.messages, data.title)
    row.updated_at = _now()
    session.commit()
    session.refresh(row)
    return _to_detail(row)


def rename_for(session: Session, user_id: int, chat_id: str, title: str) -> AiChatSummary:
    row = _get_owned(session, user_id, chat_id)
    row.title = title
    row.updated_at = _now()
    session.commit()
    session.refresh(row)
    return _to_summary(row)


def delete_for(session: Session, user_id: int, chat_id: str) -> None:
    row = _get_owned(session, user_id, chat_id)
    session.delete(row)
    session.commit()

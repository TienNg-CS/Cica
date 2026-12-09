"""Profile pictures. The browser crops and shrinks the image before upload, so they stay small."""

import secrets

from fastapi import HTTPException, status
from sqlalchemy import delete
from sqlalchemy.orm import Session

from .i18n import T
from .db import AvatarRow, UserRow

MAX_BYTES = 300 * 1024

# Content type -> how the file must start (checked, not trusted from the header alone).
SIGNATURES = {
    "image/jpeg": (b"\xff\xd8\xff",),
    "image/png": (b"\x89PNG\r\n\x1a\n",),
    "image/webp": (b"RIFF",),
}


def _check(data: bytes, content_type: str) -> str:
    content_type = content_type.split(";")[0].strip().lower()
    if content_type not in SIGNATURES:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, T("Chỉ nhận ảnh JPEG, PNG hoặc WebP", "Only JPEG, PNG or WebP images are accepted"))
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, T("Chưa có ảnh", "No image provided"))
    if len(data) > MAX_BYTES:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, T("Ảnh quá lớn (tối đa 300KB)", "Image is too large (max 300KB)"))
    ok = any(data.startswith(sig) for sig in SIGNATURES[content_type])
    if content_type == "image/webp":
        ok = ok and data[8:12] == b"WEBP"
    if not ok:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, T("Tệp không phải ảnh hợp lệ", "The file is not a valid image"))
    return content_type


def replace(session: Session, user: UserRow, data: bytes, content_type: str) -> None:
    kind = _check(data, content_type)
    session.execute(delete(AvatarRow).where(AvatarRow.user_id == user.id))
    avatar_id = secrets.token_hex(16)
    session.add(AvatarRow(id=avatar_id, user_id=user.id, content_type=kind, data=data))
    user.avatar_id = avatar_id
    session.commit()


def remove(session: Session, user: UserRow) -> None:
    session.execute(delete(AvatarRow).where(AvatarRow.user_id == user.id))
    user.avatar_id = None
    session.commit()


def get(session: Session, avatar_id: str) -> AvatarRow | None:
    return session.get(AvatarRow, avatar_id) if len(avatar_id) == 32 else None

"""Checks around the AI label reader: uploaded photos, and the daily limits that cap its cost."""

import base64
import binascii
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .avatars import SIGNATURES
from .config import settings
from .db import LabelReadRow
from .i18n import T
from .label_reader import LabelDraft, LabelImage
from .models import Detected

MAX_IMAGE_BYTES = 4 * 1024 * 1024
# Longest base64 text that can decode to MAX_IMAGE_BYTES; anything longer is rejected before decoding.
_MAX_BASE64 = (MAX_IMAGE_BYTES + 2) // 3 * 4


class ImageIn(BaseModel):
    media_type: str
    data: str  # base64, no "data:" prefix


class LabelReadRequest(BaseModel):
    front: ImageIn
    back: ImageIn


class LabelReadResult(Detected):
    draft: LabelDraft


def _too_large() -> HTTPException:
    return HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, T("Ảnh quá lớn (tối đa 4MB)", "Image is too large (max 4MB)"))


def _invalid() -> HTTPException:
    return HTTPException(status.HTTP_400_BAD_REQUEST, T("Tệp không phải ảnh hợp lệ", "The file is not a valid image"))


def decode_image(img: ImageIn) -> LabelImage:
    media_type = img.media_type.split(";")[0].strip().lower()
    if media_type not in SIGNATURES:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, T("Chỉ nhận ảnh JPEG, PNG hoặc WebP", "Only JPEG, PNG or WebP images are accepted")
        )
    if len(img.data) > _MAX_BASE64:
        raise _too_large()
    try:
        data = base64.b64decode(img.data, validate=True)
    except (binascii.Error, ValueError):
        raise _invalid() from None
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, T("Chưa có ảnh", "No image provided"))
    if len(data) > MAX_IMAGE_BYTES:
        raise _too_large()
    ok = any(data.startswith(sig) for sig in SIGNATURES[media_type])
    if media_type == "image/webp":
        ok = ok and data[8:12] == b"WEBP"
    if not ok:
        raise _invalid()
    return LabelImage(data=data, media_type=media_type)


def _since() -> datetime:
    return datetime.now(timezone.utc) - timedelta(hours=24)


def check_quota(session: Session, user_id: int) -> None:
    since = _since()
    mine = session.scalar(
        select(func.count()).where(LabelReadRow.user_id == user_id, LabelReadRow.created_at >= since)
    ) or 0
    if mine >= settings.label_reads_per_day:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            T("Bạn đã dùng hết lượt đọc ảnh hôm nay, hãy nhập tay nhé.", "You have used all of today's photo reads. Please enter the product by hand."),
        )
    everyone = session.scalar(select(func.count()).where(LabelReadRow.created_at >= since)) or 0
    if everyone >= settings.label_reads_global_per_day:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            T("Hôm nay hệ thống đã hết lượt đọc ảnh, hãy nhập tay nhé.", "Photo reading is used up for today. Please enter the product by hand."),
        )


def record(session: Session, user_id: int) -> None:
    # Timestamp set here so it compares with _since() the same way on SQLite and PostgreSQL.
    session.add(LabelReadRow(user_id=user_id, created_at=datetime.now(timezone.utc)))
    session.commit()

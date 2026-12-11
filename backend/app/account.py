"""Account settings: preferences, signed-in devices and deleting the account."""

import re
from datetime import date, datetime, timezone
from typing import Literal

from fastapi import HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from . import auth
from .db import AuthSessionRow, Base, UserRow
from .i18n import T

# ---------------------------------------------------------------- preferences


class Preferences(BaseModel):
    language: Literal["vi", "en"] | None = None  # None: keep whatever the browser uses
    theme: Literal["system", "light", "dark"] = "system"
    motion: Literal["system", "reduce"] = "system"
    # Show "what to use today" from the weekly plan on the home page.
    show_today: bool = True
    # Email the account when its password is changed or reset.
    security_emails: bool = True


def get_preferences(user: UserRow) -> Preferences:
    return Preferences.model_validate(user.preferences or {})


def set_preferences(session: Session, user: UserRow, prefs: Preferences) -> Preferences:
    # The same column also holds the personal info (below), so keep what is already there.
    user.preferences = {**(user.preferences or {}), **prefs.model_dump(mode="json")}
    session.commit()
    return prefs


# ---------------------------------------------------------------- personal info
# Stored under its own key in the preferences column, so it needs no database migration.


class PersonalInfo(BaseModel):
    name: str = Field(default="", max_length=80)
    birthday: date | None = None
    gender: Literal["", "female", "male", "other"] = ""
    city: str = Field(default="", max_length=80)


def get_info(user: UserRow) -> PersonalInfo:
    return PersonalInfo.model_validate((user.preferences or {}).get("personal_info", {}))


def set_info(session: Session, user: UserRow, info: PersonalInfo) -> PersonalInfo:
    # Assign a new dict: SQLAlchemy does not notice changes made inside the old one.
    user.preferences = {**(user.preferences or {}), "personal_info": info.model_dump(mode="json")}
    session.commit()
    return info


# ---------------------------------------------------------------- devices

PUBLIC_ID_LENGTH = 16


class DeviceSession(BaseModel):
    id: str  # first characters of the token hash; enough to tell sessions apart, useless to sign in
    current: bool
    device: Literal["desktop", "mobile", "tablet"]
    browser: str
    os: str
    created_at: datetime
    last_used_at: datetime | None


def describe_user_agent(ua: str | None) -> tuple[str, str, str]:
    """(device, browser, os) from a User-Agent header, good enough for a device list."""
    ua = ua or ""
    low = ua.lower()
    if "ipad" in low or ("android" in low and "mobile" not in low) or "tablet" in low:
        device = "tablet"
    elif "mobi" in low or "iphone" in low or "android" in low:
        device = "mobile"
    else:
        device = "desktop"
    browser = next(
        (
            name
            for pattern, name in [
                (r"edg(e|a|ios)?/", "Edge"),
                (r"opr/|opera", "Opera"),
                (r"samsungbrowser", "Samsung Internet"),
                (r"coc_coc_browser", "Cốc Cốc"),
                (r"firefox|fxios", "Firefox"),
                (r"chrome|crios|chromium", "Chrome"),
                (r"safari", "Safari"),
            ]
            if re.search(pattern, low)
        ),
        T("Trình duyệt khác", "Other browser"),
    )
    os_name = next(
        (
            name
            for pattern, name in [
                (r"iphone|ipad|ipod", "iOS"),
                (r"android", "Android"),
                (r"windows", "Windows"),
                (r"cros", "ChromeOS"),
                (r"mac os|macintosh", "macOS"),
                (r"linux", "Linux"),
            ]
            if re.search(pattern, low)
        ),
        T("Không rõ hệ điều hành", "Unknown OS"),
    )
    return device, browser, os_name


def _aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def list_sessions(session: Session, user: UserRow, token: str) -> list[DeviceSession]:
    current_hash = auth.token_hash(token)
    now = datetime.now(timezone.utc)
    rows = session.scalars(select(AuthSessionRow).where(AuthSessionRow.user_id == user.id)).all()
    out = []
    for row in rows:
        if _aware(row.expires_at) <= now:
            continue
        device, browser, os_name = describe_user_agent(row.user_agent)
        out.append(
            DeviceSession(
                id=row.token_hash[:PUBLIC_ID_LENGTH],
                current=row.token_hash == current_hash,
                device=device,
                browser=browser,
                os=os_name,
                created_at=_aware(row.created_at),
                last_used_at=_aware(row.last_used_at),
            )
        )
    # This device first, then the most recently used.
    epoch = datetime.min.replace(tzinfo=timezone.utc)
    out.sort(key=lambda d: (not d.current, -(d.last_used_at or d.created_at or epoch).timestamp()))
    return out


def revoke_session(session: Session, user: UserRow, public_id: str) -> None:
    if len(public_id) != PUBLIC_ID_LENGTH:
        raise HTTPException(status.HTTP_404_NOT_FOUND, T("Không tìm thấy phiên đăng nhập", "Session not found"))
    rows = session.scalars(
        select(AuthSessionRow).where(AuthSessionRow.user_id == user.id, AuthSessionRow.token_hash.startswith(public_id))
    ).all()
    if not rows:
        raise HTTPException(status.HTTP_404_NOT_FOUND, T("Không tìm thấy phiên đăng nhập", "Session not found"))
    for row in rows:
        session.delete(row)
    session.commit()


def revoke_other_sessions(session: Session, user: UserRow, token: str) -> int:
    result = session.execute(
        delete(AuthSessionRow).where(AuthSessionRow.user_id == user.id, AuthSessionRow.token_hash != auth.token_hash(token))
    )
    session.commit()
    return result.rowcount or 0


# ---------------------------------------------------------------- delete account


class DeleteAccountRequest(BaseModel):
    confirm_email: str
    password: str | None = None


def delete_account(session: Session, user: UserRow, request: DeleteAccountRequest) -> None:
    if request.confirm_email.strip().lower() != user.email.lower():
        raise HTTPException(status.HTTP_400_BAD_REQUEST, T("Email xác nhận không khớp", "The confirmation email does not match"))
    if auth.has_password(user) and not (request.password and auth.verify_password(request.password, user.password_hash)):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, T("Mật khẩu không đúng", "Wrong password"))
    # Remove everything that belongs to the user. Done table by table rather than relying on
    # ON DELETE CASCADE, which SQLite does not enforce unless it is switched on.
    for table in reversed(Base.metadata.sorted_tables):
        for column in table.columns:
            if any(fk.column.table.name == UserRow.__tablename__ for fk in column.foreign_keys):
                session.execute(delete(table).where(column == user.id))
    session.delete(user)
    session.commit()

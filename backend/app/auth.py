"""Email + password accounts with opaque bearer tokens.

- Passwords are hashed with scrypt (standard library) and a per-user random salt.
- A login creates a random token; only its sha256 is stored, so a leaked
  database does not leak usable tokens. Logout deletes the stored hash.
"""

import base64
import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .db import AuthSessionRow, UserRow, get_session

TOKEN_TTL = timedelta(days=30)
MIN_PASSWORD_LENGTH = 8
_SCRYPT = {"n": 2**14, "r": 8, "p": 1, "dklen": 32}
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

_bearer = HTTPBearer(auto_error=False)


# ---------------------------------------------------------------- models


class Credentials(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def _normalize_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not _EMAIL_RE.match(value):
            raise ValueError("Email không hợp lệ")
        return value


class RegisterRequest(Credentials):
    @field_validator("password")
    @classmethod
    def _strong_enough(cls, value: str) -> str:
        if len(value) < MIN_PASSWORD_LENGTH:
            raise ValueError(f"Mật khẩu cần ít nhất {MIN_PASSWORD_LENGTH} ký tự")
        return value


class UserOut(BaseModel):
    id: int
    email: str


class AuthResponse(BaseModel):
    token: str
    user: UserOut


# ---------------------------------------------------------------- passwords


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, **_SCRYPT)
    return "scrypt$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(digest).decode()


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, salt_b64, digest_b64 = stored.split("$")
    except ValueError:
        return False
    if scheme != "scrypt":
        return False
    digest = hashlib.scrypt(password.encode(), salt=base64.b64decode(salt_b64), **_SCRYPT)
    return hmac.compare_digest(digest, base64.b64decode(digest_b64))


# A fixed hash used to spend the same time on unknown emails as on wrong passwords.
_DUMMY_HASH = hash_password(secrets.token_urlsafe(16))


# ---------------------------------------------------------------- tokens


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(value: datetime) -> datetime:
    # SQLite returns naive datetimes; treat them as UTC.
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def issue_token(session: Session, user: UserRow) -> str:
    token = secrets.token_urlsafe(32)
    session.add(AuthSessionRow(token_hash=_token_hash(token), user_id=user.id, expires_at=_now() + TOKEN_TTL))
    session.commit()
    return token


def revoke_token(session: Session, token: str) -> None:
    session.execute(delete(AuthSessionRow).where(AuthSessionRow.token_hash == _token_hash(token)))
    session.commit()


# ---------------------------------------------------------------- account operations


def register(session: Session, request: RegisterRequest) -> UserRow:
    exists = session.scalar(select(func.count()).select_from(UserRow).where(UserRow.email == request.email))
    if exists:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email này đã được đăng ký")
    user = UserRow(email=request.email, password_hash=hash_password(request.password))
    session.add(user)
    try:
        session.commit()
    except IntegrityError:  # two sign-ups with the same email at the same time
        session.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email này đã được đăng ký") from None
    return user


def authenticate(session: Session, credentials: Credentials) -> UserRow:
    user = session.scalar(select(UserRow).where(UserRow.email == credentials.email))
    valid = verify_password(credentials.password, user.password_hash if user else _DUMMY_HASH)
    if user is None or not valid:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Email hoặc mật khẩu không đúng")
    return user


# ---------------------------------------------------------------- dependencies


def bearer_token(credentials: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> str:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Bạn cần đăng nhập",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return credentials.credentials


def current_user(token: str = Depends(bearer_token), session: Session = Depends(get_session)) -> UserRow:
    row = session.get(AuthSessionRow, _token_hash(token))
    if row is None or _aware(row.expires_at) <= _now():
        if row is not None:
            session.delete(row)
            session.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Phiên đăng nhập đã hết hạn",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user = session.get(UserRow, row.user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Tài khoản không tồn tại")
    return user


def to_out(user: UserRow) -> UserOut:
    return UserOut(id=user.id, email=user.email)

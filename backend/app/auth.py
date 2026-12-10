"""Accounts: email + password, Google sign-in, password change and reset.

- Passwords are hashed with scrypt (standard library) and a per-user random salt.
- A login creates a random token; only its sha256 is stored, so a leaked
  database does not leak usable tokens. Logout deletes the stored hash.
- Password reset links carry a random single-use token (stored as sha256) that
  expires after RESET_TTL. Using it signs the user out everywhere.
- Google sign-in verifies the ID token from Google Identity Services against
  GOOGLE_CLIENT_ID and links the Google account to the user with that email.
"""

import base64
import logging
import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .i18n import T
from .config import settings
from .db import AuthSessionRow, EmailVerificationRow, PasswordResetRow, UserRow, get_session

log = logging.getLogger("skincare.auth")

TOKEN_TTL = timedelta(days=30)
SESSION_COOKIE = "skincare_session"
RESET_TTL = timedelta(minutes=30)
VERIFY_CODE_TTL = timedelta(minutes=10)
VERIFY_MAX_ATTEMPTS = 5
PURPOSE_REGISTER = "register"
PURPOSE_CHANGE_PASSWORD = "change_password"
NO_PASSWORD = "!"  # password_hash of an account that only signs in with Google
MIN_PASSWORD_LENGTH = 8
_SCRYPT = {"n": 2**14, "r": 8, "p": 1, "dklen": 32}
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_CODE_RE = re.compile(r"^\d{6}$")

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
            raise ValueError(T("Email không hợp lệ", "Invalid email"))
        return value


class RegisterRequest(Credentials):
    @field_validator("password")
    @classmethod
    def _strong_enough(cls, value: str) -> str:
        if len(value) < MIN_PASSWORD_LENGTH:
            raise ValueError(T(f"Mật khẩu cần ít nhất {MIN_PASSWORD_LENGTH} ký tự", f"Password needs at least {MIN_PASSWORD_LENGTH} characters"))
        return value


class UserOut(BaseModel):
    id: int
    email: str
    has_password: bool
    has_google: bool
    email_verified: bool = True
    avatar_url: str | None = None


def _check_new_password(value: str) -> str:
    if len(value) < MIN_PASSWORD_LENGTH:
        raise ValueError(T(f"Mật khẩu cần ít nhất {MIN_PASSWORD_LENGTH} ký tự", f"Password needs at least {MIN_PASSWORD_LENGTH} characters"))
    return value


def _check_code(value: str) -> str:
    cleaned = value.strip().replace(" ", "")
    if not _CODE_RE.match(cleaned):
        raise ValueError(T("Mã xác minh gồm 6 chữ số", "Verification code must be 6 digits"))
    return cleaned


class VerifyEmailRequest(BaseModel):
    email: str = Field(max_length=254)
    code: str = Field(min_length=6, max_length=12)

    @field_validator("email")
    @classmethod
    def _normalize_email(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("code")
    @classmethod
    def _valid_code(cls, value: str) -> str:
        return _check_code(value)


class ResendVerificationRequest(BaseModel):
    email: str = Field(max_length=254)

    @field_validator("email")
    @classmethod
    def _normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class RegisterPendingResponse(BaseModel):
    requires_verification: bool = True
    email: str
    expires_in_minutes: int


class RequestPasswordChangeCodeRequest(BaseModel):
    current_password: str | None = Field(default=None, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str | None = Field(default=None, max_length=128)
    new_password: str = Field(max_length=128)
    code: str = Field(min_length=6, max_length=12)

    @field_validator("new_password")
    @classmethod
    def _strong_enough(cls, value: str) -> str:
        return _check_new_password(value)

    @field_validator("code")
    @classmethod
    def _valid_code(cls, value: str) -> str:
        return _check_code(value)


class ForgotPasswordRequest(BaseModel):
    email: str = Field(max_length=254)

    @field_validator("email")
    @classmethod
    def _normalize(cls, value: str) -> str:
        return value.strip().lower()


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    new_password: str = Field(max_length=128)

    @field_validator("new_password")
    @classmethod
    def _strong_enough(cls, value: str) -> str:
        return _check_new_password(value)


class GoogleLoginRequest(BaseModel):
    credential: str = Field(min_length=10, max_length=8192)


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


LAST_USED_EVERY = timedelta(minutes=5)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(value: datetime) -> datetime:
    # SQLite returns naive datetimes; treat them as UTC.
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def issue_token(session: Session, user: UserRow, user_agent: str | None = None) -> str:
    token = secrets.token_urlsafe(32)
    session.add(
        AuthSessionRow(
            token_hash=_token_hash(token),
            user_id=user.id,
            expires_at=_now() + TOKEN_TTL,
            user_agent=(user_agent or "")[:300] or None,
            last_used_at=_now(),
        )
    )
    session.commit()
    return token


def revoke_token(session: Session, token: str) -> None:
    session.execute(delete(AuthSessionRow).where(AuthSessionRow.token_hash == _token_hash(token)))
    session.commit()


# ---------------------------------------------------------------- email verification codes


def _code_hash(user_id: int, purpose: str, code: str) -> str:
    return hashlib.sha256(f"{user_id}:{purpose}:{code}".encode()).hexdigest()


def create_verification_code(session: Session, user: UserRow, purpose: str) -> str:
    """Create a fresh 6-digit OTP for (user, purpose); replaces any earlier code for the same purpose."""
    session.execute(
        delete(EmailVerificationRow).where(
            EmailVerificationRow.user_id == user.id,
            EmailVerificationRow.purpose == purpose,
        )
    )
    code = f"{secrets.randbelow(1_000_000):06d}"
    session.add(
        EmailVerificationRow(
            user_id=user.id,
            purpose=purpose,
            code_hash=_code_hash(user.id, purpose, code),
            attempts=0,
            expires_at=_now() + VERIFY_CODE_TTL,
        )
    )
    session.commit()
    return code


def consume_verification_code(session: Session, user: UserRow, purpose: str, code: str) -> None:
    """Verify and consume a 6-digit OTP. Raises 400 on missing, expired, locked, or wrong code."""
    row = session.scalar(
        select(EmailVerificationRow).where(
            EmailVerificationRow.user_id == user.id,
            EmailVerificationRow.purpose == purpose,
        )
    )
    if row is None or _aware(row.expires_at) <= _now():
        if row is not None:
            session.delete(row)
            session.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=T("Mã xác minh không hợp lệ hoặc đã hết hạn. Hãy yêu cầu gửi lại mã mới.", "This verification code is invalid or expired. Please request a new code."),
        )
    expected = _code_hash(user.id, purpose, code)
    if not hmac.compare_digest(row.code_hash, expected):
        row.attempts += 1
        if row.attempts >= VERIFY_MAX_ATTEMPTS:
            session.delete(row)
            session.commit()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=T("Bạn đã nhập sai quá nhiều lần. Hãy yêu cầu gửi lại mã xác minh mới.", "Too many wrong attempts. Please request a new verification code."),
            )
        session.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=T("Mã xác minh không đúng.", "Wrong verification code."),
        )
    session.delete(row)
    session.flush()


# ---------------------------------------------------------------- account operations


def register(session: Session, request: RegisterRequest) -> tuple[UserRow, str]:
    existing = session.scalar(select(UserRow).where(UserRow.email == request.email))
    if existing is not None:
        if existing.email_verified:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=T("Email này đã được đăng ký", "This email is already registered"))
        # Unverified account from an abandoned sign-up: refresh its password and issue a fresh code.
        existing.password_hash = hash_password(request.password)
        session.commit()
        code = create_verification_code(session, existing, PURPOSE_REGISTER)
        return existing, code

    user = UserRow(email=request.email, password_hash=hash_password(request.password), email_verified=False)
    session.add(user)
    try:
        session.commit()
    except IntegrityError:  # two sign-ups with the same email at the same time
        session.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=T("Email này đã được đăng ký", "This email is already registered")) from None
    code = create_verification_code(session, user, PURPOSE_REGISTER)
    return user, code


def verify_registration(session: Session, request: VerifyEmailRequest) -> UserRow:
    user = session.scalar(select(UserRow).where(UserRow.email == request.email))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=T("Mã xác minh không hợp lệ hoặc đã hết hạn. Hãy yêu cầu gửi lại mã mới.", "This verification code is invalid or expired. Please request a new code."),
        )
    if user.email_verified:
        return user
    consume_verification_code(session, user, PURPOSE_REGISTER, request.code)
    user.email_verified = True
    session.commit()
    return user


def resend_registration_code(session: Session, email: str) -> tuple[str, str] | None:
    """Return (email, code) for an unverified account, or None without leaking account existence."""
    user = session.scalar(select(UserRow).where(UserRow.email == email))
    if user is None or user.email_verified:
        return None
    code = create_verification_code(session, user, PURPOSE_REGISTER)
    return user.email, code


def authenticate(session: Session, credentials: Credentials) -> UserRow:
    user = session.scalar(select(UserRow).where(UserRow.email == credentials.email))
    valid = verify_password(credentials.password, user.password_hash if user else _DUMMY_HASH)
    if user is None or not valid:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=T("Email hoặc mật khẩu không đúng", "Wrong email or password"))
    if not user.email_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=T("Email chưa được xác minh. Vui lòng nhập mã xác minh đã gửi về email.", "Your email is not verified yet. Please enter the verification code sent to your email."),
        )
    return user


# ---------------------------------------------------------------- cookies & dependencies


def _is_https(request: Request) -> bool:
    proto = request.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower()
    return proto == "https" or request.url.scheme == "https"


def set_session_cookie(response: Response, token: str, request: Request) -> None:
    response.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        max_age=int(TOKEN_TTL.total_seconds()),
        path="/",
        httponly=True,
        samesite="lax",
        secure=_is_https(request),
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(key=SESSION_COOKIE, path="/", samesite="lax")


def _extract_token(request: Request, credentials: HTTPAuthorizationCredentials | None) -> str | None:
    if credentials is not None and credentials.scheme.lower() == "bearer":
        return credentials.credentials
    cookie = request.cookies.get(SESSION_COOKIE)
    return cookie or None


def bearer_token(
    request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(_bearer)
) -> str:
    token = _extract_token(request, credentials)
    if token is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=T("Bạn cần đăng nhập", "Please sign in"),
            headers={"WWW-Authenticate": "Bearer"},
        )
    return token


def optional_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    session: Session = Depends(get_session),
) -> UserRow | None:
    """The signed-in user, or None when there is no valid session. Never raises and never deletes anything."""
    token = _extract_token(request, credentials)
    if token is None:
        return None
    row = session.get(AuthSessionRow, _token_hash(token))
    if row is None or _aware(row.expires_at) <= _now():
        return None
    return session.get(UserRow, row.user_id)


def current_user(token: str = Depends(bearer_token), session: Session = Depends(get_session)) -> UserRow:
    row = session.get(AuthSessionRow, _token_hash(token))
    if row is None or _aware(row.expires_at) <= _now():
        if row is not None:
            session.delete(row)
            session.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=T("Phiên đăng nhập đã hết hạn", "Your session has expired"),
            headers={"WWW-Authenticate": "Bearer"},
        )
    user = session.get(UserRow, row.user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=T("Tài khoản không tồn tại", "Account not found"))
    # "Last active" for the device list; written at most every few minutes.
    if row.last_used_at is None or _now() - _aware(row.last_used_at) > LAST_USED_EVERY:
        row.last_used_at = _now()
        session.commit()
    return user


def token_hash(token: str) -> str:
    return _token_hash(token)


def has_password(user: UserRow) -> bool:
    return user.password_hash.startswith("scrypt$")


def to_out(user: UserRow) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        has_password=has_password(user),
        has_google=user.google_sub is not None,
        email_verified=bool(user.email_verified),
        avatar_url=f"/avatars/{user.avatar_id}" if user.avatar_id else None,
    )


# ---------------------------------------------------------------- change password


def request_password_change_code(session: Session, user: UserRow, request: RequestPasswordChangeCodeRequest) -> str:
    """Verify the current password (if any) and issue a 6-digit email verification code."""
    if has_password(user):
        if not request.current_password or not verify_password(request.current_password, user.password_hash):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=T("Mật khẩu hiện tại không đúng", "Current password is wrong"))
    return create_verification_code(session, user, PURPOSE_CHANGE_PASSWORD)


def change_password(session: Session, user: UserRow, request: ChangePasswordRequest, keep_token: str) -> None:
    """Set a new password after verifying the current password (if any) and the emailed 6-digit code."""
    if has_password(user):
        if not request.current_password or not verify_password(request.current_password, user.password_hash):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=T("Mật khẩu hiện tại không đúng", "Current password is wrong"))
    consume_verification_code(session, user, PURPOSE_CHANGE_PASSWORD, request.code)
    user.password_hash = hash_password(request.new_password)
    # Sign out every other device; the one making the change stays signed in.
    session.execute(
        delete(AuthSessionRow).where(
            AuthSessionRow.user_id == user.id, AuthSessionRow.token_hash != _token_hash(keep_token)
        )
    )
    session.commit()


# ---------------------------------------------------------------- forgot / reset password


def create_reset_link(session: Session, email: str) -> tuple[str, str] | None:
    """Return (email, link) to send, or None when no account uses this email.

    The caller must answer the same way in both cases so the endpoint can't be used
    to find out which emails are registered.
    """
    user = session.scalar(select(UserRow).where(UserRow.email == email))
    if user is None:
        return None
    # Only the newest link works.
    session.execute(delete(PasswordResetRow).where(PasswordResetRow.user_id == user.id))
    token = secrets.token_urlsafe(32)
    session.add(PasswordResetRow(token_hash=_token_hash(token), user_id=user.id, expires_at=_now() + RESET_TTL))
    session.commit()
    return user.email, f"{settings.frontend_url}/reset-password?token={token}"


def reset_password(session: Session, request: ResetPasswordRequest) -> UserRow:
    row = session.get(PasswordResetRow, _token_hash(request.token))
    if row is None or _aware(row.expires_at) <= _now():
        if row is not None:
            session.delete(row)
            session.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=T("Liên kết đặt lại mật khẩu không hợp lệ hoặc đã hết hạn. Hãy yêu cầu liên kết mới.", "This reset link is invalid or expired. Please request a new one."),
        )
    user = session.get(UserRow, row.user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=T("Tài khoản không tồn tại", "Account not found"))
    user.password_hash = hash_password(request.new_password)
    # Single use, and sign out everywhere: whoever had the old password loses access.
    session.execute(delete(PasswordResetRow).where(PasswordResetRow.user_id == user.id))
    session.execute(delete(AuthSessionRow).where(AuthSessionRow.user_id == user.id))
    session.commit()
    return user


# ---------------------------------------------------------------- Google sign-in


class GoogleSetupError(Exception):
    """The server cannot verify Google tokens (missing library, no network)."""


def verify_google_credential(credential: str) -> dict:
    """Verify a Google Identity Services ID token. Replaced in tests.

    Raises ValueError for a token that is invalid for this app, GoogleSetupError when
    the check itself cannot run.
    """
    try:
        from google.auth import exceptions as google_exceptions
        from google.auth.transport import requests as google_requests
        from google.oauth2 import id_token
    except ImportError:
        raise GoogleSetupError(
            T("Máy chủ thiếu thư viện google-auth. Chạy lại: pip install -r requirements.txt", "The server is missing google-auth. Run: pip install -r requirements.txt")
        ) from None
    try:
        return id_token.verify_oauth2_token(
            credential, google_requests.Request(), settings.google_client_id, clock_skew_in_seconds=10
        )
    except google_exceptions.TransportError:
        raise GoogleSetupError(
            T("Máy chủ không kết nối được tới Google để kiểm tra đăng nhập. Kiểm tra mạng của máy chạy backend.", "The server cannot reach Google to verify the sign-in. Check the backend machine's network.")
        ) from None
    except google_exceptions.GoogleAuthError as exc:  # e.g. wrong issuer
        raise ValueError(str(exc)) from None


def _google_reason(message: str) -> str:
    text = message.lower()
    if "audience" in text:
        return T("Client ID của token không khớp GOOGLE_CLIENT_ID ở backend", "the token's client ID does not match GOOGLE_CLIENT_ID on the backend")
    if "too early" in text or "expired" in text:
        return T("token hết hạn hoặc đồng hồ máy chủ bị lệch", "the token expired or the server clock is off")
    return T("token không hợp lệ", "invalid token")


def google_login(session: Session, credential: str) -> UserRow:
    if not settings.google_client_id:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=T("Đăng nhập bằng Google chưa được cấu hình", "Google sign-in is not configured")
        )
    try:
        info = verify_google_credential(credential)
    except GoogleSetupError as exc:
        log.error("Google sign-in unavailable: %s", exc)
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from None
    except ValueError as exc:
        log.warning("Rejected Google token: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=T("Không xác thực được tài khoản Google", "Could not verify the Google account") + f" ({_google_reason(str(exc))}).",
        ) from None
    email = str(info.get("email", "")).strip().lower()
    sub = str(info.get("sub", ""))
    if not sub or not email or not info.get("email_verified"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=T("Email Google chưa được xác minh", "This Google email is not verified"))

    user = session.scalar(select(UserRow).where(UserRow.google_sub == sub))
    if user is None:
        # Google has verified this email, so it is safe to link it to an existing account.
        user = session.scalar(select(UserRow).where(UserRow.email == email))
        if user is None:
            user = UserRow(email=email, password_hash=NO_PASSWORD, email_verified=True)
            session.add(user)
        user.google_sub = sub
        user.email_verified = True
        try:
            session.commit()
        except IntegrityError:
            session.rollback()
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=T("Không liên kết được tài khoản Google", "Could not link the Google account")) from None
    return user

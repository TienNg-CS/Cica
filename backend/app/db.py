from collections.abc import Iterator
from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Float, TypeDecorator, ForeignKey, Integer, LargeBinary, String, Text, create_engine, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from .config import settings

# JSONB on PostgreSQL, plain JSON elsewhere (SQLite in tests).
JSONType = JSON().with_variant(JSONB(), "postgresql")


class UtcDateTime(TypeDecorator):
    """A timestamp that always comes back time-zone aware (UTC).

    SQLite drops the zone, so "10:00" would reach the browser without "Z" and be read as local
    time: in Vietnam a chat saved 6 minutes ago showed "7 giờ trước" and React reported a
    hydration mismatch. PostgreSQL already returns aware values, which pass through unchanged.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is not None and value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value

    def process_result_value(self, value, dialect):
        if value is not None and value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value


class Base(DeclarativeBase):
    pass


class ProductRow(Base):
    __tablename__ = "products"

    id: Mapped[str] = mapped_column(String(120), primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    brand: Mapped[str] = mapped_column(String(120), index=True)
    category: Mapped[str] = mapped_column(String(40), index=True)
    texture: Mapped[str | None] = mapped_column(String(20))
    price_vnd: Mapped[int | None] = mapped_column(Integer)
    size: Mapped[str | None] = mapped_column(String(40))
    skin_types: Mapped[list] = mapped_column(JSONType, default=list)
    ingredients: Mapped[list] = mapped_column(JSONType, default=list)
    actives: Mapped[list] = mapped_column(JSONType, default=list)
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    source_url: Mapped[str | None] = mapped_column(Text)
    shopee_url: Mapped[str | None] = mapped_column(Text)
    image_url: Mapped[str | None] = mapped_column(Text)
    # accent-folded "brand name" for search ("bi dao" finds "Bí Đao")
    search_text: Mapped[str] = mapped_column(Text, default="")


class FrameRow(Base):
    __tablename__ = "frames"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    payload: Mapped[dict] = mapped_column(JSONType)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime(), server_default=func.now())


class UserRow(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    # "scrypt$..." for a real password; "!" for accounts created through Google with no password yet.
    password_hash: Mapped[str] = mapped_column(String(255))
    # Google account id ("sub" claim) once the user has signed in with Google.
    google_sub: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    # Id of the current profile picture (random, changes on every upload); None = no picture.
    avatar_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    # Language, theme and other choices from the account page (see account.Preferences); None = defaults.
    preferences: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    # False for new email+password sign-ups until they enter the emailed verification code.
    email_verified: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
    created_at: Mapped[datetime] = mapped_column(UtcDateTime(), server_default=func.now())


class AuthSessionRow(Base):
    __tablename__ = "auth_sessions"

    # sha256 of the bearer token; the token itself is never stored
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime] = mapped_column(UtcDateTime())
    created_at: Mapped[datetime] = mapped_column(UtcDateTime(), server_default=func.now())
    # Browser that signed in (User-Agent, shortened) and when the session was last used, for the device list.
    user_agent: Mapped[str | None] = mapped_column(String(300), nullable=True)
    last_used_at: Mapped[datetime | None] = mapped_column(UtcDateTime(), nullable=True)


class PasswordResetRow(Base):
    __tablename__ = "password_resets"

    # sha256 of the token sent by email; the token itself is never stored
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime] = mapped_column(UtcDateTime())
    created_at: Mapped[datetime] = mapped_column(UtcDateTime(), server_default=func.now())


class EmailVerificationRow(Base):
    """Short-lived 6-digit verification codes emailed on registration and password changes."""

    __tablename__ = "email_verifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    purpose: Mapped[str] = mapped_column(String(32), index=True)
    # sha256(f"{user_id}:{purpose}:{code}"); the raw 6-digit code is never stored
    code_hash: Mapped[str] = mapped_column(String(64))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    expires_at: Mapped[datetime] = mapped_column(UtcDateTime())
    created_at: Mapped[datetime] = mapped_column(UtcDateTime(), server_default=func.now())


class AvatarRow(Base):
    """Profile pictures, already resized in the browser (small JPEG/PNG/WebP)."""

    __tablename__ = "avatars"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    content_type: Mapped[str] = mapped_column(String(20))
    data: Mapped[bytes] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime(), server_default=func.now())


class UserStateRow(Base):
    """The profile and routine a signed-in user is building, synced across devices."""

    __tablename__ = "user_states"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    profile: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    routine: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        UtcDateTime(), server_default=func.now(), onupdate=func.now()
    )


class UserProductRow(Base):
    """A product a customer added for themselves. Only its owner can see or use it."""

    __tablename__ = "user_products"

    id: Mapped[str] = mapped_column(String(120), primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(255))
    brand: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(40))
    texture: Mapped[str | None] = mapped_column(String(20))
    price_vnd: Mapped[int | None] = mapped_column(Integer)
    size: Mapped[str | None] = mapped_column(String(40))
    skin_types: Mapped[list] = mapped_column(JSONType, default=list)
    ingredients: Mapped[list] = mapped_column(JSONType, default=list)
    actives: Mapped[list] = mapped_column(JSONType, default=list)
    search_text: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(UtcDateTime(), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        UtcDateTime(), server_default=func.now(), onupdate=func.now()
    )


class LabelReadRow(Base):
    """One call to the AI label reader, for the daily limits."""

    __tablename__ = "label_reads"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime(), server_default=func.now(), index=True)


class AiChatRow(Base):
    """A saved AI assistant conversation belonging to one signed-in user."""

    __tablename__ = "ai_chats"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(140))
    messages: Mapped[list] = mapped_column(JSONType, default=list)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime(), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        UtcDateTime(), server_default=func.now(), onupdate=func.now(), index=True
    )


class AiFeedbackRow(Base):
    """Human-in-the-loop thumbs up/down feedback on an AI assistant reply."""

    __tablename__ = "ai_feedback"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    chat_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    message_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    user_message: Mapped[str] = mapped_column(Text, default="")
    assistant_reply: Mapped[str] = mapped_column(Text, default="")
    rating: Mapped[int] = mapped_column(Integer)  # 1 = thumbs up, -1 = thumbs down
    reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    comment: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime(), server_default=func.now(), index=True)


class AiActiveLearningOverrideRow(Base):
    """Approved active-learning labels (from LLM-as-a-Judge or human review) stored in DB."""

    __tablename__ = "ai_active_learning_overrides"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kind: Mapped[str] = mapped_column(String(32), index=True)  # 'intent_example' | 'rag_pair'
    query: Mapped[str] = mapped_column(Text)
    target: Mapped[str] = mapped_column(String(64))  # intent label or KB base_doc_id
    source: Mapped[str] = mapped_column(String(32), default="human")  # 'llm_judge' | 'human'
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    feedback_id: Mapped[int | None] = mapped_column(
        ForeignKey("ai_feedback.id", ondelete="SET NULL"), nullable=True, index=True
    )
    approved: Mapped[bool] = mapped_column(Boolean, default=True, server_default="1")
    created_at: Mapped[datetime] = mapped_column(UtcDateTime(), server_default=func.now(), index=True)


class AiMlArtifactRow(Base):
    """Persisted ML model weights (ml_intent, ml_rag_ltr) so retrains survive ephemeral restarts."""

    __tablename__ = "ai_ml_artifacts"

    name: Mapped[str] = mapped_column(String(64), primary_key=True)
    payload: Mapped[dict] = mapped_column(JSONType)
    metrics: Mapped[dict] = mapped_column(JSONType, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        UtcDateTime(), server_default=func.now(), onupdate=func.now()
    )


engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_session() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session

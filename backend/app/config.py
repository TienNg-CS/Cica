import os
from dataclasses import dataclass, field


def _split(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    database_url: str = os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg://skincare:skincare@localhost:5432/skincare",
    )
    cors_origins: list[str] = field(
        default_factory=lambda: _split(
            os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000")
        )
    )
    # Where links in emails point to (the Next.js app).
    frontend_url: str = os.getenv("FRONTEND_URL", "http://localhost:3000").rstrip("/")
    # OAuth client ID from Google Cloud Console; Google sign-in is off when empty.
    google_client_id: str = os.getenv("GOOGLE_CLIENT_ID", "")
    # Outgoing mail. When SMTP_HOST is empty, reset links are printed to the server log instead.
    smtp_host: str = os.getenv("SMTP_HOST", "")
    smtp_port: int = int(os.getenv("SMTP_PORT", "587"))
    smtp_user: str = os.getenv("SMTP_USER", "")
    smtp_password: str = os.getenv("SMTP_PASSWORD", "")
    smtp_from: str = os.getenv("SMTP_FROM", "SkinRoutine <no-reply@skinroutine.local>")


settings = Settings()

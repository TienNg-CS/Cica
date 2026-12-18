import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]

# Settings come from environment variables; backend/.env fills in any that are not set.
# Real environment variables win, so `export X=...` still overrides the file.
load_dotenv(BACKEND_DIR / ".env", override=False)


def _database_url() -> str:
    url = os.getenv("DATABASE_URL", "postgresql+psycopg://skincare:skincare@localhost:5432/skincare")
    # Make "sqlite:///./file.db" relative to backend/, not to wherever the command was run.
    prefix = "sqlite:///./"
    if url.startswith(prefix):
        url = "sqlite:///" + str(BACKEND_DIR / url[len(prefix):])
    # Hosted Postgres (Supabase, Neon, Render) hands out "postgres://" or "postgresql://" strings;
    # point them at the psycopg 3 driver we install instead of the missing psycopg2.
    for scheme in ("postgres://", "postgresql://"):
        if url.startswith(scheme):
            url = "postgresql+psycopg://" + url[len(scheme):]
    return url


def _default_frontend_url() -> str:
    # In GitHub Codespaces, links in emails must use the forwarded address of port 3000.
    name = os.getenv("CODESPACE_NAME")
    domain = os.getenv("GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN")
    if name and domain:
        return f"https://{name}-3000.{domain}"
    return "http://localhost:3000"


def _split(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    database_url: str = field(default_factory=_database_url)
    cors_origins: list[str] = field(
        default_factory=lambda: _split(
            os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000")
        )
    )
    # Where links in emails point to (the Next.js app).
    frontend_url: str = (os.getenv("FRONTEND_URL") or _default_frontend_url()).rstrip("/")
    # OAuth client ID from Google Cloud Console; Google sign-in is off when empty.
    google_client_id: str = os.getenv("GOOGLE_CLIENT_ID", "")
    # Outgoing mail. When SMTP_HOST is empty, reset links are printed to the server log instead.
    smtp_host: str = os.getenv("SMTP_HOST", "")
    smtp_port: int = int(os.getenv("SMTP_PORT", "587"))
    smtp_user: str = os.getenv("SMTP_USER", "")
    smtp_password: str = os.getenv("SMTP_PASSWORD", "")
    smtp_from: str = os.getenv("SMTP_FROM", "SkinRoutine <no-reply@skinroutine.local>")
    # Brevo HTTP API key. When set, mail goes through Brevo over HTTPS instead of SMTP; hosts such
    # as Render's free plan block outgoing SMTP ports. The sender is SMTP_FROM, which must be a
    # sender verified in Brevo.
    brevo_api_key: str = os.getenv("BREVO_API_KEY", "")
    # Resend HTTP API key (re_...). Used first when set; SMTP_FROM must use a domain verified in Resend.
    resend_api_key: str = os.getenv("RESEND_API_KEY", "")
    # Mailjet HTTP API (API key + secret key), the same idea as Brevo. Used when Brevo is not set;
    # SMTP_FROM must be a sender address validated in Mailjet.
    mailjet_api_key: str = os.getenv("MAILJET_API_KEY", "")
    mailjet_secret_key: str = os.getenv("MAILJET_SECRET_KEY", "")
    # Reading product labels from photos (OpenRouter). Photo reading is off when the key is empty.
    openrouter_api_key: str = os.getenv("OPENROUTER_API_KEY", "")
    label_reader_model: str = os.getenv("LABEL_READER_MODEL", "google/gemini-3.8-flash")
    ai_chat_model: str = os.getenv("AI_CHAT_MODEL", "google/gemini-3.8-flash")
    # Mini LLM Router for ambiguous/multi-turn/long queries (leave empty or 'off' to use regex Fast-Path only).
    ai_router_model: str = os.getenv("AI_ROUTER_MODEL", "openai/gpt-6-luna").strip()
    ai_embedding_model: str = os.getenv("AI_EMBEDDING_MODEL", "google/gemini-embedding-001")
    ai_rerank_enabled: bool = os.getenv("AI_RERANK_ENABLED", "false").lower() in ("1", "true", "yes")
    cohere_api_key: str = os.getenv("COHERE_API_KEY", "")
    jina_api_key: str = os.getenv("JINA_API_KEY", "")
    # auto (cohere -> jina -> openrouter if AI_RERANK_ENABLED=true -> off) | openrouter | cohere | jina | llm | off
    ai_rerank_provider: str = os.getenv("AI_RERANK_PROVIDER", "auto").strip().lower()
    ai_rerank_model: str = os.getenv("AI_RERANK_MODEL", "").strip()
    ai_routine_builder_enabled: bool = os.getenv("AI_ROUTINE_BUILDER_ENABLED", "false").lower() in ("1", "true", "yes")
    # AI chat answers that may use paid model calls, for everyone together, in any 24 hours.
    ai_chat_llm_per_day: int = int(os.getenv("AI_CHAT_LLM_PER_DAY", "500"))
    label_reads_per_day: int = int(os.getenv("LABEL_READS_PER_DAY", "20"))
    label_reads_global_per_day: int = int(os.getenv("LABEL_READS_GLOBAL_PER_DAY", "200"))
    # Admin secret (X-Admin-Key) protecting /ai/ml/queue, /ai/ml/overrides, and /ai/ml/auto-retrain.
    ai_ml_admin_key: str = os.getenv("AI_ML_ADMIN_KEY", "").strip()


settings = Settings()

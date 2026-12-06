"""Centralised, environment-driven configuration.

Every secret (DB URL, JWT secret, SMTP password) comes from the environment or a
local `.env` file that is git-ignored. Nothing secret has a usable default.
"""
from functools import lru_cache

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "ReachPilot API"
    environment: str = "development"  # development | production | test

    database_url: str = "postgresql+psycopg://localhost:5432/reachpilot"

    # Auth
    jwt_secret: str = Field(default="dev-only-change-me", min_length=8)
    jwt_algorithm: str = "HS256"
    jwt_expiry_minutes: int = 60 * 24

    # CORS: comma separated list of allowed frontend origins
    cors_origins: str = "http://localhost:3000"

    # LLM provider chain, tried in order. Cloud providers join only when their key is set.
    # If every provider fails, the app falls back to deterministic logic (templates, TF-IDF).
    llm_enabled: bool = True
    llm_providers: str = "gemini,groq,ollama"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2"
    ollama_embed_model: str = "nomic-embed-text"
    llm_timeout_seconds: float = 60.0

    # Email sending — TEST MODE ONLY. Mail can only ever go to `test_recipient`.
    email_backend: str = "file"  # "smtp" or "file" (writes .eml files to outbox_dir)
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_use_tls: bool = True
    test_recipient: str = ""
    outbox_dir: str = "outbox"

    # Uploads
    max_upload_mb: int = 5

    # SMTP mailbox verification (RCPT probe). Off by default; needs outbound port 25 (see email_verifier.py).
    smtp_verify_enabled: bool = False
    smtp_verify_helo: str = "verify.reachpilot.local"
    smtp_verify_from: str = "verify@reachpilot.local"

    # Abuse protection (see app/core/rate_limit.py)
    rate_limit_enabled: bool = True

    @model_validator(mode="after")
    def _production_safety(self) -> "Settings":
        # A forgotten JWT_SECRET would let anyone forge login tokens. Refuse to boot.
        if self.environment == "production":
            if self.jwt_secret == "dev-only-change-me" or len(self.jwt_secret) < 32:
                raise ValueError("JWT_SECRET must be set to a random value of at least 32 characters in production.")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()

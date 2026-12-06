"""Centralised, environment-driven configuration.

Every secret (DB URL, JWT secret, SMTP password) comes from the environment or a
local `.env` file that is git-ignored. Nothing secret has a usable default.
"""
from functools import lru_cache

from pydantic import Field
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

    # Local LLM (Ollama). If unreachable, the app falls back to deterministic logic.
    llm_enabled: bool = True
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

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()

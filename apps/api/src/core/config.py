from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Receivable Recovery OS"
    app_env: str = "development"
    api_prefix: str = "/api/v1"

    database_url: str = "postgresql+asyncpg://bhatsakib@localhost:5432/receivable_recovery_os"
    redis_url: str = "redis://localhost:6379/0"

    session_secret: str = "dev-session-secret-change-in-production-32b"
    session_cookie_name: str = "rros_session"
    csrf_cookie_name: str = "rros_csrf"
    session_ttl_hours: int = 24 * 7
    cookie_secure: bool = False

    file_signing_secret: str = "dev-file-signing-secret-change-in-prod-32b"
    signed_url_ttl_seconds: int = 300
    local_storage_dir: Path = Path("./storage_data")
    max_upload_bytes: int = 15 * 1024 * 1024  # 15 MB

    cors_origins: str = "http://localhost:3000"

    # Feature flags (safe defaults: no unapproved external egress)
    enable_ai_external_llm: bool = False
    enable_email_send: bool = False
    gemini_api_key: str = ""
    due_soon_window_days: int = 7

    @property
    def async_database_url(self) -> str:
        url = self.database_url
        if url.startswith("postgres://"):
            return url.replace("postgres://", "postgresql+asyncpg://", 1)
        if url.startswith("postgresql://") and "+asyncpg" not in url:
            return url.replace("postgresql://", "postgresql+asyncpg://", 1)
        return url

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()

"""Validated startup configuration via pydantic-settings."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: Literal["dev", "test", "staging", "prod"] = "dev"
    database_url: str = "sqlite:///./proofflow_dev.db"
    redis_url: str = "redis://localhost:6379/0"
    task_runner: Literal["inline", "celery"] = "inline"

    storage_backend: Literal["local", "s3"] = "local"
    local_storage_dir: str = "./data/uploads"
    s3_endpoint: str = "http://localhost:9000"
    s3_bucket: str = "proofflow-evidence"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"
    s3_region: str = "ap-south-1"

    jwt_secret: str = Field(
        default="dev-only-change-this-secret-to-a-long-random-string-32chars",
        min_length=24,
    )
    jwt_expire_minutes: int = Field(default=480, ge=5, le=10080)
    cookie_domain: str = ""
    cookie_secure: bool = False
    allowed_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    otp_provider: Literal["console", "sms"] = "console"
    otp_ttl_seconds: int = Field(default=300, ge=60, le=900)
    otp_max_attempts: int = Field(default=5, ge=1, le=10)

    capture_token_ttl_seconds: int = Field(default=600, ge=30, le=3600)
    max_upload_bytes: int = Field(default=10 * 1024 * 1024, ge=100_000, le=25 * 1024 * 1024)
    max_image_pixels: int = Field(default=25_000_000, ge=100_000, le=100_000_000)

    smtp_host: str = "localhost"
    smtp_port: int = 1025
    email_from: str = "noreply@proofflow.local"

    rate_limit_otp_per_minute: int = Field(default=10, ge=1, le=1000)
    rate_limit_report_per_minute: int = Field(default=20, ge=1, le=1000)
    rate_limit_upload_per_minute: int = Field(default=30, ge=1, le=1000)

    @field_validator("jwt_secret")
    @classmethod
    def check_prod_secret(cls, value: str, info) -> str:
        env = info.data.get("app_env", "dev")
        if env in ("staging", "prod") and "dev-only" in value:
            raise ValueError("JWT_SECRET must be replaced with a strong random value in staging/prod")
        return value

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def storage_root(self) -> Path:
        return Path(self.local_storage_dir).resolve()

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


def reset_settings_cache() -> None:
    get_settings.cache_clear()

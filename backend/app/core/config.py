"""Core configuration settings for EchoSEO."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    echo_env: str = "development"
    echo_database_url: str = "sqlite:///./data/echo_seo.db"
    echo_master_key: str = "dev-insecure-master-key-change-in-prod-32b"
    echo_jwt_secret: str = "dev-insecure-jwt-secret-change-in-prod-32b"
    echo_jwt_algorithm: str = "HS256"
    echo_jwt_expire_minutes: int = 60 * 24 * 7
    echo_cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    echo_artifacts_dir: str = "./data/artifacts"

    # Optional operator allowlist for auditing local dev/staging hosts (top-level only)
    echo_local_targets: str = ""

    # Google API Configuration
    google_client_id: str = ""
    google_client_secret: str = ""
    google_api_key: str = ""
    google_oauth_redirect_uri: str = "http://localhost:8000/api/v1/google/oauth/callback"

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins."""
        return [origin.strip() for origin in self.echo_cors_origins.split(",") if origin.strip()]

    @property
    def artifacts_path(self) -> Path:
        """Resolved path where audit screenshots and fix kits are stored."""
        path = Path(self.echo_artifacts_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance (clear cache in tests when mutating env)."""
    return Settings()


def ensure_sqlite_parent_dir(database_url: str) -> None:
    """Create parent directory if using a file-backed SQLite database URL."""
    if not database_url.startswith("sqlite:///"):
        return
    raw_path = database_url.removeprefix("sqlite:///")
    if raw_path in ("", ":memory:"):
        return
    parent = Path(os.path.abspath(raw_path)).parent
    parent.mkdir(parents=True, exist_ok=True)

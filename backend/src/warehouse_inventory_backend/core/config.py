from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# <project root>/.env, resolved from this file (src/warehouse_inventory_backend/core/config.py)
# so it is found no matter which directory the app, tests or Alembic are started from.
# Real environment variables always take priority over values in the file.
ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    """Application settings, read from environment variables or the project `.env` file."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Warehouse Inventory Management System"
    environment: Literal["local", "dev", "staging", "production"] = "local"

    api_v1_prefix: str = "/api/v1"

    database_url: str = (
        "postgresql+psycopg://warehouse_app:doi_mat_khau_nay@localhost:5432/warehouse_inventory"
    )

    # JSON list in the env file, e.g. CORS_ORIGINS=["http://localhost:5173"]
    # Vite may be opened as localhost or 127.0.0.1: the browser treats them as different origins.
    cors_origins: list[str] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    # Auth (JWT). No defaulton purpose: vevery machine generates its own secret
    # (see README). Anyone holding this value can forge login tokens.
    jwt_secret_key: str = Field(min_length=32)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=30, ge=1)  # NFR-011


@lru_cache
def get_settings() -> Settings:
    return Settings()

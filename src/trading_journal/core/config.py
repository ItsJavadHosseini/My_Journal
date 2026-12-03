"""Environment-driven configuration for the Trading Journal application.

Values are read from process environment variables and an optional ``.env``
file located in the project working directory. See ``.env.example`` for the
supported keys.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

#: Project root directory (the folder that contains ``pyproject.toml``).
PROJECT_ROOT = Path(__file__).resolve().parents[3]

#: Database used when ``DATABASE_URL`` is not configured.
DEFAULT_SQLITE_PATH = PROJECT_ROOT / "data" / "trading_journal.db"


def resolve_database_url(url: str | None) -> str:
    """Return a fully qualified database URL.

    Relative SQLite paths are resolved against the project root so that the
    application always addresses the same database file regardless of the
    current working directory.
    """
    if not url:
        return f"sqlite:///{DEFAULT_SQLITE_PATH.as_posix()}"

    if not url.startswith("sqlite:///"):
        # Non-SQLite URLs (e.g. postgresql+psycopg://...) are passed through.
        return url

    path_part = url[len("sqlite:///"):]

    if not path_part:
        raise ValueError("DATABASE_URL must include a SQLite file path.")

    path = Path(path_part)
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return f"sqlite:///{path.as_posix()}"


class Settings(BaseSettings):
    """Runtime configuration for the API."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Trading Journal API"
    environment: Literal["development", "test", "production"] = "development"

    #: SQLAlchemy database URL. Defaults to <project>/data/trading_journal.db
    database_url: str | None = None

    #: Allowed browser origins, comma separated. Empty means CORS is disabled.
    cors_origins: list[str] = Field(default_factory=list)

    log_level: str = "INFO"

    #: Hard upload limit for CSV imports, in bytes.
    max_csv_upload_bytes: int = 10 * 1024 * 1024

    #: Maximum page size accepted by list endpoints.
    max_page_size: int = 200

    api_prefix: str = "/api/v1"

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        """Accept a comma separated string as well as a list."""
        if isinstance(value, str):
            text = value.strip()
            if not text:
                return []
            return [part.strip() for part in text.split(",") if part.strip()]
        return value

    @field_validator("database_url")
    @classmethod
    def _normalize_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return resolve_database_url(value)

    @property
    def resolved_database_url(self) -> str:
        """The database URL actually used by the application."""
        return resolve_database_url(self.database_url)

    @property
    def cors_enabled(self) -> bool:
        """CORS is opt-in: no origins configured means no CORS headers."""
        return bool(self.cors_origins)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings instance."""
    return Settings()

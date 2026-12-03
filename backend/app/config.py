import logging
from pathlib import Path
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_DIR = Path(__file__).resolve().parents[1]
_REPO_ROOT = _BACKEND_DIR.parent


def _strip_surrounding_quotes(value: object) -> object:
    if not isinstance(value, str):
        return value
    cleaned = value.strip()
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in ('"', "'"):
        cleaned = cleaned[1:-1].strip()
    return cleaned


def normalize_postgres_scheme(value: object) -> object:
    cleaned = _strip_surrounding_quotes(value)
    if not isinstance(cleaned, str):
        return cleaned
    if not cleaned:
        return ""
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg2://" + cleaned[len("postgres://"):]
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg2://" + cleaned[len("postgresql://"):]
    return cleaned


class Settings(BaseSettings):
    PROJECT_NAME: str = "KZ Domestic Flights Price Monitor API"
    VERSION: str = "0.2.0"
    DATABASE_URL: str = "postgresql+psycopg2://kz_user:kz_password@127.0.0.1:5433/kz_flights"
    DATABASE_URL_UNPOOLED: str = ""
    NEON_BRANCH: str = ""
    TRAVELPAYOUTS_TOKEN: str = ""
    TRAVELPAYOUTS_MARKET: str = "kz"
    TRAVELPAYOUTS_DIRECT_ONLY: bool = True
    SERPAPI_KEY: str = ""
    SERPAPI_MAX_REQUESTS_PER_RUN: int = 8
    COLLECT_API_KEY: str = ""
    MAX_REQUESTS_PER_RUN: int = 80
    CACHE_FRESHNESS_HOURS: int = 48
    CORS_ORIGINS: list[str] = ["*"]

    model_config = SettingsConfigDict(
        env_file=(
            str(_REPO_ROOT / ".env"),
            str(_REPO_ROOT / ".env.local"),
            str(_BACKEND_DIR / ".env"),
            str(_BACKEND_DIR / ".env.local"),
            ".env",
            ".env.local",
        ),
        extra="ignore",
    )

    @field_validator("DATABASE_URL", "DATABASE_URL_UNPOOLED", mode="before")
    @classmethod
    def _normalize_db_url(cls, value: object) -> object:
        return normalize_postgres_scheme(value)

    @field_validator("TRAVELPAYOUTS_TOKEN", "SERPAPI_KEY", mode="before")
    @classmethod
    def _clean_api_key(cls, value: object) -> object:
        return _strip_surrounding_quotes(value)


logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

settings = Settings()

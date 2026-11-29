from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "KZ Domestic Flights Price Monitor API"
    VERSION: str = "0.2.0"
    DATABASE_URL: str = "postgresql+psycopg2://kz_user:kz_password@127.0.0.1:5433/kz_flights"
    TRAVELPAYOUTS_TOKEN: str = ""
    TRAVELPAYOUTS_MARKET: str = "kz"
    TRAVELPAYOUTS_DIRECT_ONLY: bool = True
    SERPAPI_KEY: str = ""
    SERPAPI_MAX_REQUESTS_PER_RUN: int = 8
    COLLECT_API_KEY: str = ""
    MAX_REQUESTS_PER_RUN: int = 80
    CACHE_FRESHNESS_HOURS: int = 48
    CORS_ORIGINS: list[str] = ["*"]

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()

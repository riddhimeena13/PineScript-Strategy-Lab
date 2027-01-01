from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_name: str = "PineScript Strategy Lab"
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    cors_origins: list[str] = ["http://localhost:3000"]
    frontend_url: str = "http://localhost:3000"
    database_url: str = "postgresql+asyncpg://psl:psl_dev_password@localhost:5432/pinescript_lab"
    redis_url: str = "redis://localhost:6379/0"
    zerodha_api_key: str = ""
    zerodha_api_secret: str = ""
    zerodha_access_token: str = ""
    zerodha_redirect_url: str = ""
    zerodha_token_encryption_key: str = ""
    zerodha_oauth_state_secret: str = ""
    zerodha_dashboard_token: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()

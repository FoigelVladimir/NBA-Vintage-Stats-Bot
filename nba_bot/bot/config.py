import os
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Base directory pointing to nba_bot root
BASE_DIR = Path(__file__).resolve().parent.parent

class Settings(BaseSettings):
    bot_token: str = Field(default="123456789:AA_PLACEHOLDER_TOKEN_SET_YOUR_KEY_IN_ENV", validation_alias="BOT_TOKEN")
    database_url: str = Field(default="sqlite+aiosqlite:///nba_bot.db", validation_alias="DATABASE_URL")
    telegram_proxy: str | None = Field(default=None, validation_alias="TELEGRAM_PROXY")
    nba_proxy: str | None = Field(default=None, validation_alias="NBA_PROXY")

    requests_per_second: int = Field(default=3, ge=1, validation_alias="REQUESTS_PER_SECOND")
    requests_per_minute: int = Field(default=30, ge=1, validation_alias="REQUESTS_PER_MINUTE")
    handlers_per_user: int = Field(default=2, ge=1, validation_alias="HANDLERS_PER_USER")
    handlers_per_process: int = Field(default=32, ge=1, validation_alias="HANDLERS_PER_PROCESS")
    user_jobs_per_minute: int = Field(default=10, ge=1, validation_alias="USER_JOBS_PER_MINUTE")
    rate_limit_max_keys: int = Field(default=10000, ge=1, validation_alias="RATE_LIMIT_MAX_KEYS")

    model_config = SettingsConfigDict(
        env_file=(str(BASE_DIR / ".env"), ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )

config = Settings()

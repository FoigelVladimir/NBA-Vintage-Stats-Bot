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

    model_config = SettingsConfigDict(
        env_file=(str(BASE_DIR / ".env"), ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )

config = Settings()

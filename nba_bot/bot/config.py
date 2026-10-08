import os
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Base directory pointing to nba_bot root
BASE_DIR = Path(__file__).resolve().parent.parent

class Settings(BaseSettings):
    bot_token: str = Field(default="123456789:AA_PLACEHOLDER_TOKEN_SET_YOUR_KEY_IN_ENV", validation_alias="BOT_TOKEN")
    database_url: str = Field(default="sqlite+aiosqlite:///nba_bot_primary.sqlite", validation_alias="DATABASE_URL")
    telegram_proxy: str | None = Field(default=None, validation_alias="TELEGRAM_PROXY")
    nba_proxy: str | None = Field(default=None, validation_alias="NBA_PROXY")
    nba_proxies: list[str] = Field(default_factory=list, validation_alias="NBA_PROXIES")
    live_scoreboard_seconds: int = Field(default=10, ge=5, le=60, validation_alias="LIVE_SCOREBOARD_SECONDS")
    live_boxscore_seconds: int = Field(default=10, ge=5, le=60, validation_alias="LIVE_BOXSCORE_SECONDS")
    public_name: str = Field(default="NBA Stats Bot", validation_alias="PUBLIC_NAME", max_length=100)
    feedback_url: str | None = Field(default=None, validation_alias="FEEDBACK_URL")
    backup_directory: str | None = Field(default=None, validation_alias="BACKUP_DIRECTORY")

    model_config = SettingsConfigDict(
        # Stable precedence for both tgbot.py and direct main.py launch.
        # The application .env is authoritative over the repository fallback.
        env_file=(str(BASE_DIR.parent / ".env"), str(BASE_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore"
    )

config = Settings()

from typing import Literal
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
    live_source_mode: Literal["stats_only", "cdn_primary"] = Field(default="stats_only", validation_alias="LIVE_SOURCE_MODE")
    live_scoreboard_seconds: int = Field(default=30, ge=5, le=60, validation_alias="LIVE_SCOREBOARD_SECONDS")
    live_boxscore_seconds: int = Field(default=60, ge=5, le=60, validation_alias="LIVE_BOXSCORE_SECONDS")
    public_name: str = Field(default="NBA Stats Bot", validation_alias="PUBLIC_NAME", max_length=100)
    gc_threshold0: int = Field(default=20000, ge=700, le=1_000_000, validation_alias="BOT_GC_THRESHOLD0")
    native_read_workers: int = Field(default=0, ge=0, le=8, validation_alias="BOT_NATIVE_READ_WORKERS")
    event_loop: Literal['asyncio', 'uvloop'] = Field(default='asyncio', validation_alias='BOT_EVENT_LOOP')
    feedback_url: str | None = Field(default=None, validation_alias="FEEDBACK_URL")
    backup_directory: str | None = Field(default=str(BASE_DIR / "data" / "backups" / "runtime"), validation_alias="BACKUP_DIRECTORY")
    finance_import_file: str | None = Field(default=None, validation_alias="FINANCE_IMPORT_FILE")
    finance_source: Literal["hoopshype", "salaryswish", "jjnba", "file", "disabled"] = Field(default="jjnba", validation_alias="FINANCE_SOURCE")

    model_config = SettingsConfigDict(
        # Stable precedence for both tgbot.py and direct main.py launch.
        # The application .env is authoritative over the repository fallback.
        env_file=(str(BASE_DIR.parent / ".env"), str(BASE_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore"
    )

config = Settings()

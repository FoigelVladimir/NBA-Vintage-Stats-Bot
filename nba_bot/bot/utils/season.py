"""NBA season boundary shared by transport, cache and presentation."""
from datetime import datetime, timezone


def current_season(now: datetime | None = None) -> str:
    today = now or datetime.now(timezone.utc)
    year = today.year if today.month >= 7 else today.year - 1
    return f"{year}-{(year + 1) % 100:02d}"

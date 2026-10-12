"""Timezone conversion for confirmed game starts, without transport or storage."""

import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

MOSCOW = timezone(timedelta(hours=3))
EASTERN = ZoneInfo("America/New_York")


def parse_eastern_start(day: str, text: str) -> datetime | None:
    """Parse an explicitly Eastern 12-hour start on the NBA calendar date."""
    match = re.fullmatch(
        r"\s*(\d{1,2}):(\d{2})\s*(am|pm)\s*(?:ET|EST|EDT)?\s*",
        text,
        re.IGNORECASE,
    )
    if match is None:
        return None
    hour, minute = int(match[1]), int(match[2])
    if not 1 <= hour <= 12 or not 0 <= minute < 60:
        return None
    try:
        date = datetime.strptime(day, "%Y-%m-%d")
    except ValueError:
        return None
    hour = hour % 12 + (12 if match[3].lower() == "pm" else 0)
    return date.replace(hour=hour, minute=minute, tzinfo=EASTERN).astimezone(
        timezone.utc
    )


def moscow_start(value: datetime | None, legacy: str | None = None) -> str:
    """Prefer an aware timestamp; preserve confirmed legacy display if absent."""
    if value is not None and value.utcoffset() is not None:
        return value.astimezone(MOSCOW).strftime("%d.%m %H:%M МСК")
    if (
        legacy
        and re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d(?: МСК)?", legacy)
        and not legacy.startswith("00:00")
    ):
        return legacy if legacy.endswith("МСК") else legacy + " МСК"
    return "Время уточняется"

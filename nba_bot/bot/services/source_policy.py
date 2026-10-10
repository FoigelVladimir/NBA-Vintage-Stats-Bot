"""HTTP backpressure shared by source adapter and durable worker."""
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from bot.services.base_stats_provider import StatsServiceUnavailableError


def retry_after_seconds(value, default=60):
    try:
        return max(1, min(86400, int(value)))
    except (ValueError, TypeError):
        try:
            date = parsedate_to_datetime(value)
            if date.tzinfo is None:
                date = date.replace(tzinfo=timezone.utc)
            return max(1, min(86400, int((date-datetime.now(timezone.utc)).total_seconds())))
        except (ValueError, TypeError, OverflowError):
            return default


class SourceBackpressure(StatsServiceUnavailableError):
    def __init__(self, status, retry_seconds, *, attempted=True, origin="nba_stats"):
        super().__init__('Источник временно недоступен')
        self.status = status
        self.retry_seconds = retry_seconds
        self.attempted = attempted
        self.origin = origin


def http_backpressure(response):
    if response is not None and response.status_code in (403, 429):
        delay = 3600 if response.status_code == 403 else retry_after_seconds(response.headers.get('Retry-After'))
        return SourceBackpressure(response.status_code, delay)
    return None

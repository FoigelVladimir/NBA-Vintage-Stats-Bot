"""Route canonical refreshes around a persisted CDN pause without bypassing backoff."""
from datetime import datetime, timezone

from sqlalchemy import select

from bot.database.models import SyncJob
from bot.services.live_policy import CDN_OPERATIONS


class LiveRefreshRouter:
    async def enqueue(self, repository, operation: str, arguments: dict, *,
                      priority: int, retry_failed: bool = True,
                      respect_retry_at: bool = True) -> int:
        from bot.services.local_stats_provider import request_key

        key = request_key(operation, arguments)
        if operation in CDN_OPERATIONS:
            job = await repository.session.scalar(select(SyncJob).where(SyncJob.data_key == key))
            from bot.config import config
            if (config.live_source_mode == "cdn_primary" and job is not None
                    and job.last_error in ("SourceBackpressure", "source_http_403", "source_http_429")
                    and job.next_attempt_at.replace(tzinfo=timezone.utc) > datetime.now(timezone.utc)):
                operation += "_fallback"
                key = request_key(operation, arguments)
            respect_retry_at = True  # A click is not permission to bypass HTTP backoff.
        return await repository.enqueue(key, operation, arguments, priority=priority,
                                        retry_failed=retry_failed, respect_retry_at=respect_retry_at)
